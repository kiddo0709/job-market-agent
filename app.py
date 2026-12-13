"""Web interface:  streamlit run app.py"""

import json
import os
import uuid

import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command

from agent.graph import build_graph, open_store

load_dotenv()
st.set_page_config(page_title="Hiring market brief", page_icon="📊")

# On Streamlit Community Cloud there is no .env file: keys are entered as "secrets".
try:
    os.environ.update({k: v for k, v in st.secrets.items() if isinstance(v, str)})
except FileNotFoundError:
    pass  # running locally with .env

@st.cache_resource
def get_graph():
    # One graph for the app, so paused runs survive Streamlit's reruns.
    return build_graph(store=open_store())


def run(payload):
    try:
        with st.spinner("Working. A full run can take a few minutes on a free model tier..."):
            st.session_state.result = get_graph().invoke(payload, st.session_state.config)
    except Exception as exc:  # show a message instead of a stack trace
        st.error(f"The run failed ({type(exc).__name__}). Check the API keys and try again.")
        st.stop()
    st.rerun()


st.title("Hiring market brief")

with st.form("request"):
    role = st.text_input("Role", placeholder="Data Analyst")
    location = st.text_input("Location", placeholder="Bangalore")
    left, middle, right = st.columns(3)
    seniority = left.text_input("Seniority (optional)")
    work_mode = middle.selectbox("Work mode", ["", "remote", "on-site", "hybrid"])
    currency = right.text_input("Currency (optional)", placeholder="INR")
    user = st.text_input("Your name (optional, to remember currency and work mode)")
    approve = st.checkbox("Let me approve the search plan before fetching")
    submitted = st.form_submit_button("Research")

if submitted:
    if not role.strip() or not location.strip():
        st.warning("Enter both a role and a location.")
    else:
        st.session_state.config = {"configurable": {"thread_id": str(uuid.uuid4()), "user_id": user.strip() or str(uuid.uuid4()),
                                                    "approve_plan": approve}}
        run({"request": {"role": role, "location": location, "seniority": seniority or None,
                         "work_mode": work_mode or None, "currency": currency or None}})

result = st.session_state.get("result")
if result and "__interrupt__" in result:
    pause = result["__interrupt__"][0].value
    if pause["type"] == "clarify":
        st.subheader("A quick question before searching")
        with st.form("clarify"):
            replies = [st.text_input(q, key=f"q{i}{q}") for i, q in enumerate(pause["questions"])]
            if st.form_submit_button("Continue"):
                run(Command(resume=replies))
    else:
        plan = pause["plan"]
        st.subheader("Check the search plan")
        with st.form("plan"):
            where = st.text_input("Location (empty = whole country)", plan["where"])
            titles = st.text_area("Job titles, one per line", "\n".join(plan["titles"]))
            days = st.number_input("Posted within (days)", 1, 180, plan["max_days_old"])
            if st.form_submit_button("Approve and search"):
                run(Command(resume={"where": where.strip(), "max_days_old": int(days),
                                    "titles": [t.strip() for t in titles.splitlines() if t.strip()]}))
elif result:
    st.markdown(result["markdown"])
    st.download_button("Download JSON", json.dumps(result["brief"], indent=2), "brief.json")
    st.download_button("Download Markdown", result["markdown"], "brief.md")

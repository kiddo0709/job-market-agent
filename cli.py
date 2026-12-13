"""Run the agent in a terminal.

python cli.py --role "Data Analyst" --location "Bangalore" --out samples/clear
"""

import argparse
import json
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langgraph.types import Command

from agent.graph import build_graph, open_store


def answer(pause):
    """Show what the graph is asking and collect the reply."""
    if pause["type"] == "clarify":
        return [input(f"\n{question}\n> ") for question in pause["questions"]]
    print("\nSearch plan:\n" + json.dumps(pause["plan"], indent=2))
    edits = input("Press Enter to approve, or type changes as JSON (where, titles, max_days_old, target):\n> ")
    try:
        return json.loads(edits) if edits.strip() else {}
    except json.JSONDecodeError:
        print("That was not valid JSON, so the plan is unchanged.")
        return {}


def main():
    parser = argparse.ArgumentParser(description="Hiring-market research agent")
    parser.add_argument("--role", required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--seniority")
    parser.add_argument("--work-mode", choices=["remote", "on-site", "hybrid"])
    parser.add_argument("--currency", help="e.g. INR, USD")
    parser.add_argument("--user", default="default", help="name under which preferences are remembered")
    parser.add_argument("--approve-plan", action="store_true", help="pause to approve the search plan")
    parser.add_argument("--out", help="folder to save brief.json, brief.md and questions.json")
    args = parser.parse_args()

    load_dotenv()
    graph = build_graph(store=open_store())
    config = {"configurable": {"thread_id": str(uuid.uuid4()), "user_id": args.user,
                               "approve_plan": args.approve_plan}}
    request = {"role": args.role, "location": args.location, "seniority": args.seniority,
               "work_mode": args.work_mode, "currency": args.currency}

    result = graph.invoke({"request": request}, config)
    while "__interrupt__" in result:
        result = graph.invoke(Command(resume=answer(result["__interrupt__"][0].value)), config)

    print("\n" + result["markdown"])
    if args.out:
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "brief.json").write_text(json.dumps(result["brief"], indent=2), encoding="utf-8")
        (folder / "brief.md").write_text(result["markdown"], encoding="utf-8")
        asked = {"request": request, "questions_and_answers": result["brief"]["run_notes"]["questions_and_answers"]}
        (folder / "questions.json").write_text(json.dumps(asked, indent=2), encoding="utf-8")
        print(f"Saved to {folder}")


if __name__ == "__main__":
    main()

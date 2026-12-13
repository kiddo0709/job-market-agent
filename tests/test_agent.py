import requests
from langgraph.types import Command

from agent import config, stats
from agent.filtering import dedupe, is_relevant
from agent.graph import build_graph, open_store
from agent.nodes import build_insights
from agent.schemas import BatchSkills, MarketBrief, Narrative
from agent.tools import AdzunaClient, make_search_tool
from tests.fakes import FakeClient, FakeModel

CLEAR = {"role": "Data Analyst", "location": "Bangalore"}


def build(client=None, model=None, store=None, **options):
    return build_graph(models=[model or FakeModel()], search_tool=make_search_tool(client or FakeClient()),
                       store=store or open_store(":memory:"), **options)


def thread(name, **extra):
    return {"configurable": {"thread_id": name, **extra}}


def test_clear_request_goes_straight_through():
    result = build().invoke({"request": CLEAR}, thread("a"))
    assert "__interrupt__" not in result
    brief = MarketBrief.model_validate(result["brief"])
    assert brief.run_notes.search_retries == 0
    assert brief.run_notes.questions_and_answers == []
    assert brief.recommendations.salary_band.currency == "INR"
    assert brief.recommendations.top_skills == ["SQL", "PostgreSQL"]   # variants merged
    skill = [i for i in brief.insights if i.finding.startswith("PostgreSQL")][0]
    assert skill.postings == brief.run_notes.postings_analysed          # once per posting
    assert "Adzuna" in result["markdown"]


def test_ambiguous_request_pauses_and_resumes_on_same_thread():
    client = FakeClient()
    graph = build(client, FakeModel(ambiguous=True))
    paused = graph.invoke({"request": {"role": "Engineer", "location": "Texas"}}, thread("b"))
    assert paused["__interrupt__"][0].value["type"] == "clarify"
    assert client.calls == []
    done = graph.invoke(Command(resume=["not sure"]), thread("b"))      # vague, partial answer
    notes = done["brief"]["run_notes"]
    assert [q["answer"] for q in notes["questions_and_answers"]] == ["not sure", ""]
    assert "Guessed data analyst." in notes["assumptions"]


def test_few_postings_broadens_at_most_twice():
    client = FakeClient(total=2)
    result = build(client).invoke({"request": CLEAR}, thread("c"))
    notes = result["brief"]["run_notes"]
    assert notes["search_retries"] == 2
    assert notes["search_plan"]["where"] == ""
    assert all(i["confidence"] != "High" for i in result["brief"]["insights"])


def test_more_than_200_postings_are_batched(monkeypatch):
    monkeypatch.setattr(config, "TARGET_POSTINGS", 300)
    result = build(FakeClient(total=130)).invoke({"request": CLEAR}, thread("d"))
    notes = result["brief"]["run_notes"]
    assert notes["postings_analysed"] > 200
    assert len(result["batch_results"]) == -(-notes["postings_analysed"] // 50)


def test_api_failure_still_produces_a_brief():
    result = build(FakeClient(fail=True)).invoke({"request": CLEAR}, thread("e"))
    brief = result["brief"]
    assert brief["run_notes"]["postings_analysed"] == 0
    assert "Adzuna returned HTTP 429" in brief["run_notes"]["errors"]
    assert brief["recommendations"]["salary_band"] is None


def test_no_salary_data():
    result = build(FakeClient(salary=False)).invoke({"request": CLEAR}, thread("f"))
    assert result["brief"]["recommendations"]["salary_band"] is None


def test_malformed_llm_output_does_not_crash():
    model = FakeModel(broken=(BatchSkills, Narrative))
    result = build(model=model).invoke({"request": CLEAR}, thread("g"))
    assert result["brief"]["recommendations"]["top_skills"] == []
    assert any("Skill extraction failed" in e for e in result["brief"]["run_notes"]["errors"])


def test_unsupported_country():
    client = FakeClient()
    result = build(client, FakeModel(country="jp")).invoke({"request": CLEAR}, thread("h"))
    assert client.calls == []
    assert any("does not cover" in e for e in result["brief"]["run_notes"]["errors"])


def test_plan_approval_pause_applies_edits():
    client = FakeClient()
    graph = build(client)
    paused = graph.invoke({"request": CLEAR}, thread("i", approve_plan=True))
    assert paused["__interrupt__"][0].value["type"] == "approve_plan"
    graph.invoke(Command(resume={"where": "Mysore"}), thread("i", approve_plan=True))
    assert client.calls[0]["where"] == "Mysore"


def test_preferences_are_remembered_across_runs():
    store = open_store(":memory:")
    graph = build(store=store, rate_lookup=lambda a, b: 0.01)
    graph.invoke({"request": {**CLEAR, "currency": "USD"}}, thread("j", user_id="me"))
    second = graph.invoke({"request": CLEAR}, thread("k", user_id="me"))
    assert second["brief"]["recommendations"]["salary_band"]["currency"] == "USD"


def test_dedupe_and_relevance():
    base = {"title": "Data Analyst", "company": "A", "location": "X"}
    assert len(dedupe([{**base, "id": "1"}, {**base, "id": "1"}, {**base, "id": "2"}])) == 1
    assert is_relevant("Senior Data Analyst", ["Data Analyst"])
    assert not is_relevant("Sales Executive", ["Data Analyst"])
    assert not is_relevant("Data Analyst Intern", ["Data Analyst"], "senior")


def test_salary_periods_and_predictions():
    def posting(value, predicted=False):
        return {"salary_min": value, "salary_max": value, "salary_predicted": predicted}
    assert stats.annual_salary(posting(30), "USD") == 30 * 2080
    assert stats.annual_salary(posting(5000), "USD") == 60_000
    assert stats.annual_salary(posting(90_000), "USD") == 90_000
    assert stats.annual_salary(posting(90_000, predicted=True), "USD") is None


def test_client_retries_then_reports_error():
    class Session:
        calls = 0

        def get(self, *args, **kwargs):
            Session.calls += 1
            raise requests.Timeout()

    results, error = AdzunaClient("id", "key", Session(), sleep=lambda s: None).search_page("in", 1, {})
    assert results == [] and "timed out" in error and Session.calls == 3


def test_confidence_follows_supporting_postings():
    skills = {"analysed": 57, "top": [("SQL", 5), ("Excel", 40)]}
    demand = {"count": 57, "distinct_employers": 50, "dated": 0, "top_employers": []}
    pay = {"disclosure_share": 0.0, "used": 0}
    tags = {i.finding.split()[0]: i.confidence for i in build_insights(demand, pay, skills, "INR")
            if i.dimension == "Skills"}
    assert tags == {"SQL": "Low", "Excel": "High"}


def test_employer_and_skill_name_variants():
    companies = ["Oracle", "Oracle Corporation", "Oracle, Inc.", "IBM", ""]
    assert stats.employer_counts([{"company": c} for c in companies]) == {"Oracle": 3, "IBM": 1}
    assert stats.canonical_skill(".NET") == ".NET"

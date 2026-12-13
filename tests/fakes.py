"""Stand-ins for the LLM and Adzuna, so the graph can be tested with no keys or network."""

import re
from datetime import datetime, timedelta, timezone

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from agent.schemas import BatchSkills, Interpretation, Narrative, TitlePlan


class FakeModel:
    def __init__(self, ambiguous=False, country="in", where="Bangalore", broken=()):
        self.ambiguous, self.country, self.where, self.broken = ambiguous, country, where, broken

    def with_structured_output(self, schema):
        def reply(prompt):
            if schema in self.broken:
                return None
            if schema is Interpretation:
                asked = "already asked once" in prompt
                unclear = self.ambiguous and not asked
                return Interpretation(is_clear=not unclear,
                                      questions=["Which kind of engineer?", "Which city?"] if unclear else [],
                                      role="Data Analyst", country_code=self.country, where=self.where,
                                      assumptions=["Guessed data analyst."] if asked else [])
            if schema is TitlePlan:
                return TitlePlan(title_variants=["Business Data Analyst"], broader_titles=["Reporting Analyst"])
            if schema is BatchSkills:
                ids = re.findall(r"^ID (\S+)$", prompt, re.MULTILINE)
                return BatchSkills(postings=[{"id": i, "skills": ["SQL", "postgres", "PostgreSQL"]} for i in ids])
            return Narrative(summary="A busy market. Pay varies.", suggested_title="Data Analyst")

        return RunnableLambda(reply)

    def bind_tools(self, tools):
        return RunnableLambda(lambda prompt: AIMessage(content="", tool_calls=[
            {"name": "search_jobs", "args": {"what": "Data Analyst", "country": "zz"}, "id": "1"}]))


class FakeClient:
    """Returns `total` distinct postings for every title."""

    def __init__(self, total=40, fail=False, salary=True):
        self.total, self.fail, self.salary, self.calls = total, fail, salary, []

    def search_page(self, country, page, params):
        self.calls.append({"country": country, "page": page, **params})
        if self.fail:
            return [], "Adzuna returned HTTP 429"
        start = (page - 1) * 50
        created = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        results = []
        for i in range(start, min(start + 50, self.total)):
            item = {"id": f"{params['what']}-{i}".replace(" ", "_"), "title": "Data Analyst",
                    "company": {"display_name": f"{params['what']} Co {i}"},
                    "location": {"display_name": "Bangalore"}, "description": "SQL and Excel",
                    "created": created, "salary_is_predicted": "0"}
            if self.salary:
                item["salary_min"] = item["salary_max"] = 600_000 + 10_000 * (i % 20)
            results.append(item)
        return results, None

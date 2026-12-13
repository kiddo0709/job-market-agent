"""The graph state. Plain dicts are stored so any checkpointer can serialise them."""

from operator import add
from typing import Annotated, TypedDict


class InputState(TypedDict):
    request: dict            # role, location, seniority, work_mode, currency


class AgentState(InputState, total=False):
    interpretation: dict     # the model's reading of the request (schemas.Interpretation)
    questions: list[str]     # clarifying questions waiting for an answer
    qa: list[dict]           # questions asked and answers given
    plan: dict               # country, where, titles, date range, target
    postings: list[dict]     # unique, relevant postings gathered so far
    fetched: int             # raw postings returned by the API, before filtering
    retries: int             # how many times the search has been broadened
    # "add" reducers: several nodes (and parallel batches) append to these lists
    batch_results: Annotated[list[dict], add]
    assumptions: Annotated[list[str], add]
    errors: Annotated[list[str], add]
    brief: dict              # final brief as JSON (schemas.MarketBrief)
    markdown: str            # the same brief as readable Markdown

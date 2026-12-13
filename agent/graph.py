"""Wiring of the LangGraph StateGraph."""

import sqlite3

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.store.base import BaseStore
from langgraph.store.sqlite import SqliteStore

from . import nodes as n
from .llm import load_models
from .net import apply_network_settings
from .state import AgentState, InputState
from .tools import AdzunaClient, make_search_tool


def open_store(path="memory.sqlite"):
    """Long-term memory kept in a file, so it survives restarts."""
    connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    store = SqliteStore(connection)
    store.setup()
    return store


def build_graph(models=None, search_tool=None, store=None, checkpointer=None, **node_options):
    apply_network_settings()
    steps = n.Nodes(models or load_models(),
                    search_tool or make_search_tool(AdzunaClient()), **node_options)

    # LangGraph passes config and store to a node when its signature asks for them.
    def intake(state: AgentState, config: RunnableConfig, *, store: BaseStore):
        return steps.intake(state, config, store)

    def review_plan(state: AgentState, config: RunnableConfig):
        return steps.review_plan(state, config)

    def write_brief(state: AgentState, config: RunnableConfig, *, store: BaseStore):
        return steps.write_brief(state, config, store)

    graph = StateGraph(AgentState, input_schema=InputState)
    graph.add_node("intake", intake)
    graph.add_node("check_request", steps.check_request)
    graph.add_node("ask_user", steps.ask_user)
    graph.add_node("plan", steps.plan)
    graph.add_node("review_plan", review_plan)
    graph.add_node("fetch", steps.fetch)
    graph.add_node("broaden", steps.broaden)
    graph.add_node("analyse_batch", steps.analyse_batch)
    graph.add_node("write_brief", write_brief)

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "check_request")
    graph.add_conditional_edges("check_request", n.route_clarity, ["ask_user", "plan"])
    graph.add_edge("ask_user", "check_request")          # re-read the request with the answers
    graph.add_edge("plan", "review_plan")
    graph.add_edge("review_plan", "fetch")
    graph.add_conditional_edges("fetch", n.route_enough, ["broaden", "analyse_batch", "write_brief"])
    graph.add_edge("broaden", "fetch")
    graph.add_edge("analyse_batch", "write_brief")       # waits for every parallel batch
    graph.add_edge("write_brief", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver(), store=store)

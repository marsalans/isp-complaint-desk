import time

import pytest
from langchain.messages import AIMessage
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from desk import graph as graph_module
from desk.context import DeskContext
from desk.graph import DeskState, build_graph


def stub_check(label, delay):
    def node(state, runtime):
        time.sleep(delay)
        return {"facts": [label]}
    return node


def fault_reads_facts(state, runtime=None):
    return {"messages": [AIMessage("Facts used: " + " | ".join(state["facts"]))]}


def test_both_checks_overlap_and_fault_sees_both(monkeypatch):
    app = build_graph(
        decide=lambda text: "fault",
        fault_node=fault_reads_facts,
        billing_node=fault_reads_facts,
        outage_check=stub_check("Outage check: none", 1.0),
        tickets_check=stub_check("Open tickets: none.", 1.0),
    )
    start = time.perf_counter()
    result = app.invoke({"messages": [{"role": "user", "content": "No internet"}]}, context=DeskContext(1))
    elapsed = time.perf_counter() - start
    assert elapsed < 1.9  # two one-second checks finished in about one second, not two
    answer = result["messages"][-1].text
    assert "Outage check: none" in answer and "Open tickets: none." in answer


def test_removing_the_reducer_raises_an_error():
    class NoReducer(TypedDict):
        facts: list[str]

    def one(state):
        return {"facts": ["a"]}

    def two(state):
        return {"facts": ["b"]}

    builder = StateGraph(NoReducer)
    builder.add_node("one", one)
    builder.add_node("two", two)
    builder.add_edge(START, "one")
    builder.add_edge(START, "two")
    builder.add_edge(["one", "two"], END)
    graph = builder.compile()
    with pytest.raises(Exception) as error:
        graph.invoke({"facts": []})
    assert "InvalidUpdateError" in type(error.value).__name__ or "more than one" in str(error.value)

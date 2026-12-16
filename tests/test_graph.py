import pytest
from langchain.messages import AIMessage

from desk import graph as graph_module
from desk.context import DeskContext
from desk.graph import build_graph


def keyword_decide(text):
    """Stand-in for the model router, so these tests need no API key."""
    lowered = text.lower()
    if "internet" in lowered or "slow" in lowered:
        return "fault"
    if "charged" in lowered or "bill" in lowered:
        return "billing"
    if "update" in lowered or "complaint" in lowered:
        return "status"
    return "refuse"


def recorder(name, seen):
    def node(state, runtime=None):
        seen.append(name)
        return {"messages": [AIMessage(f"{name} answered")]}
    return node


@pytest.fixture
def offline_status(monkeypatch):
    monkeypatch.setattr(graph_module, "status_node",
                        lambda state, runtime: {"messages": [AIMessage("status answered")]})


@pytest.mark.parametrize("message, node", [
    ("No internet since the morning.", "fault"),
    ("I was charged twice.", "billing"),
    ("Any update on my complaint?", "status"),
    ("Write my essay on climate change.", "refuse"),
])
def test_each_message_reaches_its_own_node(message, node, offline_status):
    seen = []
    app = build_graph(
        keyword_decide, recorder("fault", seen), recorder("billing", seen),
        outage_check=lambda s, runtime=None: {"facts": ["outage stub"]},
        tickets_check=lambda s, runtime=None: {"facts": ["tickets stub"]},
    )
    app.invoke({"messages": [{"role": "user", "content": message}]}, context=DeskContext(customer_id=1))
    assert seen == ([node] if node in ("fault", "billing") else [])


def test_mermaid_diagram_prints(offline_status):
    app = build_graph(
        keyword_decide, recorder("fault", []), recorder("billing", []),
        outage_check=lambda s, runtime=None: {"facts": ["x"]}, tickets_check=lambda s, runtime=None: {"facts": ["y"]},
    )
    diagram = app.get_graph().draw_mermaid()
    for node in ("triage", "fault", "billing", "status", "refuse"):
        assert node in diagram

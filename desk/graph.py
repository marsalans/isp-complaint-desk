"""The triage graph. Triage picks one route; each route is one node."""

from typing import Literal

from langchain.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command
from pydantic import BaseModel

from desk.context import DeskContext
from desk.db import connect
from desk.guardrails import OFF_TOPIC_WORDS, REFUSAL

Team = Literal["fault", "billing", "status", "refuse"]

TRIAGE_PROMPT = (
    "Classify the customer's message into exactly one team:\n"
    "fault: no internet, slow speed, a broken connection or an outage.\n"
    "billing: a bill, a charge, a credit or a payment.\n"
    "status: asking about an existing complaint or ticket.\n"
    "refuse: anything else.\n"
    "Reply with the team only."
)


class Route(BaseModel):
    team: Team


def last_customer_text(messages) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return message.text
    return ""


def make_triage(decide):
    """decide(text) -> team. The model-backed version is built in build_graph."""

    def triage(state: MessagesState, runtime: Runtime[DeskContext]) -> Command[Team]:
        text = last_customer_text(state["messages"])
        # Free check first: an obviously off-topic message never reaches the model.
        if any(word in text.lower() for word in OFF_TOPIC_WORDS):
            return Command(goto="refuse")
        return Command(goto=decide(text))

    return triage


def status_node(state: MessagesState, runtime: Runtime[DeskContext]) -> dict:
    """No model: list this customer's unresolved tickets straight from the database."""
    with connect() as conn:
        rows = conn.execute(
            "select id, category, status, summary from tickets "
            "where customer_id = %s and status <> 'resolved' order by id",
            (runtime.context.customer_id,),
        ).fetchall()
    if not rows:
        text = "You have no open complaints."
    else:
        lines = [f"Ticket {i} ({c}): {s}. {m}" for i, c, s, m in rows]
        text = "Your open complaints:\n" + "\n".join(lines)
    return {"messages": [AIMessage(text)]}


def refuse_node(state: MessagesState) -> dict:
    return {"messages": [AIMessage(REFUSAL)]}


def build_graph(decide, fault_node, billing_node, checkpointer=None):
    builder = StateGraph(MessagesState, context_schema=DeskContext)
    builder.add_node("triage", make_triage(decide))
    builder.add_node("fault", fault_node)
    builder.add_node("billing", billing_node)
    builder.add_node("status", status_node)
    builder.add_node("refuse", refuse_node)
    builder.add_edge(START, "triage")
    for node in ("fault", "billing", "status", "refuse"):
        builder.add_edge(node, END)
    return builder.compile(checkpointer=checkpointer)


def build_desk_graph(checkpointer=None):
    """The full graph: model-backed triage, the two agents, and the plain status and refuse nodes."""
    from desk.agents import build_model, build_billing_agent, build_fault_agent

    router = build_model().with_structured_output(Route)

    def decide(text: str) -> str:
        return router.invoke([("system", TRIAGE_PROMPT), ("user", text)]).team

    return build_graph(decide, build_fault_agent(), build_billing_agent(), checkpointer=checkpointer)

"""The triage graph. Triage picks one route; each route is one node."""

import operator
import time
from typing import Annotated, Literal

from langchain.messages import AIMessage
from langchain.messages import HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command
from pydantic import BaseModel

from desk.context import DeskContext
from desk.db import connect
from desk.guardrails import OFF_TOPIC_WORDS, REFUSAL

Team = Literal["fault", "billing", "status", "refuse"]
CHECKS = ("check_outage", "check_tickets")
CHECK_DELAY_SECONDS = 0.0  # set to 1.0 in the timing test to see the two checks overlap


class DeskState(MessagesState):
    # Both parallel checks add to this list. operator.add is the reducer that lets two nodes write at once.
    facts: Annotated[list[str], operator.add]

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
        team = decide(text)
        if team == "fault":
            # Fault needs both facts first: run the two checks in parallel, then the join edge starts fault.
            return Command(goto=list(CHECKS))
        return Command(goto=team)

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


def outage_check_node(state: DeskState, runtime: Runtime[DeskContext]) -> dict:
    from desk.prompts import load_customer
    from desk.tools import outage_text

    time.sleep(CHECK_DELAY_SECONDS)
    _, _, area = load_customer(runtime.context.customer_id)
    return {"facts": [f"Outage check: {outage_text(area)}"]}


def tickets_check_node(state: DeskState, runtime: Runtime[DeskContext]) -> dict:
    time.sleep(CHECK_DELAY_SECONDS)
    with connect() as conn:
        rows = conn.execute(
            "select id, category, status from tickets "
            "where customer_id = %s and status <> 'resolved' order by id",
            (runtime.context.customer_id,),
        ).fetchall()
    if not rows:
        return {"facts": ["Open tickets: none."]}
    listed = ", ".join(f"{i} ({c}, {s})" for i, c, s in rows)
    return {"facts": [f"Open tickets: {listed}."]}


def with_facts(agent_node):
    """Give the fault agent the facts the checks found, as a note before the customer's messages."""
    def node(state: DeskState, runtime: Runtime[DeskContext]) -> dict:
        note = HumanMessage("Facts checked just now:\n" + "\n".join(state["facts"]))
        result = agent_node.invoke({"messages": [note, *state["messages"]]}, context=runtime.context)
        return {"messages": result["messages"][-1:]}
    return node


def refuse_node(state: MessagesState) -> dict:
    return {"messages": [AIMessage(REFUSAL)]}


def build_graph(decide, fault_node, billing_node, checkpointer=None,
                outage_check=None, tickets_check=None):
    builder = StateGraph(DeskState, context_schema=DeskContext)
    builder.add_node("triage", make_triage(decide))
    builder.add_node("check_outage", outage_check or outage_check_node)
    builder.add_node("check_tickets", tickets_check or tickets_check_node)
    builder.add_node("fault", fault_node)
    builder.add_node("billing", billing_node)
    builder.add_node("status", status_node)
    builder.add_node("refuse", refuse_node)
    builder.add_edge(START, "triage")
    # fault waits until BOTH checks have finished.
    builder.add_edge(list(CHECKS), "fault")
    builder.add_edge("billing", END)
    builder.add_edge("status", END)
    builder.add_edge("refuse", END)
    builder.add_edge("fault", END)
    return builder.compile(checkpointer=checkpointer)


def build_desk_graph(checkpointer=None):
    """The full graph: model-backed triage, the two agents, and the plain status and refuse nodes."""
    from desk.agents import build_model, build_billing_agent, build_fault_agent

    router = build_model().with_structured_output(Route)

    def decide(text: str) -> str:
        return router.invoke([("system", TRIAGE_PROMPT), ("user", text)]).team

    return build_graph(
        decide,
        with_facts(build_fault_agent()),
        build_billing_agent(),
        checkpointer=checkpointer,
    )

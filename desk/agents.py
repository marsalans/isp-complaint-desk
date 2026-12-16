"""The model and the agents. The model name comes from .env (MODEL), never from code."""

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from pydantic import BaseModel

from desk.config import require

DESK_PROMPT = (
    "You are the complaint desk for Sukoon Fiber, an internet provider in "
    "Karachi, Lahore and Islamabad. Answer in one or two short sentences."
)


def build_model():
    """One model object, built once at startup."""
    return init_chat_model(
        require("MODEL"),
        temperature=0,   # steadier wording
        timeout=30,      # give up after 30 seconds
        max_retries=2,   # retry twice on network or rate-limit errors
    )


def build_empty_agent():
    """A complaint-desk agent with no tools yet (Step 4)."""
    return create_agent(model=build_model(), system_prompt=DESK_PROMPT)


class DeskReply(BaseModel):
    """The final answer the customer sees, plus the facts the app stores."""

    message: str                              # what the customer reads
    ticket_id: int | None = None              # set when a ticket was opened or found
    is_new: bool = False                      # True only if this turn created the ticket
    outage_eta: str | None = None             # copied from the database, never invented


def build_desk_agent(checkpointer=None, approval_required=True):
    """The Step 8 agent: outage check, ticket status, and open_ticket, with a typed reply."""
    from desk.context import DeskContext
    from desk.prompts import desk_prompt
    from langchain.agents.middleware import HumanInTheLoopMiddleware

    from desk.tools import check_outage, get_ticket_status, issue_credit, open_ticket

    from desk.guardrails import off_topic_guard, privacy_middlewares
    from desk.limits import database_errors_are_polite, model_call_limit

    return create_agent(
        model=build_model(),
        tools=[check_outage, get_ticket_status, open_ticket, issue_credit],
        middleware=[
            off_topic_guard,
            *privacy_middlewares(),
            desk_prompt,
            database_errors_are_polite,
            model_call_limit(),
            *([HumanInTheLoopMiddleware(interrupt_on={"issue_credit": True})] if approval_required else []),
        ],
        context_schema=DeskContext,
        response_format=DeskReply,
        checkpointer=checkpointer,
    )

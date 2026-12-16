"""The model and the agents. The model name comes from .env (MODEL), never from code."""

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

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

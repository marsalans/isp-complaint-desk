"""Limits and failures: stop a runaway loop, and keep database errors away from the customer."""

import psycopg
from langchain.agents.middleware import ModelCallLimitMiddleware, wrap_tool_call
from langchain.messages import ToolMessage

BUSY_REPLY = "Our system is busy, please try again in a minute."

# A normal reply uses at most a few model calls (ask, tool, answer).
# 6 leaves room for one retry and still stops a loop that never answers.
MODEL_CALL_LIMIT = 6


def model_call_limit(run_limit: int = MODEL_CALL_LIMIT) -> ModelCallLimitMiddleware:
    """End the run politely when the model has been called too many times."""
    return ModelCallLimitMiddleware(run_limit=run_limit, exit_behavior="end")


@wrap_tool_call
def database_errors_are_polite(request, handler):
    """A database error inside any tool becomes a short sentence the model can use."""
    try:
        return handler(request)
    except psycopg.Error:
        return ToolMessage(content=BUSY_REPLY, tool_call_id=request.tool_call["id"])

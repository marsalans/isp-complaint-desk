import psycopg
from langchain.agents import create_agent
from langchain.messages import AIMessage
from langchain.tools import tool

from desk.limits import BUSY_REPLY, database_errors_are_polite, model_call_limit
from tests.test_credits import ToolCapableFake


@tool
def always_empty(ticket_id: int) -> str:
    """Look up a ticket (always finds nothing in this test)."""
    return "nothing found"


@tool
def broken_query(ticket_id: int) -> str:
    """A tool whose database query fails."""
    raise psycopg.errors.UndefinedTable('relation "tickts" does not exist')


def test_database_error_becomes_a_calm_message_and_the_run_goes_on():
    fake = ToolCapableFake(responses=[
        AIMessage(content="", tool_calls=[{"name": "broken_query", "args": {"ticket_id": 1}, "id": "b1"}]),
        AIMessage("Sorry, I could not check that just now. Please try again in a minute."),
    ])
    agent = create_agent(model=fake, tools=[broken_query], middleware=[database_errors_are_polite])
    result = agent.invoke({"messages": [{"role": "user", "content": "Status of 1001?"}]})
    tool_messages = [m for m in result["messages"] if m.type == "tool"]
    assert tool_messages and tool_messages[0].content == BUSY_REPLY
    assert result["messages"][-1].text.startswith("Sorry")


def test_run_limit_ends_a_loop_politely():
    looping = [AIMessage(content="", tool_calls=[{"name": "always_empty", "args": {"ticket_id": 1}, "id": f"c{i}"}])
               for i in range(10)]
    fake = ToolCapableFake(responses=looping)
    agent = create_agent(model=fake, tools=[always_empty], middleware=[model_call_limit(run_limit=1)])
    result = agent.invoke({"messages": [{"role": "user", "content": "Keep checking."}]})
    assert "limit" in result["messages"][-1].text.lower()

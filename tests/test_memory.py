import pytest

from desk.agents import build_desk_agent
from desk.context import DeskContext
from desk.memory import make_checkpointer, thread_id_for


@pytest.mark.live
def test_ticket_number_survives_a_restart():
    customer = 2
    config = {"configurable": {"thread_id": thread_id_for(customer)}}
    context = DeskContext(customer_id=customer)
    message = {"role": "user", "content": "My internet is down."}

    # First "process": open the ticket, then drop the agent and its connection.
    saver = make_checkpointer()
    first = build_desk_agent(checkpointer=saver).invoke(
        {"messages": [message]}, config, context=context
    )
    ticket_id = first["structured_response"].ticket_id
    saver.conn.close()

    # Second "process": a new connection and a new agent, same thread.
    saver = make_checkpointer()
    second = build_desk_agent(checkpointer=saver).invoke(
        {"messages": [{"role": "user", "content": "What was my ticket number?"}]},
        config,
        context=context,
    )
    saver.conn.close()
    assert str(ticket_id) in second["messages"][-1].text

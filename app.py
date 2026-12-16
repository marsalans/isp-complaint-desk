"""The Complaint Desk in a browser. Run with:  uv run chainlit run app.py -w"""

import chainlit as cl
from langchain.messages import AIMessage

from desk.config import SettingMissing
from desk.context import DeskContext
from desk.memory import thread_id_for
from desk.web import find_customer_id, get_graph, normalise_phone

ASK_PHONE = "Hello, this is the Sukoon Fiber complaint desk. Please send your registered phone number."
UNKNOWN = "I can't find a customer with that phone number. Please check it and send it again."


@cl.on_chat_start
async def start():
    await cl.Message(content=ASK_PHONE).send()


@cl.on_message
async def handle(message: cl.Message):
    customer_id = cl.user_session.get("customer_id")
    if customer_id is None:
        # Identify the customer in plain Python. No model is called here.
        phone = normalise_phone(message.content)
        found = find_customer_id(phone) if phone else None
        if found is None:
            await cl.Message(content=UNKNOWN).send()
            return
        cl.user_session.set("customer_id", found)
        await cl.Message(content="Thank you. How can I help with your internet today?").send()
        return

    try:
        graph = await get_graph()
    except SettingMissing as error:
        await cl.Message(content=str(error)).send()
        return

    config = {"configurable": {"thread_id": thread_id_for(customer_id, cl.context.session.id)}}
    context = DeskContext(customer_id=customer_id, channel="web")
    reply = cl.Message(content="")
    streamed = False
    async for token, metadata in graph.astream(
        {"messages": [{"role": "user", "content": message.content}]},
        config,
        context=context,
        stream_mode="messages",
    ):
        # Stream only the words a model writes for the customer (the agents' model step).
        if metadata.get("langgraph_node") == "model" and token.text:
            await reply.stream_token(token.text)
            streamed = True
    if not streamed:
        # Status and refusal replies come from plain Python, so there were no tokens to stream.
        state = await graph.aget_state(config)
        last = state.values["messages"][-1] if state.values.get("messages") else AIMessage("")
        reply.content = last.text
    await reply.send()

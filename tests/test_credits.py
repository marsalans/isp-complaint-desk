from datetime import datetime

import pytest
from langchain.messages import AIMessage
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from desk import credits
from desk.agents import build_desk_agent
from desk.context import DeskContext


def test_cap_is_one_months_fee():
    assert credits.within_cap(5500, 5500) is True
    assert credits.within_cap(5501, 5500) is False
    assert credits.within_cap(0, 5500) is False


class ToolCapableFake(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self  # the scripted replies already contain the tool calls


def _agent_that_asks_for_credit(amount):
    fake = ToolCapableFake(responses=[
        AIMessage(content="", tool_calls=[{"name": "issue_credit", "args": {"ticket_id": 1003, "amount": amount}, "id": "c1"}]),
        AIMessage("Your credit has been handled."),
    ])
    from desk import agents
    original = agents.build_model
    agents.build_model = lambda: fake
    try:
        return build_desk_agent(checkpointer=InMemorySaver())
    finally:
        agents.build_model = original


@pytest.fixture
def offline_prompt(monkeypatch):
    from desk import prompts
    monkeypatch.setattr(prompts, "load_customer", lambda cid: ("Hamza", "Fiber 50 Mbps", "G-11"))
    monkeypatch.setattr(prompts, "outage_text", lambda area: "There is no active outage.")


def test_approve_writes_one_credit(monkeypatch, offline_prompt):
    written = []
    monkeypatch.setattr(credits, "record_credit", lambda *a, **k: written.append(a) or "Credit recorded.")
    agent = _agent_that_asks_for_credit(2500)
    config = {"configurable": {"thread_id": "t-approve"}}
    context = DeskContext(customer_id=7)
    paused = agent.invoke({"messages": [{"role": "user", "content": "Please credit one month."}]}, config, context=context)
    assert "__interrupt__" in paused and written == []          # paused, nothing written yet
    agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config, context=context)
    assert len(written) == 1


def test_reject_writes_nothing(monkeypatch, offline_prompt):
    written = []
    monkeypatch.setattr(credits, "record_credit", lambda *a, **k: written.append(a) or "Credit recorded.")
    agent = _agent_that_asks_for_credit(2500)
    config = {"configurable": {"thread_id": "t-reject"}}
    context = DeskContext(customer_id=7)
    agent.invoke({"messages": [{"role": "user", "content": "Please credit one month."}]}, config, context=context)
    agent.invoke(Command(resume={"decisions": [{"type": "reject", "message": "Staff will review it."}]}), config, context=context)
    assert written == []


@pytest.mark.live
def test_amount_above_fee_is_refused_even_when_approved():
    with pytest.raises(credits.CreditRefused):
        credits.record_credit(7, 1003, 999999)

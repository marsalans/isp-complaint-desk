from langchain.agents import create_agent
from langchain.agents.middleware import before_model
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain.messages import AIMessage

from desk.guardrails import REFUSAL, off_topic_guard, privacy_middlewares


def make_agent(seen):
    @before_model
    def record(state, runtime):
        seen.append(state["messages"][-1].text)  # exactly what the model is about to receive

    fake = FakeMessagesListChatModel(responses=[AIMessage("A fibre connection is a fast internet line.")])
    return create_agent(
        model=fake,
        middleware=[off_topic_guard, *privacy_middlewares(), record],
    )


def test_off_topic_is_refused_without_a_model_call():
    seen = []
    result = make_agent(seen).invoke({"messages": [{"role": "user", "content": "Who won the cricket match?"}]})
    assert result["messages"][-1].text == REFUSAL
    assert seen == []                                   # the model was never called
    assert result["messages"][-1].usage_metadata is None


def test_on_topic_question_reaches_the_model():
    seen = []
    result = make_agent(seen).invoke({"messages": [{"role": "user", "content": "What is fibre?"}]})
    assert len(seen) == 1
    assert result["messages"][-1].text.startswith("A fibre connection")


def test_email_and_cnic_are_hidden_before_the_model_sees_them():
    seen = []
    text = "My slow internet. I am ali@example.com, CNIC 42101-1234567-1."
    make_agent(seen).invoke({"messages": [{"role": "user", "content": text}]})
    print("The model sees:", seen[0])  # Step 10 asks you to print this
    assert "ali@example.com" not in seen[0]
    assert "42101-1234567-1" not in seen[0]

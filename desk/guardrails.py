"""Guardrails: refuse off-topic requests before any model call, and hide personal data."""

from langchain.agents.middleware import PIIMiddleware, before_agent
from langchain.messages import AIMessage
from langgraph.runtime import Runtime

# Words that mean "not about the internet service". A word list is enough for today;
# the refusal itself costs nothing because no model is called.
OFF_TOPIC_WORDS = (
    "cricket", "homework", "assignment", "essay", "joke", "recipe",
    "poem", "song", "movie", "election",
)
REFUSAL = "Sorry, I can only help with your Sukoon Fiber internet service."
CNIC_PATTERN = r"\b\d{5}-\d{7}-\d\b"  # Pakistani CNIC, for example 42101-1234567-1


def _last_user_text(messages) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return message.text
    return ""


@before_agent(can_jump_to=["end"])
def off_topic_guard(state, runtime: Runtime) -> dict | None:
    """Runs once, before the first model call. Off-topic messages end the run here."""
    text = _last_user_text(state["messages"]).lower()
    if any(word in text for word in OFF_TOPIC_WORDS):
        return {"messages": [AIMessage(REFUSAL)], "jump_to": "end"}
    return None


def privacy_middlewares() -> list:
    """Mask emails and CNICs in what the customer types, before the model sees them."""
    return [
        PIIMiddleware("email", strategy="redact"),
        PIIMiddleware("cnic", detector=CNIC_PATTERN, strategy="mask"),
    ]

from pathlib import Path

import pytest

from desk.agents import build_empty_agent

CODE_DIRS = ("desk", "scripts")


def test_no_model_name_in_code():
    # The model name must come from .env (MODEL), so no code file may hard-code a provider string.
    for folder in CODE_DIRS:
        for path in Path(folder).rglob("*.py"):
            text = path.read_text()
            assert "google_genai:" not in text, f"model name hard-coded in {path}"
            assert "gemini-" not in text, f"model name hard-coded in {path}"


@pytest.mark.live
def test_agent_introduces_itself_as_the_desk():
    agent = build_empty_agent()
    result = agent.invoke({"messages": [{"role": "user", "content": "Who are you?"}]})
    answer = result["messages"][-1].text
    assert "Sukoon Fiber" in answer

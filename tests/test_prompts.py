from datetime import datetime

import pytest

from desk import prompts


@pytest.mark.parametrize("hour", [9, 14, 20])
def test_daytime_allows_same_day_visit(hour):
    assert "visit today is possible" in prompts.visit_promise(datetime(2026, 12, 16, hour))


@pytest.mark.parametrize("hour", [8, 21, 23])
def test_night_promises_next_morning(hour):
    text = prompts.visit_promise(datetime(2026, 12, 16, hour))
    assert "next morning" in text
    assert "never 'today'" in text


def test_faked_11pm_gets_next_morning_promise(monkeypatch):
    monkeypatch.setattr(prompts, "current_time", lambda: datetime(2026, 12, 16, 23, 0))
    text = prompts.build_prompt("Ali", "Fiber 20 Mbps", "G-11", "No outage.", prompts.current_time())
    assert "next morning" in text


@pytest.mark.live
def test_customer_1_and_5_get_different_prompts(monkeypatch):
    monkeypatch.setattr(prompts, "current_time", lambda: datetime(2026, 12, 16, 12, 0))


    one = prompts.build_prompt(*prompts.load_customer(1), _outage("Gulshan-e-Iqbal"), prompts.current_time())
    five = prompts.build_prompt(*prompts.load_customer(5), _outage("Johar Town"), prompts.current_time())
    assert "Gulshan-e-Iqbal" in one and "active outage" in one
    assert "Johar Town" in five and "There is no active outage" in five


def _outage(area):
    from desk.tools import outage_text

    return outage_text(area)

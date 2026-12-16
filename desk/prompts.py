"""The system prompt is built before every model call, from the customer's own data."""

from datetime import datetime

from langchain.agents.middleware import ModelRequest, dynamic_prompt

from desk.db import connect
from desk.tools import outage_text

VISIT_START_HOUR = 9
VISIT_END_HOUR = 21


def current_time() -> datetime:
    """The clock. Tests replace this to fake the time of day."""
    return datetime.now()


def visit_promise(now: datetime) -> str:
    """What the Desk may promise about a technician visit, given the time of day."""
    if VISIT_START_HOUR <= now.hour < VISIT_END_HOUR:
        return "Technicians visit between 9 am and 9 pm, so a visit today is possible."
    return (
        "It is outside field-visit hours (9 am to 9 pm). "
        "Promise a technician visit the next morning, never 'today'."
    )


def build_prompt(name: str, plan: str, area: str, outage: str, now: datetime) -> str:
    return (
        "You are the complaint desk for Sukoon Fiber. Answer in one or two short sentences.\n"
        f"Customer: {name}. Plan: {plan}. Area: {area}.\n"
        f"Outage check for this area: {outage}\n"
        f"Visit rule: {visit_promise(now)}"
    )


def load_customer(customer_id: int) -> tuple[str, str, str]:
    with connect() as conn:
        return conn.execute(
            "select name, plan, area from customers where id = %s", (customer_id,)
        ).fetchone()


@dynamic_prompt
def desk_prompt(request: ModelRequest) -> str:
    customer_id = request.runtime.context.customer_id
    name, plan, area = load_customer(customer_id)
    return build_prompt(name, plan, area, outage_text(area), current_time())

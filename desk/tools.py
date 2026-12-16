"""Tools the agents can call. Every query is parameterized: values go in as %s, never into the SQL text."""

from langchain.tools import ToolRuntime, tool

from desk.context import DeskContext
from desk.db import connect


def outage_text(area: str) -> str:
    """Plain-text answer about the active outage in an area. Shared by the tool and the prompt."""
    with connect() as conn:
        row = conn.execute(
            "select eta, note from outages "
            "where area = %s and status = 'active' "
            "order by started_at desc limit 1",
            (area,),
        ).fetchone()
    if row is None:
        return f"There is no active outage in {area}."
    eta, note = row
    if eta is None:
        return f"There is an active outage in {area}: {note} The repair time is not known yet."
    return f"There is an active outage in {area}: {note} Expected repair by {eta:%d %b %H:%M}."


@tool
def check_outage(area: str) -> str:
    """Check whether there is an active fibre outage in an area, and when it should be fixed."""
    return outage_text(area)


@tool
def get_ticket_status(ticket_id: int, runtime: ToolRuntime[DeskContext]) -> str:
    """Get the status, category, summary and latest update of one of the customer's own tickets."""
    customer_id = runtime.context.customer_id  # from the session, never from the model
    with connect() as conn:
        row = conn.execute(
            "select t.status, t.category, t.summary, e.note "
            "from tickets t "
            "left join lateral (select note from ticket_events "
            "                   where ticket_id = t.id order by at desc, id desc limit 1) e on true "
            "where t.id = %s and t.customer_id = %s",
            (ticket_id, customer_id),
        ).fetchone()
    if row is None:
        return "I can't find that ticket on your account."
    status, category, summary, latest = row
    return (
        f"Ticket {ticket_id} ({category}): {summary} Status: {status}. "
        f"Latest update: {latest}"
    )


@tool
def open_ticket(category: str, summary: str, runtime: ToolRuntime[DeskContext]) -> str:
    """Open a complaint ticket for this customer, or return their open ticket for the same category."""
    from desk.tickets import CATEGORIES, open_or_reuse_ticket

    if category not in CATEGORIES:
        return f"Choose one category: {', '.join(CATEGORIES)}."
    result = open_or_reuse_ticket(runtime.context.customer_id, category, summary)
    if result.is_new and result.outage_eta:
        return (
            f"Opened ticket {result.ticket_id}, linked to the active outage in your area. "
            f"Repair expected by {result.outage_eta}."
        )
    if result.is_new:
        return f"Opened ticket {result.ticket_id}."
    return f"You already have open ticket {result.ticket_id} for this. No new ticket was opened."


@tool
def issue_credit(ticket_id: int, amount: int, runtime: ToolRuntime[DeskContext]) -> str:
    """Give a bill credit in PKR on one of the customer's own tickets. A staff member must approve it first."""
    from desk.credits import CreditRefused, record_credit

    try:
        return record_credit(runtime.context.customer_id, ticket_id, amount)
    except CreditRefused as refusal:
        return str(refusal)

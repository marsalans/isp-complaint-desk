"""Tools the agents can call. Every query is parameterized: values go in as %s, never into the SQL text."""

from langchain.tools import tool

from desk.db import connect


@tool
def check_outage(area: str) -> str:
    """Check whether there is an active fibre outage in an area, and when it should be fixed."""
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
def get_ticket_status(ticket_id: int) -> str:
    """Get the status, category, summary and latest update of one complaint ticket."""
    with connect() as conn:
        row = conn.execute(
            "select t.status, t.category, t.summary, e.note "
            "from tickets t "
            "left join lateral (select note from ticket_events "
            "                   where ticket_id = t.id order by at desc, id desc limit 1) e on true "
            "where t.id = %s",
            (ticket_id,),
        ).fetchone()
    if row is None:
        return f"I can't find ticket {ticket_id}."
    status, category, summary, latest = row
    return (
        f"Ticket {ticket_id} ({category}): {summary} Status: {status}. "
        f"Latest update: {latest}"
    )

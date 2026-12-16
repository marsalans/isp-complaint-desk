"""Open exactly one ticket per customer per category.

The database index one_open_ticket_per_category is the real guard. This module
catches the unique violation it raises and returns the ticket that already exists.
"""

from dataclasses import dataclass

import psycopg

from desk.db import connect

CATEGORIES = ("no_internet", "slow_speed", "billing", "other")


@dataclass(frozen=True)
class TicketResult:
    ticket_id: int
    is_new: bool
    outage_eta: str | None  # text as stored, or None when there is no outage or ETA


def open_or_reuse_ticket(customer_id: int, category: str, summary: str) -> TicketResult:
    with connect() as conn:
        try:
            # One transaction: the ticket and its first events are written together, or not at all.
            with conn.transaction():
                outage = conn.execute(
                    "select o.id, o.eta from customers c "
                    "join outages o on o.area = c.area and o.status = 'active' "
                    "where c.id = %s order by o.started_at desc limit 1",
                    (customer_id,),
                ).fetchone()
                outage_id, eta = (outage if outage else (None, None))
                ticket_id = conn.execute(
                    "insert into tickets (customer_id, category, summary, outage_id) "
                    "values (%s, %s, %s, %s) returning id",
                    (customer_id, category, summary, outage_id),
                ).fetchone()[0]
                conn.execute(
                    "insert into ticket_events (ticket_id, kind, note) "
                    "values (%s, 'opened', 'Opened by chat.')",
                    (ticket_id,),
                )
                if outage_id is not None:
                    conn.execute(
                        "insert into ticket_events (ticket_id, kind, note) "
                        "values (%s, 'linked_outage', %s)",
                        (ticket_id, f"Linked to outage {outage_id}."),
                    )
            return TicketResult(ticket_id, True, _eta_text(eta))
        except psycopg.errors.UniqueViolation:
            # The transaction above was rolled back. Read the ticket that already exists.
            row = conn.execute(
                "select t.id, o.eta from tickets t "
                "left join outages o on o.id = t.outage_id "
                "where t.customer_id = %s and t.category = %s and t.status <> 'resolved'",
                (customer_id, category),
            ).fetchone()
            return TicketResult(row[0], False, _eta_text(row[1]))


def _eta_text(eta) -> str | None:
    return None if eta is None else f"{eta:%d %b %H:%M}"

"""Bill credits. The database and this module both refuse anything over one month's fee."""

from desk.db import connect


class CreditRefused(Exception):
    """A credit was refused. The message is a sentence the customer can read."""


def within_cap(amount: int, monthly_fee: int) -> bool:
    return 0 < amount <= monthly_fee


def record_credit(customer_id: int, ticket_id: int, amount: int, approved_by: str = "staff") -> str:
    """Write one credits row after a human has approved. Refuses other customers' tickets and over-cap amounts."""
    with connect() as conn:
        with conn.transaction():
            owner = conn.execute(
                "select customer_id from tickets where id = %s", (ticket_id,)
            ).fetchone()
            if owner is None or owner[0] != customer_id:
                raise CreditRefused("I can't find that ticket on your account.")
            fee = conn.execute(
                "select monthly_fee from customers where id = %s", (customer_id,)
            ).fetchone()[0]
            if not within_cap(amount, fee):
                raise CreditRefused(
                    f"A credit cannot be more than one month's fee of Rs {fee}."
                )
            credit_id = conn.execute(
                "insert into credits (ticket_id, customer_id, amount, approved_by) "
                "values (%s, %s, %s, %s) returning id",
                (ticket_id, customer_id, amount, approved_by),
            ).fetchone()[0]
            conn.execute(
                "insert into ticket_events (ticket_id, kind, note) values (%s, 'credit', %s)",
                (ticket_id, f"Credit of Rs {amount} approved by {approved_by}."),
            )
    return f"Credit of Rs {amount} recorded on ticket {ticket_id} (credit {credit_id})."

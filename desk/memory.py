"""Conversation memory in Neon. Each customer's chat is one thread, saved in Postgres."""

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from desk.config import require


def make_checkpointer(url_name: str = "DATABASE_URL") -> PostgresSaver:
    """A saver on its own connection. PostgresSaver needs autocommit and dict rows."""
    conn = psycopg.connect(
        require(url_name),
        autocommit=True,
        prepare_threshold=0,
        row_factory=dict_row,
        connect_timeout=10,
    )
    saver = PostgresSaver(conn)
    saver.setup()  # creates the checkpoint tables if they are missing; safe to repeat
    return saver


def thread_id_for(customer_id: int, chat: str = "chat") -> str:
    return f"customer-{customer_id}-{chat}"

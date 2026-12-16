"""Helpers for the Chainlit app: phone lookup in plain Python, and one shared async graph."""

import re

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row

from desk.config import require
from desk.db import connect
from desk.graph import build_desk_graph

_graph = None


def normalise_phone(text: str) -> str | None:
    """'03000000102', '0300 0000102' and '0300-0000102' all become '0300-0000102'."""
    digits = re.sub(r"\D", "", text)
    if len(digits) != 11:
        return None
    return f"{digits[:4]}-{digits[4:]}"


def find_customer_id(phone: str) -> int | None:
    with connect() as conn:
        row = conn.execute("select id from customers where phone = %s", (phone,)).fetchone()
    return None if row is None else row[0]


async def get_graph():
    """Built once per process. The saver's tables are created on first use."""
    global _graph
    if _graph is None:
        conn = await psycopg.AsyncConnection.connect(
            require("DATABASE_URL"), autocommit=True, prepare_threshold=0,
            row_factory=dict_row, connect_timeout=10,
        )
        saver = AsyncPostgresSaver(conn)
        await saver.setup()
        _graph = build_desk_graph(checkpointer=saver)
    return _graph

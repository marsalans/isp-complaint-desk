"""Database connections. Every query in this project goes through connect()."""

import psycopg

from desk.config import require


def connect(url_name: str = "DATABASE_URL") -> psycopg.Connection:
    """Open a synchronous connection to the Neon database named in .env."""
    return psycopg.connect(require(url_name), connect_timeout=10)

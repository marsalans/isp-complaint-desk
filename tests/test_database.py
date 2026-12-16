import pytest

from desk.db import connect


@pytest.mark.live
def test_database_answers_with_postgres_version():
    with connect() as conn:
        version = conn.execute("select version()").fetchone()[0]
    assert version.startswith("PostgreSQL")

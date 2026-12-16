import pytest

from desk.db import connect


@pytest.mark.live
def test_dev_branch_answers_with_postgres_version():
    with connect("TEST_DATABASE_URL") as conn:
        version = conn.execute("select version()").fetchone()[0]
    assert version.startswith("PostgreSQL")

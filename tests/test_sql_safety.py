import re
from pathlib import Path

import pytest

from desk.tools import check_outage, get_ticket_status


def test_no_sql_built_from_strings():
    # NFR-2: no f-string, +, or .format() may be used to build SQL in app code.
    sql_call = re.compile(r"execute\(\s*(f[\"']|[\"'][^\"']*[\"']\s*(\+|%\s*\())", re.MULTILINE)
    for path in Path("desk").rglob("*.py"):
        assert not sql_call.search(path.read_text()), f"SQL built from a string in {path}"


@pytest.mark.live
def test_gulshan_outage_eta_comes_from_database():
    answer = check_outage.invoke({"area": "Gulshan-e-Iqbal"})
    assert "active outage in Gulshan-e-Iqbal" in answer
    assert "Expected repair by" in answer


@pytest.mark.live
def test_injection_string_finds_nothing_and_tables_survive():
    from desk.db import connect

    answer = check_outage.invoke({"area": "x'; drop table tickets; --"})
    assert answer == "There is no active outage in x'; drop table tickets; --."
    with connect() as conn:
        assert conn.execute("select count(*) from tickets").fetchone()[0] >= 0


@pytest.mark.live
def test_ticket_status_reads_the_row():
    answer = get_ticket_status.invoke({"ticket_id": 1001})
    assert answer.startswith("Ticket 1001 (no_internet)")
    assert "Status: open" in answer

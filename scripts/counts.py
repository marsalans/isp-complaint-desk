"""Step 2: print the number of rows in each Complaint Desk table.

Run with:  uv run python -m scripts.counts
"""

import sys

from desk.db import connect

# Fixed queries, no values from outside, so nothing here is built from strings.
COUNT_QUERIES = (
    ("customers", "select count(*) from customers"),
    ("outages", "select count(*) from outages"),
    ("tickets", "select count(*) from tickets"),
    ("ticket_events", "select count(*) from ticket_events"),
    ("credits", "select count(*) from credits"),
)


def main() -> int:
    with connect() as conn:
        for label, query in COUNT_QUERIES:
            print(f"{label:<14} {conn.execute(query).fetchone()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

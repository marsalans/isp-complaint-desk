import threading

import pytest

from desk.db import connect
from desk.tickets import open_or_reuse_ticket

CUSTOMER = 2
CATEGORY = "no_internet"


@pytest.fixture
def clean_customer_2():
    """Remove any tickets this test opens, before and after, so dev stays tidy."""
    def wipe():
        with connect() as conn:
            conn.execute("delete from ticket_events where ticket_id in "
                         "(select id from tickets where customer_id = %s and category = %s)",
                         (CUSTOMER, CATEGORY))
            conn.execute("delete from tickets where customer_id = %s and category = %s",
                         (CUSTOMER, CATEGORY))
    wipe()
    yield
    wipe()


def count_open(customer_id):
    with connect() as conn:
        return conn.execute(
            "select count(*) from tickets where customer_id = %s and category = %s and status <> 'resolved'",
            (customer_id, CATEGORY),
        ).fetchone()[0]


@pytest.mark.live
def test_first_request_opens_ticket_linked_to_outage(clean_customer_2):
    result = open_or_reuse_ticket(CUSTOMER, CATEGORY, "My internet is down")
    assert result.is_new is True
    assert result.outage_eta is not None  # customer 2 is in the active Gulshan-e-Iqbal outage
    with connect() as conn:
        linked = conn.execute("select outage_id from tickets where id = %s", (result.ticket_id,)).fetchone()[0]
    assert linked == 1


@pytest.mark.live
def test_same_customer_same_category_reuses_ticket(clean_customer_2):
    first = open_or_reuse_ticket(CUSTOMER, CATEGORY, "Still down")
    second = open_or_reuse_ticket(CUSTOMER, CATEGORY, "Hello? Still no internet!")
    assert second.ticket_id == first.ticket_id
    assert second.is_new is False
    assert count_open(CUSTOMER) == 1


@pytest.mark.live
def test_simultaneous_requests_leave_one_row(clean_customer_2):
    barrier = threading.Barrier(2)
    results = []

    def request():
        barrier.wait()  # start both at the same moment
        results.append(open_or_reuse_ticket(CUSTOMER, CATEGORY, "Two at once"))

    threads = [threading.Thread(target=request) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 2
    assert sum(r.is_new for r in results) == 1
    assert len({r.ticket_id for r in results}) == 1
    assert count_open(CUSTOMER) == 1

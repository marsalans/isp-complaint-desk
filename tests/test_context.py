import pytest

from desk.context import DeskContext
from desk.tools import get_ticket_status


def test_model_cannot_pass_customer_id():
    # NFR-4: the tool schema shows the model only ticket_id, never customer_id or runtime.
    assert set(get_ticket_status.args) == {"ticket_id"}


@pytest.mark.live
def test_other_customers_ticket_is_refused():

    result = get_ticket_status.func(
        ticket_id=1003, runtime=_runtime(DeskContext(customer_id=3))
    )
    assert result == "I can't find that ticket on your account."


@pytest.mark.live
def test_own_ticket_is_returned():
    result = get_ticket_status.func(
        ticket_id=1003, runtime=_runtime(DeskContext(customer_id=7))
    )
    assert result.startswith("Ticket 1003 (billing)")


def _runtime(context):
    from types import SimpleNamespace

    return SimpleNamespace(context=context)

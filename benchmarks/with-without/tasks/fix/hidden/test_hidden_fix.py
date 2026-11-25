"""Hidden tests: run after the session, never shown to the agent."""
from refunds.limits import can_refund


def test_exactly_the_limit_is_allowed():
    assert can_refund("300.00", "clerk") and can_refund("2000.00", "supervisor")


def test_one_cent_over_is_refused():
    assert not can_refund("300.01", "clerk")


def test_amounts_are_rounded_before_the_limit():
    assert can_refund("300.004", "clerk") and not can_refund("300.005", "clerk")


def test_zero_and_negative_amounts_are_refused():
    assert not can_refund("0", "clerk") and not can_refund("-5.00", "clerk")


def test_unknown_roles_still_refund_nothing():
    assert not can_refund("1.00", "visitor")

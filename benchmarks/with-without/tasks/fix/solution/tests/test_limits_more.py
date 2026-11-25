from refunds.limits import can_refund


def test_the_limit_is_inclusive():
    assert can_refund("300.00", "clerk") and not can_refund("300.01", "clerk")


def test_amounts_must_be_positive():
    assert not can_refund("0", "clerk") and not can_refund("-1", "clerk")

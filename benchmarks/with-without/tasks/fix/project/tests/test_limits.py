from refunds.limits import can_refund


def test_a_clerk_refunds_a_small_amount():
    assert can_refund("42.50", "clerk")


def test_a_clerk_cannot_refund_more_than_the_limit():
    assert not can_refund("301.00", "clerk")


def test_an_unknown_role_refunds_nothing():
    assert not can_refund("1.00", "visitor")


def test_a_clerk_can_refund_exactly_the_limit():
    assert can_refund("300.00", "clerk")

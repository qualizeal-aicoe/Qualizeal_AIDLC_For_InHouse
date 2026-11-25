"""Refund limits by role: who may refund how much on their own, before a supervisor has to approve."""
from decimal import ROUND_HALF_UP, Decimal

LIMITS = {"clerk": Decimal("300.00"), "supervisor": Decimal("2000.00")}


def to_money(value) -> Decimal:
    """An amount in the currency's smallest unit: two decimals, half up."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def can_refund(amount, role: str) -> bool:
    """True when this role may refund the amount on its own.

    Amounts must be positive. The limit is inclusive: a clerk may refund exactly 300.00."""
    limit = LIMITS.get(role)
    if limit is None:
        return False
    money = to_money(amount)
    return Decimal("0") < money <= limit

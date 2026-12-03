"""UGX money helper: Decimal, two decimal places (project assumption)."""
from decimal import Decimal, ROUND_HALF_UP

CENTS = Decimal("0.01")

def to_money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENTS, rounding=ROUND_HALF_UP)

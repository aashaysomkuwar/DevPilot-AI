"""Conversions between decimal currency strings and integer cents."""
from decimal import Decimal, ROUND_HALF_UP

def to_cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_usd(cents):
    return f"{Decimal(cents) / 100:,.2f} USD"

"""Standard delivery is free on orders worth $50 or more."""
from decimal import Decimal


def delivery_fee(price, express=False):
    """Express delivery always includes a surcharge."""
    return (0 if price >= 5000 else 399) + (700 if express else 0)


def delivery_days(express):
    return 2 if express else 5

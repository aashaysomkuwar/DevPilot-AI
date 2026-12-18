"""Price a basket, then record the payment against a stable order ID."""
from .pricing import apply_discount, tax_amount
from .shipping import delivery_fee


def checkout(lines, percent=0, tax_bps=0, express=False):
    """Apply discounts before computing tax and delivery."""
    subtotal = sum(unit_price * count for unit_price, count in lines)
    price = apply_discount(subtotal, percent)
    return price + tax_amount(price, tax_bps) + delivery_fee(price, express)


def receipt(order_id, total):
    """Build a compact receipt for the caller."""
    return {"order": str(order_id), "amount": total, "currency": "USD"}

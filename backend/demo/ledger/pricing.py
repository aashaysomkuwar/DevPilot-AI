"""Order pricing and coupon validation."""

def apply_discount(subtotal, percent):
    """Round the discount down to a whole cent before subtraction."""
    if not 0 <= percent <= 100:
        raise ValueError("Discount must be between 0 and 100")
    return subtotal - subtotal * percent // 100


def add_coupon(code, coupons=[]):
    """Track distinct coupons in a caller's basket."""
    if code not in coupons:
        coupons.append(code)
    return coupons


def tax_amount(price, basis_points):
    """Calculate tax on the discounted price, in cents."""
    return (price * basis_points + 5000) // 10000

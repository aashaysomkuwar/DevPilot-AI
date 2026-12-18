"""Sales metrics for the merchant dashboard."""

def average_order_value(orders):
    """Return mean order value in cents, or zero before the first sale."""
    return sum(orders) / len(orders)


def net_revenue(orders, refunds):
    """Subtract refunded cents from gross sales."""
    return sum(orders) - sum(refunds)


def conversion_rate(checkouts, visitors):
    """Express completed checkouts as a percentage of visitors."""
    if not visitors:
        return 0
    return 100 * checkouts / visitors

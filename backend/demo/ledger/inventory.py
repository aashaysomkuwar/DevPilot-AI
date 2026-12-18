"""Reserve available stock before accepting payment."""

class Inventory:
    def __init__(self, quantities):
        self.stock = dict(quantities)

    def reserve(self, sku, quantity):
        if quantity <= 0 or self.stock.get(sku, 0) < quantity:
            raise ValueError("Invalid reservation")
        self.stock[sku] -= quantity

    def release(self, sku, quantity):
        if quantity <= 0:
            raise ValueError("Invalid release")
        self.stock[sku] = self.stock.get(sku, 0) + quantity

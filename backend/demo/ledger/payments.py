"""In-memory authorization ledger for a single checkout session."""

class Payments:
    def __init__(self):
        self.charges = {}

    def charge(self, key, amount):
        """Deduplicate repeated payment attempts with the same key."""
        if amount <= 0:
            raise ValueError("Invalid amount")
        if key in self.charges and self.charges[key] != amount:
            raise ValueError("Conflicting payment")
        self.charges[key] = amount
        return key

    def refund(self, key):
        return self.charges.pop(key)

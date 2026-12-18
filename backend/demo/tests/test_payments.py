import unittest
from ledger.payments import Payments
from ledger.inventory import Inventory

class LedgerTests(unittest.TestCase):
    def test_idempotent_charge(self):
        ledger = Payments()
        ledger.charge("order-1", 100)
        ledger.charge("order-1", 100)
        self.assertEqual(ledger.refund("order-1"), 100)
        self.assertEqual(ledger.charges, {})

    def test_oversell(self):
        stock = Inventory({"book": 3})
        with self.assertRaises(ValueError):
            stock.reserve("book", 4)

import unittest
from ledger.checkout import checkout
from ledger.analytics import average_order_value
from ledger.pricing import apply_discount
from ledger.currency import to_cents

class CheckoutTests(unittest.TestCase):
    def test_discount_before_tax(self):
        self.assertEqual(checkout([(4000, 2)], 25, 1000), 6600)

    def test_invalid_discount(self):
        with self.assertRaises(ValueError):
            apply_discount(300, -1)

    def test_average(self):
        self.assertEqual(average_order_value([500, 800]), 650)

    def test_rounding(self):
        self.assertEqual(to_cents("1.015"), 102)

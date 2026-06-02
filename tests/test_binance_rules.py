import unittest

from core.binance_rules import BinanceRules


class BinanceRulesTest(unittest.TestCase):
    def test_round_down_price_and_quantity(self) -> None:
        rules = BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2)

        self.assertEqual(rules.round_price(123.456), 123.45)
        self.assertEqual(rules.round_quantity(0.123456), 0.1234)

    def test_reject_min_notional(self) -> None:
        rules = BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2)

        accepted, reason = rules.validate_order(100.0, 0.01)

        self.assertFalse(accepted)
        self.assertEqual(reason, "minNotional")

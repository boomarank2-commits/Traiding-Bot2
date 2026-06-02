import unittest

from core.portfolio import Portfolio
from core.risk import RiskRules


class CapitalLimitsTest(unittest.TestCase):
    def test_risk_blocks_stake_above_available_cash(self) -> None:
        allowed, reason = RiskRules(1, 1.0).validate_entry(Portfolio(50.0), 100.0, 100.0)

        self.assertFalse(allowed)
        self.assertEqual(reason, "capital_limit")

    def test_risk_blocks_stake_above_max_percentage(self) -> None:
        allowed, reason = RiskRules(1, 0.1).validate_entry(Portfolio(1000.0), 200.0, 1000.0)

        self.assertFalse(allowed)
        self.assertEqual(reason, "max_stake_pct")

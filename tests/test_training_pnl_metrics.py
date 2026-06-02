import inspect
import unittest

from backtest.runner import _phase_candidate_quality, _simulate_training_setup


class TrainingPnlMetricsTest(unittest.TestCase):
    def test_training_segment_loop_does_not_overwrite_aggregated_gross_profit(self) -> None:
        source = inspect.getsource(_simulate_training_setup)

        self.assertIn("gross_profit = sum(float(trade.get(\"gross_profit_usdc\", 0))", source)
        self.assertIn("position_gross_profit_usdc = (exit_price - entry_price) * quantity", source)
        self.assertIn("segment_nets[bucket] += position_gross_profit_usdc", source)
        self.assertNotIn("\n            gross_profit = (exit_price - entry_price) * quantity", source)

    def test_positive_aggregated_gross_profit_is_not_blocked_as_negative(self) -> None:
        quality_ok, reject_reason = _phase_candidate_quality(
            {
                "trades": 24,
                "active_days": 24,
                "net_profit_usdc": 12.0,
                "gross_profit_usdc": 30.0,
                "fees_usdc": 4.0,
                "slippage_usdc": 2.0,
                "profit_factor": 1.4,
                "profitable_training_segments": 2,
                "last_training_segment_net_usdc": 1.0,
            },
            phase_training_days=730,
            risk_profile="mittel",
        )

        self.assertTrue(quality_ok)
        self.assertIsNone(reject_reason)

    def test_negative_aggregated_gross_profit_still_blocks_candidate(self) -> None:
        quality_ok, reject_reason = _phase_candidate_quality(
            {
                "trades": 24,
                "active_days": 24,
                "net_profit_usdc": 12.0,
                "gross_profit_usdc": -1.0,
                "fees_usdc": 4.0,
                "slippage_usdc": 2.0,
                "profit_factor": 1.4,
                "profitable_training_segments": 2,
                "last_training_segment_net_usdc": 1.0,
            },
            phase_training_days=730,
            risk_profile="mittel",
        )

        self.assertFalse(quality_ok)
        self.assertEqual(reject_reason, "gross_profit_not_positive")


if __name__ == "__main__":
    unittest.main()

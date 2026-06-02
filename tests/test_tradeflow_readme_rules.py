from datetime import UTC, datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from backtest.runner import _freeze_router_artifact
from data_pipeline.tradeflow_features import _quality_report, merge_tradeflow_features


class TradeflowReadmeRulesTest(unittest.TestCase):
    def test_low_tradeflow_coverage_is_diagnostic_only(self) -> None:
        rows = _feature_rows(total=100, covered=10)
        report = _quality_report("ETHUSDC", rows, Path("tradeflow.csv"), Path("taker.csv"))

        self.assertTrue(report["included_in_backtest"])
        self.assertTrue(report["diagnostic_only"])
        self.assertFalse(report["tradeflow_usable"])
        self.assertFalse(report["positive_candidate_influence_allowed"])
        self.assertEqual(report["coverage_pct"], 10.0)

    def test_diagnostic_tradeflow_merge_does_not_write_positive_signal_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tradeflow.csv"
            path.write_text(
                "timestamp,tradeflow_source,tradeflow_missing,trade_count,taker_buy_count,taker_sell_count,"
                "taker_buy_volume,taker_sell_volume,taker_buy_pressure,taker_sell_pressure,buy_sell_imbalance,"
                "volume_imbalance,aggressive_flow,tradeflow_momentum,rolling_tradeflow_1m,rolling_tradeflow_5m,"
                "rolling_tradeflow_15m,rolling_tradeflow_30m,lookahead_safe\n"
                "2026-01-01T00:00:00+00:00,agg_trades,False,10,9,1,9,1,0.9,0.1,0.8,0.8,1.2,0.4,0.8,0.7,0.6,0.5,True\n",
                encoding="utf-8",
            )
            rows = [{"timestamp": datetime(2026, 1, 1, tzinfo=UTC)}]
            merge_tradeflow_features(
                rows,
                {
                    "tradeflow_feature_path": str(path),
                    "positive_candidate_influence_allowed": False,
                },
            )

        self.assertEqual(rows[0]["taker_buy_pressure"], 0.0)
        self.assertEqual(rows[0]["volume_imbalance"], 0.0)
        self.assertEqual(rows[0]["tradeflow_momentum"], 0.0)
        self.assertTrue(rows[0]["tradeflow_diagnostic_only"])
        self.assertFalse(rows[0]["tradeflow_usable"])

    def test_router_artifact_keeps_tradeflow_diagnostic_truth(self) -> None:
        timestamp = datetime(2026, 1, 1, tzinfo=UTC)
        artifact = _freeze_router_artifact(
            "run_test",
            {"symbol": "ETHUSDC"},
            [],
            {},
            {
                "included_in_backtest": True,
                "diagnostic_only": True,
                "tradeflow_usable": False,
                "positive_candidate_influence_allowed": False,
                "rows": 100,
                "missing_rows": 90,
                "covered_rows": 10,
                "coverage_pct": 10.0,
                "missing_pct": 90.0,
                "reason_if_diagnostic_only": "coverage_below_positive_use_threshold",
            },
            [{"timestamp": timestamp}],
            [{"timestamp": timestamp}],
        )

        profile = artifact["tradeflow_profile"]
        self.assertTrue(profile["included_in_backtest"])
        self.assertTrue(profile["diagnostic_only"])
        self.assertFalse(profile["tradeflow_usable"])
        self.assertFalse(profile["positive_candidate_influence_allowed"])
        self.assertEqual(profile["coverage_pct"], 10.0)


def _feature_rows(total: int, covered: int) -> list[dict]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = []
    for index in range(total):
        rows.append(
            {
                "timestamp": (start + timedelta(minutes=index)).isoformat(),
                "tradeflow_missing": index >= covered,
                "tradeflow_source": "agg_trades" if index < covered else "missing",
            }
        )
    return rows


if __name__ == "__main__":
    unittest.main()

from datetime import UTC, datetime, timedelta
import unittest

from backtest.runner import (
    _cluster_normalization,
    _cluster_profile_from_centroid,
    _discover_phase_clusters,
    _progress,
    _select_situation_cluster_count,
)


class ReadmeClusterDiscoveryTest(unittest.TestCase):
    def test_cluster_selection_is_not_legacy_capped_at_24(self) -> None:
        selection = _select_situation_cluster_count(52560, "mittel")

        self.assertGreater(selection["selected_cluster_count"], 24)
        self.assertLessEqual(selection["selected_cluster_count"], 100)
        self.assertFalse(selection["legacy_hard_cap_24_active"])
        self.assertEqual(selection["readme_allowed_max_cluster_count"], 100)

    def test_risk_profile_can_expand_or_contract_search_granularity(self) -> None:
        conservative = _select_situation_cluster_count(3600, "leicht")
        normal = _select_situation_cluster_count(3600, "mittel")
        aggressive = _select_situation_cluster_count(3600, "stark")

        self.assertLess(conservative["selected_cluster_count"], normal["selected_cluster_count"])
        self.assertGreater(aggressive["selected_cluster_count"], normal["selected_cluster_count"])
        self.assertLessEqual(aggressive["selected_cluster_count"], 100)

    def test_phase_discovery_reports_progress_steps(self) -> None:
        calls = []

        def callback(step: str, processed: int, total: int, cluster_count: int | None) -> None:
            calls.append((step, processed, total, cluster_count))

        discovery = _discover_phase_clusters(_feature_rows(900), "mittel", callback)
        steps = {call[0] for call in calls}

        self.assertIn("sampling_training_vectors", steps)
        self.assertIn("running_kmeans", steps)
        self.assertIn("assigning_training_vectors", steps)
        self.assertIn("phase_discovery_completed", steps)
        self.assertGreater(discovery["cluster_selection"]["selected_cluster_count"], 0)

    def test_progress_payload_contains_phase_discovery_heartbeat_fields(self) -> None:
        payload = _progress(
            "run_test",
            "running",
            "phase_discovery",
            5,
            {"default_time_budget_minutes": 1, "risk_profile": "mittel"},
            current_phase_discovery_step="running_kmeans",
            processed_vectors=100,
            total_vectors=500,
            current_cluster_count=18,
            tested_cluster_count=18,
            current_feature_group="market_context_microstructure_features",
        )

        self.assertEqual(payload["current_phase_discovery_step"], "running_kmeans")
        self.assertEqual(payload["processed_vectors"], 100)
        self.assertEqual(payload["total_vectors"], 500)
        self.assertEqual(payload["current_cluster_count"], 18)
        self.assertEqual(payload["tested_cluster_count"], 18)
        self.assertEqual(payload["current_feature_group"], "market_context_microstructure_features")

    def test_cluster_strategy_assignment_uses_higher_timeframe_families(self) -> None:
        vector = [
            0.0005,
            0.002,
            0.003,
            0.004,
            0.02,
            0.05,
            0.004,
            0.008,
            1.1,
            0.0004,
            0.001,
            0.001,
            1.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.5,
        ]
        stats = _cluster_normalization([vector, vector])

        profile = _cluster_profile_from_centroid("cluster_test", [0.0] * len(vector), stats)

        self.assertIn("weekly_momentum", profile["allowed_strategies"])
        self.assertIn("daily_trend", profile["allowed_strategies"])


def _feature_rows(total: int) -> list[dict]:
    start = datetime(2025, 1, 1, tzinfo=UTC)
    rows = []
    for index in range(total):
        rows.append(
            {
                "timestamp": start + timedelta(minutes=index),
                "symbol": "ETHUSDC",
                "open": 100 + index * 0.001,
                "high": 101 + index * 0.001,
                "low": 99 + index * 0.001,
                "close": 100.5 + index * 0.001,
                "volume": 10 + (index % 5),
                "ret_5m": (index % 7) * 0.0001,
                "ret_15m": (index % 11) * 0.0001,
                "ret_30m": (index % 13) * 0.0001,
                "ret_1h": (index % 17) * 0.0001,
                "ret_1d": (index % 19) * 0.0001,
                "ret_7d": (index % 23) * 0.0001,
                "range_15m": 0.002 + (index % 3) * 0.0001,
                "range_1h": 0.006 + (index % 4) * 0.0001,
                "volume_sum_5m": 50 + index % 8,
                "volume_sum_1h": 600 + index % 17,
                "btc_ret_1h": (index % 5) * 0.0001,
                "ethbtc_ret_1h": (index % 6) * 0.0001,
                "btc_alignment": index % 2 == 0,
                "ethbtc_alignment": index % 3 == 0,
                "taker_buy_pressure": 0.0,
                "volume_imbalance": 0.0,
                "tradeflow_momentum": 0.0,
            }
        )
    return rows


if __name__ == "__main__":
    unittest.main()

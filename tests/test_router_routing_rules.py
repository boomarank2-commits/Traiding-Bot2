import unittest

from backtest.runner import _route_blindtest_decision, _router_index


class RouterRoutingRulesTest(unittest.TestCase):
    def test_detected_situation_without_setup_does_not_fall_back_to_phase(self) -> None:
        router = _router_index(
            {
                "setups": [
                    {
                        "phase_id": "phase_a",
                        "phase_name": "Phase A",
                        "situation_id": "situation_known",
                        "setup_id": "setup_known",
                        "selected_strategy": "trend_follow",
                        "trade_allowed": True,
                        "adoption_allowed": True,
                        "candidate_eligible_for_adoption": True,
                    }
                ]
            }
        )
        detected = {
            "phase_id": "phase_a",
            "phase_name": "Phase A",
            "situation_id": "situation_unknown",
            "selected_strategy": "trend_follow",
            "trade_allowed": True,
            "confidence": 0.8,
        }

        routed = _route_blindtest_decision(detected, router, 1000)

        self.assertFalse(routed["trade_allowed"])
        self.assertEqual(routed["no_trade_reason"], "router_no_setup_for_detected_situation")
        self.assertEqual(routed["situation_id"], "situation_unknown")

    def test_phase_fallback_is_only_for_legacy_records_without_situation_id(self) -> None:
        router = _router_index(
            {
                "setups": [
                    {
                        "phase_id": "phase_a",
                        "phase_name": "Phase A",
                        "selected_strategy": "trend_follow",
                        "trade_allowed": True,
                        "adoption_allowed": True,
                        "candidate_eligible_for_adoption": True,
                    }
                ]
            }
        )
        detected = {
            "phase_id": "phase_a",
            "phase_name": "Phase A",
            "selected_strategy": "trend_follow",
            "trade_allowed": True,
            "confidence": 0.8,
        }

        routed = _route_blindtest_decision(detected, router, 1000)

        self.assertTrue(routed["trade_allowed"])
        self.assertEqual(routed["phase_id"], "phase_a")

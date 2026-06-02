from datetime import UTC, datetime
import unittest

from backtest.reports import (
    DAILY_RESULT_FIELDS,
    EXIT_DIAGNOSTIC_FIELDS,
    MARKET_PHASE_FIELDS,
    PHASE_LEARNING_FIELDS,
    PHASE_PERFORMANCE_FIELDS,
    PHASE_SETUP_PERFORMANCE_FIELDS,
    RAW_SIGNAL_DIAGNOSTIC_FIELDS,
    ROUTER_DECISION_FIELDS,
    STRATEGY_BREAKDOWN_FIELDS,
    STRATEGY_SWITCH_FIELDS,
    SUMMARY_FIELDS,
    TOP_CANDIDATE_FIELDS,
    TRADE_FIELDS,
)
from backtest.runner import (
    _candidate_record,
    _optimizer_report,
    _phase_setup_performance_rows,
    _router_decision_row,
    _situation_landscape_assessment,
)


class ReportsSchemaTest(unittest.TestCase):
    def test_summary_schema_contains_blindtest_day_fields(self) -> None:
        self.assertTrue(
            {
                "positive_days",
                "negative_days",
                "neutral_days",
                "no_trade_days",
                "days_sum_check",
                "router_trade_signals",
                "engine_entry_attempts",
                "engine_entry_executions",
                "engine_entry_rejections",
                "cluster_performance_metric_basis",
                "situation_landscape_assessment",
                "broad_robust_landscape_learned",
                "next_bottleneck",
            }.issubset(SUMMARY_FIELDS)
        )

    def test_report_schemas_expose_situation_setup_and_strategy_variant(self) -> None:
        required_setup_fields = {
            "situation_id",
            "setup_id",
            "strategy_family",
            "strategy_variant",
        }
        for fields in [
            TRADE_FIELDS,
            STRATEGY_BREAKDOWN_FIELDS,
            PHASE_PERFORMANCE_FIELDS,
            TOP_CANDIDATE_FIELDS,
            RAW_SIGNAL_DIAGNOSTIC_FIELDS,
            EXIT_DIAGNOSTIC_FIELDS,
        ]:
            self.assertTrue(required_setup_fields.issubset(set(fields)), fields)

    def test_router_transition_reports_expose_from_to_situation_context(self) -> None:
        self.assertTrue(
            {
                "from_situation_id",
                "to_situation_id",
                "from_setup_id",
                "to_setup_id",
                "from_strategy_family",
                "to_strategy_family",
                "from_strategy_variant",
                "to_strategy_variant",
            }.issubset(set(STRATEGY_SWITCH_FIELDS))
        )

    def test_router_decision_report_exposes_each_blindtest_decision_context(self) -> None:
        self.assertTrue(
            {
                "timestamp",
                "situation_id",
                "setup_id",
                "router_key",
                "selected_strategy_family",
                "selected_strategy_variant",
                "decision",
                "router_signal",
                "engine_entry_attempted",
                "engine_entry_executed",
                "engine_entry_rejected",
                "rejection_reason",
                "trade_allowed",
                "adoption_allowed",
                "candidate_eligible_for_adoption",
                "no_trade_reason",
                "lookahead_safe",
            }.issubset(set(ROUTER_DECISION_FIELDS))
        )

    def test_phase_and_daily_reports_do_not_hide_situation_context(self) -> None:
        self.assertTrue({"situation", "setup_id", "strategy_family", "strategy_variant"}.issubset(set(DAILY_RESULT_FIELDS)))
        self.assertTrue({"situation_id", "setup_id", "selected_strategy_family", "selected_strategy_variant"}.issubset(set(MARKET_PHASE_FIELDS)))
        self.assertTrue(
            {
                "situation_id",
                "setup_id",
                "selected_strategy_family",
                "selected_strategy_variant",
                "training_usdc_per_total_day",
                "training_usdc_per_active_cluster_day",
                "training_usdc_per_trade",
                "blind_usdc_per_total_day",
                "blind_usdc_per_active_cluster_day",
                "blind_usdc_per_trade",
            }.issubset(set(PHASE_SETUP_PERFORMANCE_FIELDS))
        )
        self.assertTrue(
            {
                "situation_id",
                "setup_id",
                "selected_strategy_family",
                "selected_strategy_variant",
                "active_cluster_days",
                "active_trade_days",
                "training_usdc_per_total_day",
                "training_usdc_per_active_cluster_day",
                "training_usdc_per_trade",
            }.issubset(set(PHASE_LEARNING_FIELDS))
        )

    def test_router_decision_row_exposes_engine_entry_rejection(self) -> None:
        row = _router_decision_row(
            datetime(2026, 1, 1, tzinfo=UTC),
            {
                "phase_id": "cluster_01",
                "phase_name": "cluster_01",
                "situation_id": "cluster_01",
                "selected_strategy": "weekly_momentum",
                "trade_allowed": True,
                "adoption_allowed": True,
                "candidate_eligible_for_adoption": True,
            },
            "trade",
            "capital_limit",
            engine_entry_attempted=True,
            engine_entry_executed=False,
            rejection_reason="capital_limit",
        )

        self.assertEqual(row["router_signal"], "trade")
        self.assertTrue(row["engine_entry_attempted"])
        self.assertFalse(row["engine_entry_executed"])
        self.assertTrue(row["engine_entry_rejected"])
        self.assertEqual(row["rejection_reason"], "capital_limit")

    def test_optimizer_report_preserves_training_valid_candidate_count(self) -> None:
        report = _optimizer_report(
            "run_test",
            datetime(2026, 1, 1, tzinfo=UTC),
            {"default_time_budget_minutes": 60, "risk_profile": "mittel"},
            False,
            {
                "candidate_eligible_for_adoption": False,
                "activity_floor_met": False,
                "total_profit_usdc": -1,
                "days_sum_check": 365,
                "blind_days": 365,
                "capital_violation": False,
                "binance_rules_valid": True,
                "data_quality_valid": True,
                "lookahead_safe": True,
                "overfit_guard_passed": False,
            },
            {"candidates_checked": 200, "valid_candidates_found": 37, "invalid_candidates": 163},
        )

        self.assertEqual(report["valid_candidates_found"], 37)

    def test_training_candidate_record_marks_locally_valid_candidate(self) -> None:
        record = _candidate_record(
            "stage1",
            {"phase_id": "cluster_01", "phase_name": "cluster_01", "situation_id": "cluster_01"},
            {"selected_strategy": "trend_follow", "setup_id": "cluster_01", "edge_hypothesis": "test"},
            {"trades": 10, "active_days": 10, "net_profit_usdc": 1.0},
            None,
        )

        self.assertTrue(record["candidate_eligible_for_adoption"])
        self.assertIn("usdc_per_active_cluster_day", record)
        self.assertIn("usdc_per_trade", record)

    def test_phase_setup_performance_uses_active_cluster_days_not_total_training_days(self) -> None:
        rows = _phase_setup_performance_rows(
            [
                {
                    "phase_id": "cluster_12",
                    "phase_name": "cluster_12",
                    "situation_id": "cluster_12",
                    "setup_id": "cluster_12_weekly_momentum",
                    "selected_strategy": "weekly_momentum",
                    "trade_allowed": True,
                    "adoption_allowed": True,
                    "take_profit_pct": 0.01,
                    "stop_loss_pct": 0.005,
                    "trailing_stop_pct": 0.0,
                    "position_size_usdc": 100,
                    "training_days": 730,
                    "training_active_cluster_days": 8,
                    "training_active_trade_days": 6,
                    "training_trades": 26,
                    "training_usdc_per_day": 0.001,
                    "training_usdc_per_total_day": 0.001,
                    "training_usdc_per_active_cluster_day": 0.09125,
                    "training_usdc_per_trade": 0.028077,
                    "training_win_rate_pct": 55,
                    "robustness_score": 1.5,
                }
            ],
            [],
            [],
        )

        self.assertEqual(rows[0]["training_active_cluster_days"], 8)
        self.assertEqual(rows[0]["training_active_trade_days"], 6)
        self.assertNotEqual(rows[0]["training_active_cluster_days"], rows[0]["training_days"])
        self.assertEqual(rows[0]["training_usdc_per_active_cluster_day"], 0.09125)

    def test_situation_landscape_assessment_flags_weekly_momentum_only_bottleneck(self) -> None:
        assessment = _situation_landscape_assessment(
            [
                {
                    "phase_id": "cluster_12",
                    "situation_id": "cluster_12",
                    "selected_strategy": "weekly_momentum",
                    "trade_allowed": True,
                    "adoption_allowed": True,
                    "candidate_eligible_for_adoption": True,
                },
                {
                    "phase_id": "cluster_03",
                    "situation_id": "cluster_03",
                    "selected_strategy": "cost_reduction_no_trade",
                    "trade_allowed": False,
                    "no_trade_reason": "training_net_profit_not_positive",
                },
            ],
            [{"phase_id": "cluster_12", "situation_id": "cluster_12", "net_profit_usdc": -1}],
            [
                {
                    "phase_id": "cluster_12",
                    "situation_id": "cluster_12",
                    "router_signal": "trade",
                    "engine_entry_executed": False,
                    "engine_entry_rejected": True,
                    "rejection_reason": "minNotional",
                }
            ],
            -1.0,
        )

        self.assertFalse(assessment["broad_robust_landscape_learned"])
        self.assertTrue(assessment["weekly_momentum_only"])
        self.assertEqual(assessment["next_bottleneck"], "strategy_family_breadth_too_narrow_weekly_momentum_only")
        self.assertEqual(assessment["engine_rejection_reasons"], {"minNotional": 1})

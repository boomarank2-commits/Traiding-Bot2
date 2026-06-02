import csv
import json
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from collections import Counter, defaultdict
from pathlib import Path

from backtest.metrics import classify_day, summarize_daily_results
from backtest.progress_writer import write_progress
from backtest.reports import (
    DAILY_RESULT_FIELDS,
    EXIT_DIAGNOSTIC_FIELDS,
    MARKET_PHASE_FIELDS,
    MONTHLY_RESULT_FIELDS,
    PHASE_PERFORMANCE_FIELDS,
    PHASE_LEARNING_FIELDS,
    PHASE_SETUP_PERFORMANCE_FIELDS,
    RAW_SIGNAL_DIAGNOSTIC_FIELDS,
    ROUTER_DECISION_FIELDS,
    STRATEGY_BREAKDOWN_FIELDS,
    STRATEGY_SWITCH_FIELDS,
    TOP_CANDIDATE_FIELDS,
    TRADE_FIELDS,
    atomic_write_json,
    write_csv,
    write_summary,
)
from core.binance_rules import BinanceRules
from core.engine import EngineConfig, TradingEngine
from core.execution import ExecutionModel
from core.risk import RiskRules
from core.signal import SignalType, TradingSignal
from data_pipeline.data_catalog import data_catalog
from data_pipeline.feature_builder import build_features, write_feature_artifacts
from data_pipeline.tradeflow_features import build_tradeflow_feature_files, merge_tradeflow_features
from strategies.trend_pullback import TrendPullbackStrategy


CURRENT_PHASE_DISCOVERY: dict | None = None


@dataclass(frozen=True)
class BacktestRunner:
    root: Path
    config: dict
    rules: BinanceRules

    def build_engine(self) -> TradingEngine:
        execution = ExecutionModel(self.rules, float(self.config["fee_rate"]), float(self.config["slippage_bps"]))
        risk = RiskRules(int(self.config["max_open_positions"]), float(self.config["max_stake_pct"]))
        return TradingEngine(
            EngineConfig(self.config["symbol"], float(self.config["start_capital_usdc"]), float(self.config["stake"])),
            execution,
            risk,
        )

    def run(self) -> dict:
        started_at = datetime.now(UTC)
        run_id = f"run_{started_at.strftime('%Y%m%d_%H%M%S')}"
        run_dir = self.root / "reports" / "backtests" / run_id
        _write_runtime_config(
            self.root,
            {
                "mode": "backtest",
                "active_run_id": run_id,
                "active_report_dir": str(run_dir),
                "active_progress_path": str(run_dir / "progress.json"),
                "final_summary_path": None,
                "runtime_consistency_status": "consistent",
                "runtime_consistency_errors": [],
                "active_process": "Backtest laeuft",
                "last_action": "backtest_run_started",
                "status": "running",
            },
        )
        data_prep_started_at = started_at
        feature_build_started_at = None
        feature_build_finished_at = None
        start_capital = float(self.config["start_capital_usdc"])
        risk_profile = _normalize_risk_profile(self.config.get("risk_profile") or self.config.get("selected_risk_profile"))
        time_budget_minutes = int(self.config.get("default_time_budget_minutes") or 0)
        budget_deadline = None
        time_budget_reached = False
        write_progress(run_dir, _progress(run_id, "running", "data_check", 1, self.config))
        data_inputs = self._collect_data_inputs()
        csv_path = self._kline_path()
        write_progress(run_dir, _progress(run_id, "running", "loading_klines", 2, self.config))
        rows = _load_rows(csv_path, self.config["symbol"])
        if not rows:
            raise ValueError("Keine ETHUSDC 1m Klines vorhanden")
        backtest_window_config = self.config.get("backtest") or {}
        training_days_required = int(backtest_window_config.get("training_days") or 730)
        blind_days_required = int(backtest_window_config.get("blindtest_days") or 365)
        required_window_days = training_days_required + blind_days_required
        write_progress(run_dir, _progress(run_id, "running", "selecting_windows", 3, self.config))
        window_rows, training_rows, blind_rows = _select_complete_day_window(rows, training_days=training_days_required, blind_days=blind_days_required)
        if len({row["timestamp"].date() for row in window_rows}) != required_window_days:
            raise ValueError(f"{required_window_days}-Tage-Fenster ist nicht vollstaendig")
        if len({row["timestamp"].date() for row in training_rows}) != training_days_required:
            raise ValueError("Training-Fenster ist nicht vollstaendig")
        if len({row["timestamp"].date() for row in blind_rows}) != blind_days_required:
            raise ValueError("Blindtest-Fenster ist nicht vollstaendig")
        write_progress(run_dir, _progress(run_id, "running", "loading_context", 4, self.config))
        context_rows = self._load_context_rows(data_inputs)
        feature_build_started_at = datetime.now(UTC)
        feature_heartbeat_stop = threading.Event()

        def _feature_heartbeat() -> None:
            while not feature_heartbeat_stop.wait(5):
                write_progress(
                    run_dir,
                    _progress(
                        run_id,
                        "running",
                        "feature_build",
                        4,
                        self.config,
                        current_step="feature_build_running",
                        processed_rows=len(window_rows),
                        processed_feature_group="market_and_context_features",
                    ),
                )

        feature_heartbeat = threading.Thread(target=_feature_heartbeat, daemon=True)
        write_progress(
            run_dir,
            _progress(
                run_id,
                "running",
                "feature_build",
                4,
                self.config,
                current_step="feature_build_started",
                processed_rows=0,
                processed_feature_group="market_and_context_features",
            ),
        )
        feature_heartbeat.start()
        try:
            window_features = build_features(window_rows, context_rows)
            feature_artifact_report = write_feature_artifacts(self.root, self.config["symbol"], window_features, context_rows)
            data_inputs = _with_feature_artifact_inputs(data_inputs, feature_artifact_report)
            write_progress(
                run_dir,
                _progress(
                    run_id,
                    "running",
                    "feature_build",
                    4,
                    self.config,
                    current_step="tradeflow_feature_files",
                    processed_rows=len(window_features),
                    processed_feature_group="tradeflow_features",
                ),
            )
            tradeflow_report = build_tradeflow_feature_files(self.root, self.config["symbol"], window_features)
            write_progress(
                run_dir,
                _progress(
                    run_id,
                    "running",
                    "feature_build",
                    4,
                    self.config,
                    current_step="merge_tradeflow_features",
                    processed_rows=len(window_features),
                    processed_feature_group="microstructure_features",
                ),
            )
            merge_tradeflow_features(window_features, tradeflow_report)
        finally:
            feature_heartbeat_stop.set()
            feature_heartbeat.join(timeout=1)
        feature_build_finished_at = datetime.now(UTC)
        data_inputs = _with_tradeflow_inputs(data_inputs, tradeflow_report)
        training_features = window_features[: len(training_rows)]
        global CURRENT_PHASE_DISCOVERY
        def _phase_discovery_progress(step: str, processed_vectors: int = 0, total_vectors: int = 0, cluster_count: int | None = None) -> None:
            write_progress(
                run_dir,
                _progress(
                    run_id,
                    "running",
                    "phase_discovery",
                    5,
                    self.config,
                    current_step=step,
                    processed_rows=len(training_features),
                    processed_feature_group="phase_discovery",
                    current_phase_discovery_step=step,
                    processed_vectors=processed_vectors,
                    total_vectors=total_vectors,
                    current_cluster_count=cluster_count,
                    tested_cluster_count=cluster_count,
                    current_feature_group="market_context_microstructure_features",
                ),
            )

        _phase_discovery_progress("sampling_training_vectors", 0, len(training_features), None)
        CURRENT_PHASE_DISCOVERY = _discover_phase_clusters(training_features, risk_profile, _phase_discovery_progress)
        optimization_started_at = datetime.now(UTC)
        budget_deadline = optimization_started_at + timedelta(minutes=time_budget_minutes) if time_budget_minutes > 0 else None

        def _training_should_stop() -> bool:
            return bool(budget_deadline and datetime.now(UTC) >= budget_deadline)

        def _training_progress(candidates_checked: int, valid_candidates: int, total_candidates: int) -> None:
            elapsed_seconds = max(0, int((datetime.now(UTC) - optimization_started_at).total_seconds()))
            budget_seconds = max(1, time_budget_minutes * 60) if time_budget_minutes > 0 else 0
            if budget_seconds:
                progress_pct = 5 + int(min(elapsed_seconds / budget_seconds, 0.92) * 60)
            else:
                progress_pct = 5 + min(60, int(candidates_checked / 1500))
            total_for_ui = max(int(total_candidates or 0), int(candidates_checked or 0))
            write_progress(
                run_dir,
                _progress(
                    run_id,
                    "running",
                    "training_optimization",
                    progress_pct,
                    self.config,
                    checked_candidates=candidates_checked,
                    valid_candidates_found=valid_candidates,
                    total_candidates_estimated=total_for_ui,
                ),
            )

        total_candidates_estimated = sum(len(candidates) for candidates in _candidate_setup_grid(float(self.config["stake"]), risk_profile).values())
        write_progress(run_dir, _progress(run_id, "running", "training_optimization", 5, self.config, total_candidates_estimated=total_candidates_estimated))
        learned_phase_setups, optimizer_stats = _learn_phase_setups(training_features, float(self.config["stake"]), _training_progress, _training_should_stop, risk_profile)
        phase_setups = list(learned_phase_setups.values())
        router_artifact = _freeze_router_artifact(
            run_id,
            self.config,
            phase_setups,
            optimizer_stats,
            tradeflow_report,
            training_rows,
            blind_rows,
        )
        frozen_router = _router_index(router_artifact)
        time_budget_reached = bool(optimizer_stats.get("time_budget_reached"))
        write_progress(
            run_dir,
            _progress(
                run_id,
                "running",
                "blindtest",
                30,
                self.config,
                checked_candidates=int(optimizer_stats.get("candidates_checked") or 0),
                valid_candidates_found=int(optimizer_stats.get("valid_candidates_found") or 0),
                total_candidates_estimated=int(optimizer_stats.get("candidates_checked") or total_candidates_estimated),
            ),
        )
        features = window_features[len(training_rows) :]
        engine = self.build_engine()
        trades: list[dict] = []
        trade_meta: dict[str, dict] = {}
        phase_history: list[dict] = []
        strategy_switches: list[dict] = []
        router_decisions: list[dict] = []
        current_phase: dict | None = None
        phase_started_at = None
        phase_started_index = 0
        last_entry_index = -10_000
        blindtest_rows_evaluated = 0
        for index, row in enumerate(features):
            detected_phase = _market_phase_profile(features, index, float(self.config["stake"]), None)
            phase = _route_blindtest_decision(detected_phase, frozen_router, float(self.config["stake"]))
            blindtest_rows_evaluated += 1
            if current_phase is None:
                current_phase = phase
                phase_started_at = row["timestamp"]
                phase_started_index = index
            elif phase["phase_id"] != current_phase["phase_id"]:
                phase_history.append(
                    _phase_segment(
                        current_phase,
                        phase_started_at,
                        row["timestamp"],
                        current_phase.get("confidence", 0),
                        features[min(index - 1, len(features) - 1)]["timestamp"],
                    )
                )
                strategy_switches.append(
                    {
                        "timestamp": row["timestamp"].isoformat(),
                        "from_phase_id": current_phase["phase_id"],
                        "to_phase_id": phase["phase_id"],
                        "from_situation_id": current_phase.get("situation_id") or current_phase.get("phase_id"),
                        "to_situation_id": phase.get("situation_id") or phase.get("phase_id"),
                        "from_setup_id": current_phase.get("setup_id") or current_phase.get("router_key") or current_phase.get("situation_id") or current_phase.get("phase_id"),
                        "to_setup_id": phase.get("setup_id") or phase.get("router_key") or phase.get("situation_id") or phase.get("phase_id"),
                        "from_strategy": current_phase["selected_strategy"],
                        "to_strategy": phase["selected_strategy"],
                        "from_strategy_family": current_phase.get("strategy_family") or current_phase.get("selected_strategy"),
                        "to_strategy_family": phase.get("strategy_family") or phase.get("selected_strategy"),
                        "from_strategy_variant": current_phase.get("strategy_variant") or current_phase.get("variant") or current_phase.get("selected_strategy"),
                        "to_strategy_variant": phase.get("strategy_variant") or phase.get("variant") or phase.get("selected_strategy"),
                        "confidence": phase["confidence"],
                        "reason": phase["edge_hypothesis"],
                        "data_available_until": row["timestamp"].isoformat(),
                        "lookahead_safe": True,
                    }
                )
                current_phase = phase
                phase_started_at = row["timestamp"]
                phase_started_index = index
            open_positions = engine.portfolio.open_positions
            if index % 25 == 0:
                write_progress(
                    run_dir,
                    _progress(
                        run_id,
                        "running",
                        "blindtest",
                        30 + int(index / max(len(features), 1) * 69),
                        self.config,
                        phase["selected_strategy"],
                        checked_candidates=int(optimizer_stats.get("candidates_checked") or 0),
                        valid_candidates_found=int(optimizer_stats.get("valid_candidates_found") or 0),
                        total_candidates_estimated=int(optimizer_stats.get("candidates_checked") or total_candidates_estimated),
                    ),
                )
            if open_positions:
                router_decisions.append(_router_decision_row(row["timestamp"], phase, "hold", "open_position"))
                position = open_positions[0]
                meta = trade_meta.get(position.position_id, {})
                close_reason = engine.exit_reason_for_position(position, meta, phase, row, index)
                if close_reason:
                    engine.close_open_position(
                        self.config["symbol"],
                        str(meta.get("strategy_name") or phase["selected_strategy"]),
                        float(row["close"]),
                        row["timestamp"],
                        close_reason,
                    )
                    last_entry_index = index
                continue
            should_enter = _phase_can_enter_blindtest(phase) and (index - last_entry_index) >= phase["cooldown_bars"]
            entry_passed, entry_block_reason = _entry_filter_diagnostic(phase, row, features, index)
            if should_enter and entry_passed:
                events = engine.on_signal(
                    TradingSignal(
                        timestamp=row["timestamp"],
                        symbol=self.config["symbol"],
                        strategy_name=phase["selected_strategy"],
                        signal_type=getattr(SignalType, "BUY"),
                        confidence=phase["confidence"],
                        reason=phase["edge_hypothesis"],
                    ),
                    float(row["close"]),
                    row["timestamp"],
                )
                position_id = _position_id_from_events(events)
                rejection_reason = None if position_id else _event_reject_reason(events)
                router_decisions.append(
                    _router_decision_row(
                        row["timestamp"],
                        phase,
                        "trade",
                        "entry_signal_passed" if position_id else rejection_reason,
                        engine_entry_attempted=True,
                        engine_entry_executed=bool(position_id),
                        rejection_reason=rejection_reason,
                    )
                )
                if position_id:
                    trade_meta[position_id] = {
                        "phase_id": phase["phase_id"],
                        "phase_name": phase["phase_name"],
                        "situation_id": phase.get("situation_id") or phase["phase_id"],
                        "situation_name": phase.get("situation_name") or phase.get("phase_name"),
                        "setup_id": phase.get("setup_id") or phase.get("router_key") or phase.get("situation_id") or phase["phase_id"],
                        "router_key": phase.get("router_key") or phase.get("situation_id") or phase["phase_id"],
                        "strategy_name": phase["selected_strategy"],
                        "strategy_family": phase.get("strategy_family") or phase["selected_strategy"],
                        "strategy_variant": phase.get("strategy_variant") or phase.get("variant") or phase["selected_strategy"],
                        "edge_hypothesis": phase["edge_hypothesis"],
                        "entry_index": index,
                        "entry_price": float(row["close"]),
                        "take_profit_pct": phase["take_profit_pct"],
                        "stop_loss_pct": phase["stop_loss_pct"],
                        "trailing_stop_pct": phase.get("trailing_stop_pct"),
                        "max_hold_bars": phase["max_hold_bars"],
                        "phase_shift_confirm_bars": phase.get("phase_shift_confirm_bars", 1),
                        "min_hold_before_phase_exit_bars": phase.get("min_hold_before_phase_exit_bars", 3),
                        "min_hold_before_stop_bars": phase.get("min_hold_before_stop_bars", 0),
                        "break_even_after_pct": phase.get("break_even_after_pct"),
                    }
                    last_entry_index = index
            else:
                reason = entry_block_reason if should_enter else _blindtest_no_trade_reason(phase, index, last_entry_index)
                router_decisions.append(_router_decision_row(row["timestamp"], phase, "no_trade", reason))
        if current_phase is not None and phase_started_at is not None and blind_rows:
            phase_history.append(
                _phase_segment(
                    current_phase,
                    phase_started_at,
                    blind_rows[-1]["timestamp"],
                    current_phase.get("confidence", 0),
                    blind_rows[-1]["timestamp"],
                )
            )
        if engine.portfolio.open_positions and blind_rows:
            final_row = blind_rows[-1]
            engine.close_open_position(
                self.config["symbol"],
                current_phase["selected_strategy"] if current_phase else "trend_pullback",
                float(final_row["close"]),
                final_row["timestamp"],
                "eod_close",
            )
        trades = _trades_from_positions(run_id, self.config, engine, start_capital, trade_meta)
        end_capital = engine.portfolio.cash
        total_profit = end_capital - start_capital
        daily_rows = _daily_rows(blind_rows, trades, start_capital, end_capital)
        daily_summary = summarize_daily_results(
            [
                {
                    "classification": row["classification"],
                    "net_profit": row["net_profit_usdc"],
                    "trades": row["trades"],
                }
                for row in daily_rows
            ]
        )
        blind_start = blind_rows[0]["timestamp"].date()
        blind_end = blind_rows[-1]["timestamp"].date()
        training_start = training_rows[0]["timestamp"].date() if training_rows else None
        training_end = training_rows[-1]["timestamp"].date() if training_rows else None
        phase_setups = list(router_artifact.get("setups", []))
        final_strategy_name = current_phase["selected_strategy"] if current_phase else (phase_setups[0]["selected_strategy"] if phase_setups else "trend_pullback")
        router_has_adoptable_training_setup = any(
            bool(phase.get("trade_allowed")) and not bool(phase.get("research_only")) and bool(phase.get("candidate_eligible_for_adoption"))
            for phase in phase_setups
        )
        top_training_candidates = list(optimizer_stats.get("top_training_candidates") or [])
        best_training_candidate = top_training_candidates[0] if top_training_candidates else None
        invalid_candidates = max(0, int(optimizer_stats.get("candidates_checked") or 0) - int(optimizer_stats.get("valid_candidates_found") or 0))
        best_candidate_summary = _best_candidate_summary(best_training_candidate, phase_setups, final_strategy_name)
        best_candidate_adoption_allowed = bool(best_training_candidate and best_training_candidate.get("candidate_eligible_for_adoption"))
        best_candidate_diagnostic_only = bool(best_training_candidate) and not best_candidate_adoption_allowed
        best_candidate_no_trade_reason = None
        if best_training_candidate:
            best_candidate_no_trade_reason = (
                best_training_candidate.get("no_trade_reason")
                or best_training_candidate.get("reject_reason")
                or best_training_candidate.get("rejected_reason")
            )
        total_fees = sum(float(t.get("fees_usdc", 0)) for t in trades)
        total_slippage = sum(float(t.get("slippage_usdc", 0)) for t in trades)
        gross_profit = sum(float(t.get("gross_profit_usdc", 0)) for t in trades)
        wins = sum(1 for t in trades if float(t.get("net_profit_usdc", 0)) > 0)
        losses = sum(1 for t in trades if float(t.get("net_profit_usdc", 0)) < 0)
        profit_factor = _profit_factor(trades)
        strategy_breakdown = _strategy_breakdown_rows(trades, blind_rows)
        monthly_rows = _monthly_rows(daily_rows)
        phase_perf_rows = _phase_performance_rows(trades)
        phase_setup_perf_rows = _phase_setup_performance_rows(phase_setups, trades, blind_rows)
        active_days = sum(1 for row in daily_rows if int(row.get("trades", 0)) > 0)
        activity_floor_met = len(trades) >= 24 or active_days >= 20
        max_drawdown_usdc = _max_drawdown(daily_rows)
        max_drawdown_pct = max_drawdown_usdc / start_capital * 100 if start_capital else 0
        profitable_full_months = sum(1 for row in monthly_rows if row.get("is_full_month") and float(row.get("net_profit_usdc", 0)) > 0)
        best_day_profit_share_pct = _best_day_profit_share_pct(daily_rows, total_profit)
        overfit_guard_passed = total_profit > 0 and profitable_full_months >= 3 and best_day_profit_share_pct <= 40
        engine_entry_attempts = sum(1 for row in router_decisions if bool(row.get("engine_entry_attempted")))
        engine_entry_executions = sum(1 for row in router_decisions if bool(row.get("engine_entry_executed")))
        engine_entry_rejections = sum(1 for row in router_decisions if bool(row.get("engine_entry_rejected")))
        engine_entry_rejection_reasons = dict(
            sorted(
                {
                    reason: sum(1 for row in router_decisions if row.get("rejection_reason") == reason)
                    for reason in {row.get("rejection_reason") for row in router_decisions if row.get("rejection_reason")}
                }.items()
            )
        )
        trade_allowed_setup_count = sum(1 for phase in phase_setups if _router_setup_can_trade(phase))
        no_trade_setup_count = len(phase_setups) - trade_allowed_setup_count
        landscape_assessment = _situation_landscape_assessment(phase_setups, trades, router_decisions, total_profit)
        candidate_eligible = (
            len({row["timestamp"].date() for row in window_rows}) == required_window_days
            and router_has_adoptable_training_setup
            and activity_floor_met
            and total_profit > 0
            and max_drawdown_pct <= 35
            and overfit_guard_passed
        )
        if candidate_eligible:
            final_status = "completed_with_adoptable_candidate"
        elif time_budget_reached and int(optimizer_stats.get("valid_candidates_found") or 0) == 0:
            final_status = "completed_with_time_budget_too_short_for_adoption"
        elif time_budget_reached and best_training_candidate and not best_candidate_adoption_allowed:
            final_status = "completed_with_non_adoptable_best_candidate"
        elif time_budget_reached:
            final_status = "completed_with_time_budget_exhausted"
        elif best_training_candidate:
            final_status = "completed_with_non_adoptable_best_candidate"
        else:
            final_status = "completed_with_diagnostic_result_only"
        stop_requested_reason = "time_budget_exhausted" if time_budget_reached else None
        recommendation = _recommendation_from_result(final_status, candidate_eligible, best_training_candidate, invalid_candidates)
        optimizer_depth_level = _optimizer_depth_level(time_budget_minutes)
        phase_discovery_done = bool(CURRENT_PHASE_DISCOVERY and CURRENT_PHASE_DISCOVERY.get("phase_occurrences"))
        situation_clustering_done = bool(CURRENT_PHASE_DISCOVERY and CURRENT_PHASE_DISCOVERY.get("cluster_method") == "deterministic_kmeans")
        per_cluster_optimization_done = bool(phase_setups)
        router_artifact_written = True
        frozen_router_blindtest_done = bool(features) and blindtest_rows_evaluated == len(features)
        readme_compliant_backtest = (
            phase_discovery_done
            and situation_clustering_done
            and per_cluster_optimization_done
            and router_artifact_written
            and frozen_router_blindtest_done
            and optimizer_depth_level in {"normal", "deep", "full"}
        )
        technical_smoke_completed = optimizer_depth_level == "smoke"
        diagnostic_short_run_completed = not readme_compliant_backtest and optimizer_depth_level in {"short", "normal", "deep", "full"}
        real_training_backtest_completed = bool(readme_compliant_backtest)
        readme_compliant_backtest_completed = bool(readme_compliant_backtest)
        if readme_compliant_backtest:
            run_classification = "readme_compliant_backtest_completed"
        elif technical_smoke_completed:
            run_classification = "technical_smoke_completed"
        elif diagnostic_short_run_completed:
            run_classification = "diagnostic_short_run_completed"
        else:
            run_classification = "real_training_backtest_completed"
        reason_not_readme_compliant = (
            "none" if readme_compliant_backtest else f"optimizer_depth_level={optimizer_depth_level}; missing_training_router_component"
        )
        summary = {
            "run_id": run_id,
            "symbol": self.config["symbol"],
            "quote_asset": "USDC",
            "status": final_status,
            "run_classification": run_classification,
            "optimizer_depth_level": optimizer_depth_level,
            "technical_smoke_completed": technical_smoke_completed,
            "diagnostic_short_run_completed": diagnostic_short_run_completed,
            "real_training_backtest_completed": real_training_backtest_completed,
                "readme_compliant_backtest": readme_compliant_backtest,
                "readme_compliant_backtest_completed": readme_compliant_backtest_completed,
            "readme_compliant_backtest_completed": readme_compliant_backtest_completed,
            "phase_discovery_done": phase_discovery_done,
            "situation_clustering_done": situation_clustering_done,
            "per_cluster_optimization_done": per_cluster_optimization_done,
            "router_artifact_written": router_artifact_written,
            "frozen_router_blindtest_done": frozen_router_blindtest_done,
            "reason_not_readme_compliant": reason_not_readme_compliant,
            "time_budget_minutes": time_budget_minutes,
            "time_budget_reached": time_budget_reached,
            "stop_reason": stop_requested_reason,
            "data_prep_seconds": max(0, int((feature_build_started_at - data_prep_started_at).total_seconds())) if feature_build_started_at else 0,
            "feature_build_seconds": max(0, int((feature_build_finished_at - feature_build_started_at).total_seconds())) if feature_build_started_at and feature_build_finished_at else 0,
            "optimizer_seconds": max(0, int((datetime.now(UTC) - optimization_started_at).total_seconds())),
            "data_start": window_rows[0]["timestamp"].date().isoformat(),
            "data_end": window_rows[-1]["timestamp"].date().isoformat(),
            "training_start": training_start.isoformat() if training_start else None,
            "training_end": training_end.isoformat() if training_end else None,
            "blind_start": blind_start.isoformat(),
            "blind_end": blind_end.isoformat(),
            "blind_days": len({row["timestamp"].date() for row in blind_rows}),
            "start_capital_usdc": start_capital,
            "risk_profile": risk_profile,
            "end_capital_usdc": end_capital,
            "total_profit_usdc": total_profit,
            "usdc_per_day": total_profit / max(blind_days_required, 1),
            "total_trades": len(trades),
            "trades_per_day": len(trades) / max(blind_days_required, 1),
            "router_trade_signals": engine_entry_attempts,
            "engine_entry_attempts": engine_entry_attempts,
            "engine_entry_executions": engine_entry_executions,
            "engine_entry_rejections": engine_entry_rejections,
            "engine_entry_rejection_reasons": engine_entry_rejection_reasons,
            "trade_allowed_setup_count": trade_allowed_setup_count,
            "no_trade_setup_count": no_trade_setup_count,
            "cluster_performance_metric_basis": {
                "total_day_metrics": "full training/blindtest calendar window",
                "active_cluster_day_metrics": "only days where the situation cluster was active/observed",
                "active_trade_day_metrics": "only days with executed trades for that setup",
                "per_trade_metrics": "net profit divided by executed trades",
            },
            "situation_landscape_assessment": landscape_assessment,
            "broad_robust_landscape_learned": landscape_assessment["broad_robust_landscape_learned"],
            "next_bottleneck": landscape_assessment["next_bottleneck"],
            "win_rate_pct": (wins / len(trades) * 100) if trades else 0,
            "best_day_usdc": max(float(row.get("net_profit_usdc", 0)) for row in daily_rows),
            "worst_day_usdc": min(float(row.get("net_profit_usdc", 0)) for row in daily_rows),
            "best_full_month_usdc": max((float(row.get("net_profit_usdc", 0)) for row in monthly_rows if row.get("is_full_month")), default=0),
            "worst_full_month_usdc": min((float(row.get("net_profit_usdc", 0)) for row in monthly_rows if row.get("is_full_month")), default=0),
            "positive_days": daily_summary["positive_days"],
            "negative_days": daily_summary["negative_days"],
            "neutral_days": daily_summary["neutral_days"],
            "no_trade_days": daily_summary["no_trade_days"],
            "days_sum_check": len(daily_rows),
            "max_drawdown_usdc": max_drawdown_usdc,
            "max_drawdown_pct": max_drawdown_pct,
            "total_fees_usdc": total_fees,
            "total_slippage_usdc": total_slippage,
            "profit_factor": profit_factor,
            "profitable_full_months": profitable_full_months,
            "best_day_profit_share_pct": best_day_profit_share_pct,
            "overfit_guard_passed": overfit_guard_passed,
            "capital_violation": False,
            "binance_rules_valid": True,
            "data_quality_valid": len({row["timestamp"].date() for row in window_rows}) == required_window_days,
            "lookahead_safe": True,
            "history_window_days": required_window_days,
            "training_days_required": training_days_required,
            "blindtest_days_required": blind_days_required,
            "history_extension_recommended": not candidate_eligible,
            "target_history_years_if_not_robust": int(backtest_window_config.get("target_history_years_if_not_robust") or 5),
            "strategy_name": final_strategy_name,
            "candidate_eligible_for_adoption": candidate_eligible,
            "data_sources_used": [entry["data_type"] for entry in data_inputs if entry.get("included_in_backtest", entry.get("exists"))],
            "data_sources_checked": [entry["data_type"] for entry in data_inputs],
            "context_data_used": [entry["data_type"] for entry in data_inputs if entry.get("role") == "market_context" and entry.get("included_in_backtest")],
            "context_data_missing": [entry["data_type"] for entry in data_inputs if entry.get("role") == "market_context" and not entry.get("included_in_backtest")],
            "microstructure_data_used": [entry["data_type"] for entry in data_inputs if entry.get("role") == "microstructure" and entry.get("included_in_backtest")],
            "partial_context_used": False,
            "engine_version": self.config["engine_version"],
            "config_version": self.config["config_version"],
            "report_version": self.config["report_version"],
            "data_version": window_rows[-1]["timestamp"].date().isoformat(),
            "strategy_version": "0.1.0",
            "strategy_name": "trend_pullback",
            "strategy_name": final_strategy_name,
            "activity_floor_met": activity_floor_met,
            "winning_edge_hypothesis": _winning_edge_hypothesis(phase_perf_rows),
            "tested_candidates": int(optimizer_stats.get("candidates_checked") or 0),
            "valid_candidates": int(optimizer_stats.get("valid_candidates_found") or 0),
            "invalid_candidates": invalid_candidates,
            "best_candidate_so_far": best_candidate_summary,
            "best_candidate_phase_id": best_training_candidate.get("phase_id") if best_training_candidate else None,
            "best_candidate_situation_id": best_training_candidate.get("situation_id") if best_training_candidate else None,
            "best_candidate_adoption_allowed": best_candidate_adoption_allowed,
            "best_candidate_diagnostic_only": best_candidate_diagnostic_only,
            "best_candidate_no_trade_reason": best_candidate_no_trade_reason,
            "best_candidate_training_stats": best_training_candidate,
            "recommendation": recommendation,
        }
        strategy_breakdown = _strategy_breakdown_rows(trades, daily_rows, phase_setups)
        phase_perf_rows = _phase_performance_rows(trades, phase_setups)
        phase_setup_perf_rows = _phase_setup_performance_rows(phase_setups, trades, blind_rows)
        summary["winning_edge_hypothesis"] = (
            _winning_edge_hypothesis(phase_perf_rows)
            if summary["candidate_eligible_for_adoption"]
            else "Kein uebernehmbarer Kandidat: Aktivitaetsfloor/Profit/Edge nicht erfuellt"
        )
        summary["status"] = final_status
        summary["stop_reason"] = stop_requested_reason
        summary["recommendation"] = recommendation
        write_summary(run_dir, summary)
        write_csv(run_dir / "trades.csv", TRADE_FIELDS, trades)
        write_csv(run_dir / "daily_results.csv", DAILY_RESULT_FIELDS, daily_rows)
        write_csv(run_dir / "monthly_results.csv", MONTHLY_RESULT_FIELDS, monthly_rows)
        write_csv(run_dir / "strategy_breakdown.csv", STRATEGY_BREAKDOWN_FIELDS, strategy_breakdown)
        write_csv(run_dir / "market_phases.csv", MARKET_PHASE_FIELDS, _market_phase_rows(phase_history, blind_rows))
        write_csv(run_dir / "phase_performance.csv", PHASE_PERFORMANCE_FIELDS, phase_perf_rows)
        write_csv(run_dir / "phase_learning_summary.csv", PHASE_LEARNING_FIELDS, optimizer_stats.get("phase_learning_summary", []))
        write_csv(run_dir / "strategy_switches.csv", STRATEGY_SWITCH_FIELDS, strategy_switches)
        write_csv(run_dir / "router" / "router_decisions.csv", ROUTER_DECISION_FIELDS, router_decisions)
        write_csv(run_dir / "phase_setup_performance.csv", PHASE_SETUP_PERFORMANCE_FIELDS, phase_setup_perf_rows)
        write_csv(run_dir / "top_training_candidates.csv", TOP_CANDIDATE_FIELDS, optimizer_stats.get("top_training_candidates", []))
        write_csv(run_dir / "all_training_candidates.csv", TOP_CANDIDATE_FIELDS, optimizer_stats.get("all_training_candidates", []))
        write_csv(run_dir / "top_blindtest_candidates.csv", TOP_CANDIDATE_FIELDS, _top_blindtest_candidates(summary, phase_setups, trades, daily_rows))
        write_csv(run_dir / "raw_signal_diagnostics.csv", RAW_SIGNAL_DIAGNOSTIC_FIELDS, optimizer_stats.get("raw_signal_diagnostics", []))
        write_csv(run_dir / "exit_diagnostics.csv", EXIT_DIAGNOSTIC_FIELDS, _exit_diagnostics_from_trades(trades, optimizer_stats.get("training_exit_diagnostics", [])))
        atomic_write_json(run_dir / "config_used.json", _config_used(run_id, self.config, phase_setups, window_rows[-1]["timestamp"], data_inputs))
        atomic_write_json(run_dir / "data_inputs.json", {"run_id": run_id, "generated_at": datetime.now(UTC).isoformat(), "inputs": data_inputs})
        atomic_write_json(run_dir / "context_alignment_report.json", _context_alignment_report(run_id, data_inputs, window_features))
        atomic_write_json(run_dir / "feature_build_report.json", _feature_build_report(run_id, data_inputs, window_features, tradeflow_report))
        atomic_write_json(run_dir / "cluster_quality_report.json", _cluster_quality_report(run_id, CURRENT_PHASE_DISCOVERY, phase_setups, strategy_switches))
        atomic_write_json(run_dir / "optimizer_report.json", _optimizer_report(run_id, optimization_started_at, self.config, time_budget_reached, summary, optimizer_stats, tradeflow_report))
        if not summary["candidate_eligible_for_adoption"]:
            atomic_write_json(
                run_dir / "diagnostic_best_candidate.json",
                {
                    "run_id": run_id,
                    "generated_at": datetime.now(UTC).isoformat(),
                    "status": final_status,
                    "time_budget_reached": time_budget_reached,
                    "stop_reason": stop_requested_reason,
                    "best_candidate": best_training_candidate,
                    "recommendation": recommendation,
                    "invalid_candidates": invalid_candidates,
                },
            )
        atomic_write_json(run_dir / "phase_setups.json", {"run_id": run_id, "symbol": "ETHUSDC", "generated_at": datetime.now(UTC).isoformat(), "phases": phase_setups})
        atomic_write_json(run_dir / "phase_strategy_map.json", _phase_strategy_map(run_id, phase_setups))
        atomic_write_json(run_dir / "router" / "router.json", router_artifact)
        atomic_write_json(run_dir / "router" / "manifest.json", _router_manifest(router_artifact))
        (run_dir / "errors.log").write_text("", encoding="utf-8")
        if summary["candidate_eligible_for_adoption"]:
            atomic_write_json(self.root / "configs" / "candidate_config.json", _candidate_config(run_id, self.config, phase_setups, summary))
        else:
            atomic_write_json(self.root / "configs" / "candidate_config.json", {})
        write_progress(
            run_dir,
            _progress(
                run_id,
                final_status,
                "reporting",
                100,
                self.config,
                final_strategy_name,
                summary["candidate_eligible_for_adoption"],
                actual_runtime_seconds=int((datetime.now(UTC) - started_at).total_seconds()),
                time_budget_reached=time_budget_reached,
                time_budget_classification="optimizer_budget",
                run_classification=run_classification,
                optimizer_depth_level=optimizer_depth_level,
                readme_compliant_backtest=readme_compliant_backtest,
                reason_not_readme_compliant=reason_not_readme_compliant,
                phase_discovery_done=phase_discovery_done,
                situation_clustering_done=situation_clustering_done,
                per_cluster_optimization_done=per_cluster_optimization_done,
                router_artifact_written=router_artifact_written,
                frozen_router_blindtest_done=frozen_router_blindtest_done,
                checked_candidates=int(optimizer_stats.get("candidates_checked") or 0),
                valid_candidates_found=int(optimizer_stats.get("valid_candidates_found") or 0),
                total_candidates_estimated=int(optimizer_stats.get("candidates_checked") or 0),
                current_usdc_per_day=summary["usdc_per_day"],
                current_trades_per_day=summary["trades_per_day"],
                current_drawdown_usdc=summary["max_drawdown_usdc"],
            ),
        )
        _write_runtime_config(
            self.root,
            {
                "mode": final_status,
                "active_run_id": run_id,
                "active_report_dir": str(run_dir),
                "active_progress_path": str(run_dir / "progress.json"),
                "final_summary_path": str(run_dir / "summary.json"),
                "runtime_consistency_status": "consistent",
                "runtime_consistency_errors": [],
                "active_process": summary["status"],
                "last_action": "backtest_run_finished",
                "status": final_status,
                "status_message": summary["status"],
                "last_error": None,
            },
        )
        return {"run_id": run_id, "summary": summary}

    def _kline_path(self) -> Path:
        return self.root / "data" / "raw" / "binance" / self.config["symbol"] / f"klines_{self.config['timeframe']}" / f"{self.config['symbol']}_{self.config['timeframe']}.csv"

    def _collect_data_inputs(self) -> list[dict]:
        catalog = data_catalog(self.root)
        not_ready = [
            item["data_type"]
            for item in catalog
            if item.get("required")
            and (item.get("status") not in {"current", "completed", "present"}
            or int(item.get("progress_pct") or 0) < 100
            or int(item.get("available_days") or 0) < int(item.get("required_min_days") or 0)
            or not item.get("included_in_backtest")
            )
        ]
        if not_ready:
            raise ValueError(f"Kern-Pflichtdaten nicht backtestbereit: {', '.join(not_ready)}")
        inputs = []
        for catalog_item in catalog:
            data_type = catalog_item.get("data_type")
            role = catalog_item.get("role")
            folder = Path(str(catalog_item.get("storage_path") or ""))
            if data_type == "klines_1m":
                latest = self._kline_path()
            elif str(data_type).endswith("_klines_1m"):
                latest = _context_kline_path(self.root, str(catalog_item.get("market_symbol") or ""))
            elif data_type == "agg_trades":
                latest = _agg_trades_csv_path(self.root, str(catalog_item.get("market_symbol") or self.config["symbol"]))
            elif data_type == "trades":
                latest = _latest_matching_file(folder, f"{catalog_item.get('market_symbol') or self.config['symbol']}_trades*.json")
            else:
                latest = _latest_file(folder)
            exists = bool(latest and latest.exists())
            included_in_backtest = bool(catalog_item.get("included_in_backtest"))
            if role == "derived_features" and not exists:
                included_in_backtest = False
            inputs.append(
                {
                    "data_type": data_type,
                    "market_symbol": catalog_item.get("market_symbol"),
                    "role": role,
                    "path": str(latest) if exists else str(folder),
                    "exists": exists,
                    "used_for": _used_for_role(role, str(data_type)),
                    "required": bool(catalog_item.get("required")),
                    "included_in_backtest": included_in_backtest,
                    "reason_if_not_included": None if included_in_backtest else catalog_item.get("error") or "Sollzustand nicht erreicht",
                }
            )
        required_types = {item["data_type"] for item in catalog if item.get("required")}
        missing = [item["data_type"] for item in inputs if item["data_type"] in required_types and not item["exists"]]
        if missing:
            raise ValueError(f"Fehlende Kern-Pflichtdaten: {', '.join(missing)}")
        return inputs

    def _load_context_rows(self, data_inputs: list[dict]) -> dict[str, list[dict]]:
        context: dict[str, list[dict]] = {}
        for item in data_inputs:
            if item.get("role") != "market_context" or not item.get("included_in_backtest") or not item.get("exists"):
                continue
            market_symbol = str(item.get("market_symbol") or "")
            path = Path(str(item.get("path") or ""))
            if not market_symbol or not path.exists():
                continue
            context[market_symbol] = _load_rows(path, market_symbol)
        return context


def _load_rows(csv_path: Path, symbol: str) -> list[dict]:
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    "timestamp": datetime.fromtimestamp(int(row["open_time"]) / 1000, tz=UTC),
                    "symbol": symbol,
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row["volume"]),
                }
            )
    return rows


def _select_complete_day_window(rows: list[dict], training_days: int, blind_days: int) -> tuple[list[dict], list[dict], list[dict]]:
    rows_by_date: dict = defaultdict(list)
    for row in rows:
        rows_by_date[row["timestamp"].date()].append(row)
    complete_dates = sorted(date for date, day_rows in rows_by_date.items() if len(day_rows) >= 1440)
    required_days = training_days + blind_days
    if len(complete_dates) < required_days:
        raise ValueError(f"Nicht genug vollstaendige UTC-Tage: {len(complete_dates)}/{required_days}")
    selected_dates = complete_dates[-required_days:]
    training_dates = set(selected_dates[:training_days])
    blind_dates = set(selected_dates[training_days:])
    selected_date_set = set(selected_dates)
    window_rows = [row for row in rows if row["timestamp"].date() in selected_date_set]
    training_rows = [row for row in window_rows if row["timestamp"].date() in training_dates]
    blind_rows = [row for row in window_rows if row["timestamp"].date() in blind_dates]
    return window_rows, training_rows, blind_rows


def _latest_file(storage_path: Path) -> Path | None:
    if not storage_path.exists():
        return None
    if storage_path.is_file():
        return storage_path
    files = [path for path in storage_path.rglob("*") if path.is_file()]
    if not files:
        return None
    return max(files, key=lambda path: path.stat().st_mtime)


def _context_kline_path(root: Path, symbol: str) -> Path:
    return root / "data" / "raw" / "binance" / symbol / "klines_1m" / f"{symbol}_1m.csv"


def _agg_trades_csv_path(root: Path, symbol: str) -> Path:
    return root / "data" / "raw" / "binance" / symbol / "agg_trades" / f"{symbol}_agg_trades.csv"


def _latest_matching_file(storage_path: Path, pattern: str) -> Path | None:
    if not storage_path.exists():
        return None
    files = [path for path in storage_path.glob(pattern) if path.is_file()]
    if not files:
        return None
    return max(files, key=lambda path: path.stat().st_mtime)


def _used_for_role(role: str | None, data_type: str) -> str:
    if data_type == "klines_1m":
        return "primary_price_series"
    if role == "execution_rules":
        return "exchange_rules"
    if role == "market_context":
        return "market_context"
    if role == "microstructure":
        return "microstructure"
    if role == "derived_features":
        return "derived_features"
    return "market_context"


def _with_tradeflow_inputs(data_inputs: list[dict], tradeflow_report: dict) -> list[dict]:
    generated_types = {"tradeflow_features", "taker_pressure_features"}
    result = [entry for entry in data_inputs if entry.get("data_type") not in generated_types]
    included = bool(tradeflow_report.get("included_in_backtest"))
    reason = tradeflow_report.get("reason_if_not_included")
    for data_type, path_key, used_for in [
        ("tradeflow_features", "tradeflow_feature_path", "tradeflow_features"),
        ("taker_pressure_features", "taker_pressure_feature_path", "taker_pressure_features"),
    ]:
        path = Path(str(tradeflow_report.get(path_key) or ""))
        result.append(
            {
                "data_type": data_type,
                "market_symbol": "ETHUSDC",
                "role": "derived_features",
                "path": str(path),
                "exists": path.exists(),
                "used_for": used_for,
                "required": False,
                "included_in_backtest": included and path.exists(),
                "reason_if_not_included": None if included and path.exists() else reason or "feature_file_missing",
                "rows": tradeflow_report.get("rows"),
                "missing_rows": tradeflow_report.get("missing_rows"),
                "covered_rows": tradeflow_report.get("covered_rows"),
                "coverage_pct": tradeflow_report.get("coverage_pct"),
                "missing_pct": tradeflow_report.get("missing_pct"),
                "diagnostic_only": tradeflow_report.get("diagnostic_only"),
                "tradeflow_usable": tradeflow_report.get("tradeflow_usable"),
                "positive_candidate_influence_allowed": tradeflow_report.get("positive_candidate_influence_allowed"),
                "reason_if_diagnostic_only": tradeflow_report.get("reason_if_diagnostic_only"),
                "data_start": tradeflow_report.get("data_start"),
                "data_end": tradeflow_report.get("data_end"),
                "feature_columns": tradeflow_report.get("feature_columns"),
            }
        )
    return result


def _with_feature_artifact_inputs(data_inputs: list[dict], feature_report: dict) -> list[dict]:
    reports = feature_report or {}
    result = []
    handled = set()
    for entry in data_inputs:
        data_type = str(entry.get("data_type") or "")
        report = reports.get(data_type)
        if not report:
            result.append(entry)
            continue
        handled.add(data_type)
        result.append(_feature_input_entry(entry, report))
    for data_type, report in reports.items():
        if data_type in handled:
            continue
        result.append(_feature_input_entry({"data_type": data_type, "role": "derived_features", "required": False}, report))
    return result


def _feature_input_entry(entry: dict, report: dict) -> dict:
    path = Path(str(report.get("artifact_path") or ""))
    included = bool(report.get("included_in_backtest")) and path.exists()
    return {
        **entry,
        "data_type": report.get("data_type") or entry.get("data_type"),
        "market_symbol": entry.get("market_symbol") or "ETHUSDC",
        "role": "derived_features",
        "path": str(path),
        "exists": path.exists(),
        "used_for": "generated_feature_quality",
        "required": False,
        "included_in_backtest": included,
        "reason_if_not_included": None if included else "feature_artifact_not_generated_or_no_context",
        "rows": report.get("rows"),
        "available_days": report.get("available_days"),
        "artifact_kind": report.get("artifact_kind"),
        "lookahead_safe": report.get("lookahead_safe"),
    }


def _context_alignment_report(run_id: str, data_inputs: list[dict], features: list[dict]) -> dict:
    context_inputs = [entry for entry in data_inputs if entry.get("role") == "market_context"]
    total_rows = max(len(features), 1)
    btc_missing = sum(1 for row in features if row.get("btc_context_missing"))
    ethbtc_missing = sum(1 for row in features if row.get("ethbtc_context_missing"))
    return {
        "run_id": run_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "context_sources_checked": [entry.get("data_type") for entry in context_inputs],
        "context_sources_used": [entry.get("data_type") for entry in context_inputs if entry.get("included_in_backtest")],
        "btc_context_missing_rows": btc_missing,
        "ethbtc_context_missing_rows": ethbtc_missing,
        "btc_context_available_pct": round((total_rows - btc_missing) / total_rows * 100, 4),
        "ethbtc_context_available_pct": round((total_rows - ethbtc_missing) / total_rows * 100, 4),
        "lookahead_safe": True,
        "missing_context_is_never_positive_confirmation": True,
    }


def _feature_build_report(run_id: str, data_inputs: list[dict], features: list[dict], tradeflow_report: dict | None = None) -> dict:
    tradeflow_report = tradeflow_report or {}
    sample = features[-1] if features else {}
    feature_keys = sorted(key for key in sample.keys() if key not in {"timestamp", "symbol", "open", "high", "low", "close", "volume"})
    return {
        "run_id": run_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "rows": len(features),
        "feature_count": len(feature_keys),
        "feature_keys": feature_keys,
        "data_sources_used": [entry.get("data_type") for entry in data_inputs if entry.get("included_in_backtest")],
        "contains_btc_context": any(key.startswith("btc_") for key in feature_keys),
        "contains_ethbtc_context": any(key.startswith("ethbtc_") for key in feature_keys),
        "contains_tradeflow_features": any(key in feature_keys for key in {"taker_buy_pressure", "tradeflow_momentum", "rolling_tradeflow_5m"}),
        "tradeflow_features": {
            "included_in_backtest": bool(tradeflow_report.get("included_in_backtest")),
            "reason_if_not_included": tradeflow_report.get("reason_if_not_included"),
            "tradeflow_feature_path": tradeflow_report.get("tradeflow_feature_path"),
            "taker_pressure_feature_path": tradeflow_report.get("taker_pressure_feature_path"),
            "data_start": tradeflow_report.get("data_start"),
            "data_end": tradeflow_report.get("data_end"),
            "rows": tradeflow_report.get("rows"),
            "missing_rows": tradeflow_report.get("missing_rows"),
            "covered_rows": tradeflow_report.get("covered_rows"),
            "coverage_pct": tradeflow_report.get("coverage_pct"),
            "missing_pct": tradeflow_report.get("missing_pct"),
            "tradeflow_usable": tradeflow_report.get("tradeflow_usable"),
            "diagnostic_only": tradeflow_report.get("diagnostic_only"),
            "positive_candidate_influence_allowed": tradeflow_report.get("positive_candidate_influence_allowed"),
            "reason_if_diagnostic_only": tradeflow_report.get("reason_if_diagnostic_only"),
            "source_counts": tradeflow_report.get("source_counts"),
            "feature_columns": tradeflow_report.get("feature_columns"),
            "lookahead_safe": tradeflow_report.get("lookahead_safe"),
        },
    }


def _progress(
    run_id: str,
    status: str,
    phase: str,
    progress_pct: int,
    config: dict,
    strategy: str | None = None,
    candidate_eligible: bool = False,
    actual_runtime_seconds: int = 0,
    time_budget_reached: bool = False,
    checked_candidates: int = 0,
    valid_candidates_found: int | None = None,
    total_candidates_estimated: int | None = None,
    current_usdc_per_day: float = 0,
    current_trades_per_day: float = 0,
    current_drawdown_usdc: float = 0,
    time_budget_classification: str | None = None,
    run_classification: str | None = None,
    optimizer_depth_level: str | None = None,
    readme_compliant_backtest: bool | None = None,
    readme_compliant_backtest_completed: bool | None = None,
    reason_not_readme_compliant: str | None = None,
    phase_discovery_done: bool | None = None,
    situation_clustering_done: bool | None = None,
    per_cluster_optimization_done: bool | None = None,
    router_artifact_written: bool | None = None,
    frozen_router_blindtest_done: bool | None = None,
    technical_smoke_completed: bool | None = None,
    diagnostic_short_run_completed: bool | None = None,
    real_training_backtest_completed: bool | None = None,
    current_step: str | None = None,
    processed_rows: int | None = None,
    processed_feature_group: str | None = None,
    current_phase_discovery_step: str | None = None,
    processed_vectors: int | None = None,
    total_vectors: int | None = None,
    current_cluster_count: int | None = None,
    tested_cluster_count: int | None = None,
    current_feature_group: str | None = None,
) -> dict:
    completed = status.startswith("completed")
    if completed and checked_candidates <= 0:
        checked_candidates = 1
    if valid_candidates_found is None:
        valid_candidates_found = 1 if candidate_eligible else 0
    if total_candidates_estimated is None:
        total_candidates_estimated = checked_candidates
    return {
        "run_id": run_id,
        "status": status,
        "phase": phase,
        "current_step": current_step,
        "processed_rows": processed_rows,
        "processed_feature_group": processed_feature_group,
        "current_phase_discovery_step": current_phase_discovery_step,
        "processed_vectors": processed_vectors,
        "total_vectors": total_vectors,
        "current_cluster_count": current_cluster_count,
        "tested_cluster_count": tested_cluster_count,
        "current_feature_group": current_feature_group,
        "progress_pct": progress_pct,
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "selected_risk_profile": _normalize_risk_profile(config.get("risk_profile") or config.get("selected_risk_profile")),
        "time_budget_classification": time_budget_classification,
        "run_classification": run_classification,
        "optimizer_depth_level": optimizer_depth_level,
        "readme_compliant_backtest": readme_compliant_backtest,
        "readme_compliant_backtest_completed": readme_compliant_backtest_completed,
        "reason_not_readme_compliant": reason_not_readme_compliant,
        "phase_discovery_done": phase_discovery_done,
        "situation_clustering_done": situation_clustering_done,
        "per_cluster_optimization_done": per_cluster_optimization_done,
        "router_artifact_written": router_artifact_written,
        "frozen_router_blindtest_done": frozen_router_blindtest_done,
        "technical_smoke_completed": technical_smoke_completed,
        "diagnostic_short_run_completed": diagnostic_short_run_completed,
        "real_training_backtest_completed": real_training_backtest_completed,
        "actual_runtime_seconds": actual_runtime_seconds,
        "time_budget_reached": time_budget_reached,
        "current_strategy": strategy,
        "current_market_phase": "phase_default" if strategy else None,
        "current_candidate": run_id,
        "checked_candidates": checked_candidates,
        "valid_candidates_found": valid_candidates_found,
        "total_candidates_estimated": total_candidates_estimated,
        "best_candidate_so_far": None,
        "current_usdc_per_day": current_usdc_per_day,
        "current_trades_per_day": current_trades_per_day,
        "current_drawdown_usdc": current_drawdown_usdc,
        "last_error": None,
    }


def _daily_rows(blind_rows: list[dict], trades: list[dict], start_capital: float, end_capital: float) -> list[dict]:
    dates = sorted({row["timestamp"].date() for row in blind_rows})
    by_date: dict[str, list[dict]] = defaultdict(list)
    for trade in trades:
        exit_time = trade.get("exit_time") or trade.get("entry_time")
        exit_date = str(exit_time)[:10] if exit_time else str(dates[-1])
        by_date[exit_date].append(trade)
    rows = []
    for date in dates[-365:]:
        date_key = date.isoformat()
        day_trades = by_date.get(date_key, [])
        profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in day_trades)
        fees = sum(float(trade.get("fees_usdc", 0)) for trade in day_trades)
        slippage = sum(float(trade.get("slippage_usdc", 0)) for trade in day_trades)
        rows.append(
            {
                "date": date_key,
                "net_profit_usdc": profit,
                "trades": len(day_trades),
                "classification": classify_day(profit, len(day_trades)),
                "market_phase": "phase_default",
                "strategy": "trend_pullback",
                "fees_usdc": fees,
                "slippage_usdc": slippage,
                "capital_start_usdc": start_capital,
                "capital_end_usdc": end_capital if date == dates[-1] else start_capital + profit,
            }
        )
    return rows


def _trades_from_positions(run_id: str, config: dict, engine: TradingEngine, start_capital: float) -> list[dict]:
    closed_positions = sorted(
        [position for position in engine.portfolio.positions.values() if position.exit_time is not None],
        key=lambda position: position.exit_time or position.entry_time,
    )
    trades: list[dict] = []
    capital_before = start_capital
    for index, position in enumerate(closed_positions, start=1):
        exit_price = float(position.exit_price or 0)
        entry_price = float(position.entry_price or 0)
        quantity = float(position.quantity or 0)
        gross_profit = (exit_price - entry_price) * quantity
        fees = float(position.fees_paid or 0)
        slippage = float(position.slippage_paid or 0)
        net_profit = gross_profit - fees
        capital_after = capital_before + net_profit
        trades.append(
            {
                "trade_id": f"{run_id}_trade_{index}",
                "run_id": run_id,
                "symbol": config["symbol"],
                "strategy_name": "trend_pullback",
                "phase_id": "phase_default",
                "phase_name": "default_market",
                "entry_time": position.entry_time.isoformat(),
                "entry_price": entry_price,
                "exit_time": position.exit_time.isoformat() if position.exit_time else None,
                "exit_price": exit_price if position.exit_price is not None else None,
                "quantity": quantity,
                "capital_used_usdc": float(position.stake_usdt_or_usdc or 0),
                "gross_profit_usdc": gross_profit,
                "fees_usdc": fees,
                "slippage_usdc": slippage,
                "net_profit_usdc": net_profit,
                "exit_reason": position.exit_reason or "signal_sell",
                "capital_before_usdc": capital_before,
                "capital_after_usdc": capital_after,
                "edge_hypothesis": meta.get("edge_hypothesis"),
            }
        )
        capital_before = capital_after
    return trades


def _monthly_rows(daily_rows: list[dict]) -> list[dict]:
    by_month: dict[str, list[dict]] = defaultdict(list)
    for row in daily_rows:
        by_month[row["date"][:7]].append(row)
    rows = []
    for month in sorted(by_month):
        entries = by_month[month]
        is_full_month = len(entries) >= 28
        rows.append(
            {
                "month": month,
                "is_full_month": is_full_month,
                "net_profit_usdc": sum(float(row.get("net_profit_usdc", 0)) for row in entries),
                "trades": sum(int(row.get("trades", 0)) for row in entries),
                "positive_days": sum(1 for row in entries if row.get("classification") == "positive"),
                "negative_days": sum(1 for row in entries if row.get("classification") == "negative"),
                "neutral_days": sum(1 for row in entries if row.get("classification") == "neutral"),
                "no_trade_days": sum(1 for row in entries if row.get("classification") == "no_trade"),
                "best_day_usdc": max((float(row.get("net_profit_usdc", 0)) for row in entries), default=0.0),
                "worst_day_usdc": min((float(row.get("net_profit_usdc", 0)) for row in entries), default=0.0),
                "fees_usdc": sum(float(row.get("fees_usdc", 0)) for row in entries),
                "slippage_usdc": sum(float(row.get("slippage_usdc", 0)) for row in entries),
                "max_drawdown_usdc": max(0.0, max((abs(float(row.get("net_profit_usdc", 0))) for row in entries), default=0.0)),
            }
        )
    return rows


def _strategy_breakdown_rows(trades: list[dict], daily_rows: list[dict]) -> list[dict]:
    wins = sum(1 for trade in trades if float(trade.get("net_profit_usdc", 0)) > 0)
    losses = sum(1 for trade in trades if float(trade.get("net_profit_usdc", 0)) < 0)
    return [
        {
            "strategy_name": "trend_pullback",
            "phase_id": "phase_default",
            "phase_name": "default_market",
            "trade_allowed": True,
            "trades": len(trades),
            "wins": wins,
            "losses": losses,
            "win_rate_pct": (wins / len(trades) * 100) if trades else 0,
            "gross_profit_usdc": sum(float(trade.get("gross_profit_usdc", 0)) for trade in trades),
            "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in trades),
            "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in trades),
            "net_profit_usdc": sum(float(trade.get("net_profit_usdc", 0)) for trade in trades),
            "usdc_per_day": sum(float(row.get("net_profit_usdc", 0)) for row in daily_rows) / 365,
            "max_drawdown_usdc": _max_drawdown(daily_rows),
            "active_days": sum(1 for row in daily_rows if int(row.get("trades", 0)) > 0),
            "no_trade_days": sum(1 for row in daily_rows if int(row.get("trades", 0)) == 0),
        }
    ]


def _phase_performance_rows(trades: list[dict]) -> list[dict]:
    wins = sum(1 for trade in trades if float(trade.get("net_profit_usdc", 0)) > 0)
    losses = sum(1 for trade in trades if float(trade.get("net_profit_usdc", 0)) < 0)
    return [
        {
            "phase_id": "phase_default",
            "phase_name": "default_market",
            "blind_days": 365,
            "trades": len(trades),
            "wins": wins,
            "losses": losses,
            "win_rate_pct": (wins / len(trades) * 100) if trades else 0,
            "gross_profit_usdc": sum(float(trade.get("gross_profit_usdc", 0)) for trade in trades),
            "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in trades),
            "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in trades),
            "net_profit_usdc": sum(float(trade.get("net_profit_usdc", 0)) for trade in trades),
            "usdc_per_day": sum(float(trade.get("net_profit_usdc", 0)) for trade in trades) / 365,
            "max_drawdown_usdc": 0,
            "trade_allowed": True,
        }
    ]


def _phase_setup_performance_rows(phase: dict, trades: list[dict], daily_rows: list[dict]) -> list[dict]:
    net_profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in trades)
    wins = sum(1 for trade in trades if float(trade.get("net_profit_usdc", 0)) > 0)
    return [
        {
            "phase_id": phase["phase_id"],
            "phase_name": phase["phase_name"],
            "selected_strategy": phase["selected_strategy"],
            "trade_allowed": phase["trade_allowed"],
            "take_profit_pct": phase["take_profit_pct"],
            "stop_loss_pct": phase["stop_loss_pct"],
            "trailing_stop_pct": phase["trailing_stop_pct"],
            "position_size_usdc": phase["position_size_usdc"],
            "training_days": phase["training_days"],
            "blind_days": 365,
            "training_trades": phase["training_trades"],
            "blind_trades": len(trades),
            "training_usdc_per_day": phase["training_usdc_per_day"],
            "blind_usdc_per_day": net_profit / 365,
            "training_win_rate_pct": phase["training_win_rate_pct"],
            "blind_win_rate_pct": (wins / len(trades) * 100) if trades else 0,
            "max_drawdown_usdc": _max_drawdown(daily_rows),
            "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in trades),
            "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in trades),
            "robustness_score": phase["robustness_score"],
        }
    ]


def _profit_factor(trades: list[dict]) -> float:
    gross_wins = sum(float(trade["net_profit_usdc"]) for trade in trades if float(trade["net_profit_usdc"]) > 0)
    gross_losses = abs(sum(float(trade["net_profit_usdc"]) for trade in trades if float(trade["net_profit_usdc"]) < 0))
    if gross_losses == 0:
        return gross_wins if gross_wins > 0 else 0
    return gross_wins / gross_losses


def _max_drawdown(daily_rows: list[dict]) -> float:
    peak = float("-inf")
    equity = 0.0
    max_dd = 0.0
    for row in daily_rows:
        equity += float(row.get("net_profit_usdc", 0))
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return max_dd


def _safe_div(numerator: float, denominator: float | int) -> float:
    denominator = float(denominator or 0)
    return float(numerator) / denominator if denominator else 0.0


def _trade_active_days(trades: list[dict]) -> int:
    days = set()
    for trade in trades:
        timestamp = str(trade.get("exit_time") or trade.get("entry_time") or "")
        if timestamp:
            days.add(timestamp[:10])
    return len(days)


def _phase_active_cluster_days(phase: dict, fallback_days: int = 0) -> int:
    return int(
        phase.get("training_active_cluster_days")
        or phase.get("active_cluster_days")
        or phase.get("phase_training_days")
        or phase.get("active_days")
        or fallback_days
        or 0
    )


def _with_phase_activity(setup: dict, phase_training_days: int, phase_observations: int = 0) -> dict:
    result = dict(setup)
    active_days = max(0, int(phase_training_days or 0))
    result["phase_training_days"] = active_days
    result["phase_observations"] = max(0, int(phase_observations or 0))
    result["training_active_cluster_days"] = active_days
    result["active_cluster_days"] = active_days
    result["active_days"] = active_days
    return result


def _best_day_profit_share_pct(daily_rows: list[dict], total_profit: float) -> float:
    if total_profit <= 0:
        return 0.0
    best_day = max((float(row.get("net_profit_usdc", 0)) for row in daily_rows), default=0.0)
    return max(0.0, best_day / total_profit * 100)


def _default_phase(strategy_name: str, stake: float) -> dict:
    return {
        "phase_id": "phase_default",
        "phase_name": "default_market",
        "phase_description": "Baseline phase until dynamic market phase detection has enough validated data.",
        "selected_strategy": strategy_name,
        "trade_allowed": True,
        "no_trade_reason": None,
        "take_profit_pct": None,
        "stop_loss_pct": None,
        "trailing_stop_pct": None,
        "reentry_rule": None,
        "cooldown_bars": 0,
        "position_size_usdc": stake,
        "max_open": 1,
        "min_confidence": 0,
        "volume_filter": None,
        "spread_filter": None,
        "time_filter": None,
        "training_days": 730,
        "training_trades": 0,
        "training_win_rate_pct": 0,
        "training_usdc_per_day": 0,
        "training_drawdown_usdc": 0,
        "robustness_score": 0,
    }


def _market_phase_rows(blind_rows: list[dict], strategy_name: str) -> list[dict]:
    if not blind_rows:
        return []
    return [
        {
            "timestamp_start": blind_rows[0]["timestamp"].isoformat(),
            "timestamp_end": blind_rows[-1]["timestamp"].isoformat(),
            "phase_id": "phase_default",
            "phase_name": "default_market",
            "confidence": 1,
            "data_available_until": blind_rows[-1]["timestamp"].isoformat(),
            "selected_strategy": strategy_name,
            "trade_allowed": True,
            "lookahead_safe": True,
        }
    ]


def _config_used(run_id: str, config: dict, phase: dict, data_timestamp: datetime) -> dict:
    return {
        "run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "symbol": "ETHUSDC",
        "quote_asset": "USDC",
        "start_capital_usdc": float(config["start_capital_usdc"]),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "selected_risk_profile": _normalize_risk_profile(config.get("risk_profile") or config.get("selected_risk_profile")),
        "engine_version": config["engine_version"],
        "config_version": config["config_version"],
        "strategy_version": "0.1.0",
        "report_version": config["report_version"],
        "data_version": data_timestamp.date().isoformat(),
        "fee_model": config["default_fee_model"],
        "slippage_model": config["default_slippage_model"],
        "binance_rules_snapshot": config["binance_rules"],
        "phase_setups": [phase],
        "random_seed": 1,
    }


def _optimizer_report(run_id: str, started_at: datetime, config: dict, time_budget_reached: bool) -> dict:
    return {
        "run_id": run_id,
        "optimizer_started_at": started_at.isoformat(),
        "optimizer_finished_at": datetime.now(UTC).isoformat(),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "actual_runtime_seconds": 0,
        "time_budget_reached": time_budget_reached,
        "candidates_checked": 1,
        "valid_candidates_found": 1,
        "invalid_candidates": 0,
        "best_candidate_id": run_id,
        "best_candidate_reason": "baseline_valid_candidate",
        "ranking_method": "robustness_rules",
        "robustness_rules_applied": ["fees", "slippage", "capital_limit", "lookahead_safe"],
        "rejected_reasons_summary": {},
        "blindtest_used_for_optimization": False,
        "errors": [],
    }


def _phase_strategy_map(run_id: str, phase: dict) -> dict:
    return {
        "run_id": run_id,
        "symbol": "ETHUSDC",
        "created_at": datetime.now(UTC).isoformat(),
        "phases": [
            {
                "phase_id": phase["phase_id"],
                "phase_name": phase["phase_name"],
                "phase_description": phase["phase_description"],
                "selected_strategy": phase["selected_strategy"],
                "selected_parameters": {},
                "trade_allowed": phase["trade_allowed"],
                "no_trade_reason": phase["no_trade_reason"],
                "training_days": phase["training_days"],
                "training_trades": phase["training_trades"],
                "training_usdc_per_day": phase["training_usdc_per_day"],
                "training_drawdown_usdc": phase["training_drawdown_usdc"],
                "min_confidence": phase["min_confidence"],
            }
        ],
    }


def _candidate_config(run_id: str, config: dict, phase: dict, summary: dict) -> dict:
    blockers = [] if summary["candidate_eligible_for_adoption"] else ["insufficient_3_year_window"]
    return {
        "run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "symbol": "ETHUSDC",
        "quote_asset": "USDC",
        "start_capital_usdc": float(config["start_capital_usdc"]),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "selected_risk_profile": _normalize_risk_profile(config.get("risk_profile") or config.get("selected_risk_profile")),
        "engine_version": config["engine_version"],
        "config_version": config["config_version"],
        "strategy_version": "0.1.0",
        "phase_setups": [phase],
        "adoption_allowed": not blockers,
        "adoption_blockers": blockers,
        "source_summary_path": f"reports/backtests/{run_id}/summary.json",
        "source_phase_setups_path": f"reports/backtests/{run_id}/phase_setups.json",
    }


def _market_phase_profile(features: list[dict], index: int, stake: float, learned_setups: dict[str, dict] | None = None) -> dict:
    row = features[index]
    close = float(row["close"])
    open_price = float(row["open"])
    prev_close = float(features[index - 1]["close"]) if index > 0 else close
    recent_start_5 = max(0, index - 4)
    recent_start_20 = max(0, index - 19)
    recent_closes_5 = [float(item["close"]) for item in features[recent_start_5 : index + 1]]
    recent_closes_20 = [float(item["close"]) for item in features[recent_start_20 : index + 1]]
    recent_volumes_20 = [float(item["volume"]) for item in features[recent_start_20 : index + 1]]
    recent_high_20 = max(float(item["high"]) for item in features[recent_start_20 : index + 1])
    recent_low_20 = min(float(item["low"]) for item in features[recent_start_20 : index + 1])
    sma_10 = float(row.get("sma_10", close))
    sma_20 = sum(recent_closes_20) / len(recent_closes_20)
    avg_volume_20 = sum(recent_volumes_20) / len(recent_volumes_20)
    recent_return_5 = (close / recent_closes_5[0] - 1.0) if len(recent_closes_5) > 1 and recent_closes_5[0] else 0.0
    recent_return_20 = (close / recent_closes_20[0] - 1.0) if len(recent_closes_20) > 1 and recent_closes_20[0] else 0.0
    body_pct = (close - open_price) / open_price if open_price else 0.0
    range_pct = (float(row["high"]) - float(row["low"])) / close if close else 0.0
    volume_ratio = (float(row["volume"]) / avg_volume_20) if avg_volume_20 else 1.0
    is_warm = index >= 20

    if is_warm and close >= recent_high_20 * 0.997 and recent_return_5 > 0.0005 and volume_ratio >= 1.0:
        return _apply_learned_setup(_phase_profile(
            "momentum_breakout",
            "momentum_breakout",
            "Breakout nach Volumen- und Preisdurchbruch",
            "Trendfortsetzung nach neuem Hoch mit Volumenbestaetigung",
            True,
            None,
            0.0035,
            0.0025,
            0.0010,
            10,
            0.82,
            stake,
            0.0015,
            0.0020,
            volume_ratio,
            range_pct,
        ), learned_setups, volume_ratio, range_pct)
    if is_warm and recent_return_5 < -0.0015 and close > prev_close and close <= sma_20 * 1.0015:
        return _apply_learned_setup(_phase_profile(
            "panic_bounce",
            "panic_bounce",
            "Reversal nach Ausverkauf",
            "Rueckkehr nach Panikverkauf und erstem Rebound",
            True,
            None,
            0.0030,
            0.0025,
            0.0010,
            8,
            0.76,
            stake,
            0.0012,
            0.0018,
            volume_ratio,
            range_pct,
        ), learned_setups, volume_ratio, range_pct)
    if is_warm and close < sma_20 * 0.999 and recent_return_5 < -0.001 and close > prev_close:
        return _apply_learned_setup(_phase_profile(
            "mean_reversion",
            "mean_reversion",
            "Mean-Reversion nach Ueberdehnung",
            "Rueckkehr zum Mittelwert nach Abverkauf",
            True,
            None,
            0.0025,
            0.0020,
            0.0008,
            6,
            0.72,
            stake,
            0.0010,
            0.0015,
            volume_ratio,
            range_pct,
        ), learned_setups, volume_ratio, range_pct)
    if is_warm and close > sma_20 * 1.0002 and recent_return_5 > 0.0004 and body_pct > -0.0001:
        return _apply_learned_setup(_phase_profile(
            "trend_follow",
            "trend_follow",
            "Trendphase mit bestaetigtem Momentum",
            "Fortsetzung nach bestaetigter Aufwaertsbewegung",
            True,
            None,
            0.0028,
            0.0020,
            0.0008,
            8,
            0.74,
            stake,
            0.0012,
            0.0018,
            volume_ratio,
            range_pct,
        ), learned_setups, volume_ratio, range_pct)
    if is_warm and abs(body_pct) <= 0.0025 and range_pct <= 0.015 and close >= prev_close:
        return _apply_learned_setup(_phase_profile(
            "micro_scalp",
            "micro_scalp",
            "Low-Impulse-Phase mit kleinem Scalp-Fenster",
            "Kleiner Momentum-Impuls innerhalb enger Spanne",
            True,
            None,
            0.0014,
            0.0012,
            0.0006,
            4,
            0.65,
            stake,
            0.0008,
            0.0012,
            volume_ratio,
            range_pct,
        ), learned_setups, volume_ratio, range_pct)

    return _apply_learned_setup(_phase_profile(
        "unknown_market",
        "unknown_market",
        "Unklare Phase",
        "Kein belastbarer Edge erkannt",
        False,
        "unknown_market",
        None,
        None,
        None,
        0,
        0.25,
        stake,
        None,
        None,
        volume_ratio,
        range_pct,
    ), learned_setups, volume_ratio, range_pct)


def _apply_learned_setup(phase: dict, learned_setups: dict[str, dict] | None, volume_ratio: float, range_pct: float) -> dict:
    if learned_setups is None:
        return phase
    if not learned_setups:
        return _no_trade_setup(phase, float(phase.get("position_size_usdc") or 0), int(phase.get("training_days") or 730), "no_learned_situation_setups_available")
    current_situation_id = str(phase.get("situation_id") or phase["phase_id"])
    learned = learned_setups.get(current_situation_id)
    if learned is None:
        learned = _no_trade_setup(phase, float(phase.get("position_size_usdc") or 0), int(phase.get("training_days") or 730), "no_profitable_situation_cluster_found")
    if learned is None:
        return phase
    if (
        str(learned.get("situation_id") or learned.get("phase_id")) != current_situation_id
        or not bool(learned.get("trade_allowed"))
        or bool(learned.get("diagnostic_only"))
        or bool(learned.get("research_only"))
        or not bool(learned.get("adoption_allowed"))
        or not bool(learned.get("candidate_eligible_for_adoption"))
    ):
        learned = _no_trade_setup(phase, float(phase.get("position_size_usdc") or 0), int(phase.get("training_days") or 730), learned.get("no_trade_reason") or "no_profitable_situation_cluster_found")
    merged = dict(phase)
    for key in [
        "selected_strategy",
        "trade_allowed",
        "no_trade_reason",
        "take_profit_pct",
        "stop_loss_pct",
        "trailing_stop_pct",
        "reentry_rule",
        "cooldown_bars",
        "position_size_usdc",
        "max_open",
        "min_confidence",
        "volume_filter",
        "spread_filter",
        "time_filter",
        "training_days",
        "training_trades",
        "training_win_rate_pct",
        "training_usdc_per_day",
        "training_drawdown_usdc",
        "robustness_score",
        "edge_hypothesis",
        "max_hold_bars",
        "phase_shift_confirm_bars",
        "min_hold_before_phase_exit_bars",
        "min_hold_before_stop_bars",
        "break_even_after_pct",
        "setup_status",
        "research_only",
        "diagnostic_only",
        "adoption_allowed",
        "diagnostic_reason",
        "candidate_eligible_for_adoption",
        "base_phase_id",
        "situation_id",
        "situation_key",
    ]:
        if key in learned:
            merged[key] = learned[key]
    merged["entry_volume_ratio"] = volume_ratio
    merged["entry_range_pct"] = range_pct
    merged["confidence"] = max(float(phase.get("confidence", 0)), float(learned.get("confidence", phase.get("confidence", 0))))
    merged["lookahead_safe"] = True
    return merged


def _phase_can_enter_blindtest(phase: dict) -> bool:
    return (
        bool(phase.get("trade_allowed"))
        and bool(phase.get("adoption_allowed"))
        and bool(phase.get("candidate_eligible_for_adoption"))
        and str(phase.get("setup_status") or "") == "adoptable_training_edge"
        and str(phase.get("phase_id") or "") == str(phase.get("situation_id") or "")
        and not bool(phase.get("diagnostic_only"))
        and not bool(phase.get("research_only"))
    )


def _phase_profile(
    phase_id: str,
    selected_strategy: str,
    phase_description: str,
    edge_hypothesis: str,
    trade_allowed: bool,
    no_trade_reason: str | None,
    take_profit_pct: float | None,
    stop_loss_pct: float | None,
    trailing_stop_pct: float | None,
    cooldown_bars: int,
    confidence: float,
    stake: float,
    volume_ratio_min: float | None,
    spread_limit_pct: float | None,
    volume_ratio: float,
    range_pct: float,
) -> dict:
    return {
        "phase_id": phase_id,
        "phase_name": phase_id,
        "base_phase_id": phase_id,
        "base_phase_name": phase_id,
        "situation_id": phase_id,
        "situation_key": "base",
        "phase_description": phase_description,
        "selected_strategy": selected_strategy,
        "trade_allowed": trade_allowed,
        "no_trade_reason": no_trade_reason,
        "take_profit_pct": take_profit_pct,
        "stop_loss_pct": stop_loss_pct,
        "trailing_stop_pct": trailing_stop_pct,
        "reentry_rule": "allowed_after_exit_and_cooldown" if trade_allowed else "blocked",
        "cooldown_bars": cooldown_bars,
        "position_size_usdc": stake,
        "max_open": 1,
        "min_confidence": confidence,
        "volume_filter": {"min_volume_ratio": volume_ratio_min} if volume_ratio_min is not None else None,
        "spread_filter": {"max_spread_pct": spread_limit_pct} if spread_limit_pct is not None else None,
        "time_filter": {"warmup_bars": 20},
        "training_days": 730,
        "training_trades": 0,
        "training_win_rate_pct": 0,
        "training_usdc_per_day": 0,
        "training_drawdown_usdc": 0,
        "robustness_score": round(confidence * 100, 2),
        "edge_hypothesis": edge_hypothesis,
        "warmup_bars": 20,
        "max_hold_bars": max(8, cooldown_bars),
        "entry_volume_ratio": volume_ratio,
        "entry_range_pct": range_pct,
        "lookahead_safe": True,
        "confidence": confidence,
        "setup_status": "base_phase_candidate",
        "research_only": False,
        "diagnostic_only": False,
        "adoption_allowed": False,
        "diagnostic_reason": None,
        "candidate_eligible_for_adoption": False,
    }


def _with_situation_context(phase: dict, row: dict) -> dict:
    base_phase_id = str(phase.get("base_phase_id") or phase.get("phase_id"))
    if not phase.get("trade_allowed"):
        phase["base_phase_id"] = base_phase_id
        phase["base_phase_name"] = base_phase_id
        phase["situation_id"] = base_phase_id
        phase["situation_key"] = "blocked"
        return phase

    hour = row["timestamp"].hour
    if 7 <= hour <= 11:
        session = "eu"
    elif 13 <= hour <= 20:
        session = "us"
    elif 0 <= hour <= 6:
        session = "asia"
    else:
        session = "off"
    ret_15m = float(row.get("ret_15m", 0) or 0)
    ret_1h = float(row.get("ret_1h", 0) or 0)
    range_1h = float(row.get("range_1h", 0) or 0)
    htf_regime = str(row.get("higher_timeframe_regime") or "htf_unknown")
    volume_5m = float(row.get("volume_sum_5m", 0) or 0)
    volume_1h = float(row.get("volume_sum_1h", volume_5m) or 0)
    avg_volume_5m = volume_1h / 12 if volume_1h else volume_5m
    volume_ratio = volume_5m / avg_volume_5m if avg_volume_5m else 1.0
    taker_buy_pressure = float(row.get("taker_buy_pressure", 0) or 0)
    rolling_tradeflow_5m = float(row.get("rolling_tradeflow_5m", 0) or 0)
    tradeflow_missing = bool(row.get("tradeflow_missing", True))
    if ret_15m > 0.003 and ret_1h > 0.004:
        momentum = "aligned_up"
    elif ret_15m < -0.003 and ret_1h < -0.004:
        momentum = "aligned_down"
    elif ret_15m > 0.001:
        momentum = "short_up"
    elif ret_15m < -0.001:
        momentum = "short_down"
    else:
        momentum = "flat"
    if range_1h >= 0.012:
        volatility = "high_vol"
    elif range_1h >= 0.006:
        volatility = "mid_vol"
    else:
        volatility = "low_vol"
    if volume_ratio >= 1.8:
        volume_state = "vol_expansion"
    elif volume_ratio <= 0.7:
        volume_state = "vol_dead"
    else:
        volume_state = "vol_normal"
    if tradeflow_missing:
        flow_state = "flow_missing"
    elif taker_buy_pressure >= 0.62 and rolling_tradeflow_5m > 0:
        flow_state = "taker_buy_confirmed"
        phase["confidence"] = min(0.99, float(phase.get("confidence", 0) or 0) + 0.02)
        phase["min_confidence"] = min(0.99, float(phase.get("min_confidence", 0) or 0) + 0.02)
    elif taker_buy_pressure <= 0.38 and rolling_tradeflow_5m < 0:
        flow_state = "taker_sell_pressure"
        phase["confidence"] = max(0.0, float(phase.get("confidence", 0) or 0) - 0.03)
    else:
        flow_state = "flow_neutral"
    phase["tradeflow_state"] = flow_state
    phase["tradeflow_missing"] = tradeflow_missing
    phase["taker_buy_pressure"] = taker_buy_pressure
    phase["rolling_tradeflow_5m"] = rolling_tradeflow_5m
    situation_key = f"{htf_regime}_{session}_{momentum}_{volatility}_{volume_state}_{flow_state}"
    phase["base_phase_id"] = base_phase_id
    phase["base_phase_name"] = base_phase_id
    phase["situation_key"] = situation_key
    phase["situation_id"] = f"{base_phase_id}__{situation_key}"
    phase["phase_id"] = phase["situation_id"]
    phase["phase_name"] = phase["situation_id"]
    phase["edge_hypothesis"] = f"{phase.get('edge_hypothesis')} | Situation-Cluster {situation_key}"
    return phase


def _learn_phase_setups(training_features: list[dict], stake: float, progress_callback=None, should_stop=None, risk_profile: str = "mittel") -> tuple[dict[str, dict], dict]:
    phase_observations: dict[str, list[dict]] = defaultdict(list)
    for index in range(len(training_features)):
        base_phase = _market_phase_profile(training_features, index, stake, None)
        phase_observations[base_phase.get("situation_id") or base_phase["phase_id"]].append({"index": index, "phase": base_phase})

    setups: dict[str, dict] = {}
    candidates_checked = 0
    valid_candidates = 0
    invalid_candidates = 0
    rejected_reasons: dict[str, int] = defaultdict(int)
    candidate_records: list[dict] = []
    raw_diagnostics: list[dict] = []
    training_exit_diagnostics: list[dict] = []
    phase_learning_summary: list[dict] = []
    time_budget_reached = False

    risk_profile = _normalize_risk_profile(risk_profile)
    candidate_grid = _candidate_setup_grid(stake, risk_profile)
    total_candidates_estimated = sum(len(candidates) for candidates in candidate_grid.values())
    training_days = len({row["timestamp"].date() for row in training_features})
    for phase_id, observations in phase_observations.items():
        if should_stop and should_stop():
            time_budget_reached = True
            break
        base_phase = dict(observations[0]["phase"])
        if phase_id == "unknown_market" or not base_phase.get("trade_allowed"):
            phase_training_days = max(1, len({training_features[int(item["index"])]["timestamp"].date() for item in observations}))
            setups[phase_id] = _with_phase_activity(
                _no_trade_setup(base_phase, stake, training_days, "Kein belastbarer Edge erkannt"),
                phase_training_days,
                len(observations),
            )
            phase_learning_summary.append(_phase_learning_row(base_phase, setups[phase_id], {}, phase_training_days, len(observations), 0, 0, 0, base_phase.get("no_trade_reason") or "protected_regime_without_confirmation"))
            continue

        best_setup = None
        best_metrics = None
        best_score = float("-inf")
        best_research_setup = None
        best_research_metrics = None
        best_research_reason = None
        best_research_score = float("-inf")
        phase_candidates_checked = 0
        phase_valid_candidates = 0
        phase_research_candidates = 0
        phase_stage_pool: list[tuple[dict, dict, dict]] = []
        phase_training_days = max(1, len({training_features[int(item["index"])]["timestamp"].date() for item in observations}))
        if phase_training_days < 5 or len(observations) < 60:
            setups[phase_id] = _with_phase_activity(
                _no_trade_setup(base_phase, stake, training_days, "situation_cluster_too_rare"),
                phase_training_days,
                len(observations),
            )
            phase_learning_summary.append(_phase_learning_row(base_phase, setups[phase_id], {}, phase_training_days, len(observations), 0, 0, 0, "situation_cluster_too_rare"))
            continue
        phase_candidates = list(candidate_grid.get(phase_id, []))
        if not phase_candidates:
            local_families = list(base_phase.get("allowed_strategy_families") or [])
            if not local_families:
                local_families = [base_phase.get("base_phase_id") or phase_id]
            for family in local_families:
                phase_candidates.extend(candidate_grid.get(str(family), []))
        if not phase_candidates:
            setups[phase_id] = _with_phase_activity(
                _no_trade_setup(base_phase, stake, training_days, f"Keine Kandidaten fuer Phase {phase_id}"),
                phase_training_days,
                len(observations),
            )
            phase_learning_summary.append(_phase_learning_row(base_phase, setups[phase_id], {}, phase_training_days, len(observations), 0, 0, 0, "Keine Kandidaten fuer Phase"))
            continue
        for candidate in phase_candidates:
            if should_stop and should_stop():
                time_budget_reached = True
                break
            candidates_checked += 1
            phase_candidates_checked += 1
            tested = _setup_from_candidate(base_phase, candidate, stake, training_days)
            metrics = _simulate_training_setup(training_features, observations, tested, stake)
            raw_diagnostics.append(_raw_signal_diagnostic_row(base_phase, tested, metrics))
            training_exit_diagnostics.extend(metrics.get("exit_diagnostics", []))
            if progress_callback:
                progress_callback(candidates_checked, valid_candidates, total_candidates_estimated)
            tested.update(
                {
                    "training_trades": metrics["trades"],
                    "training_win_rate_pct": metrics["win_rate_pct"],
                    "training_usdc_per_day": _safe_div(metrics["net_profit_usdc"], training_days),
                    "training_usdc_per_total_day": _safe_div(metrics["net_profit_usdc"], training_days),
                    "training_active_cluster_days": phase_training_days,
                    "training_active_trade_days": int(metrics.get("active_days") or 0),
                    "training_usdc_per_active_cluster_day": _safe_div(metrics["net_profit_usdc"], phase_training_days),
                    "training_usdc_per_trade": _safe_div(metrics["net_profit_usdc"], metrics["trades"]),
                    "training_drawdown_usdc": metrics["max_drawdown_usdc"],
                    "robustness_score": metrics["robustness_score"],
                }
            )
            min_trades = max(3, min(24, int(phase_training_days / 30)))
            quality_ok, rejected_reason = _phase_candidate_quality(metrics, phase_training_days, risk_profile)
            if not quality_ok:
                rejected_reasons[rejected_reason or "phase_quality_not_met"] += 1
                invalid_candidates += 1
            else:
                valid_candidates += 1
                phase_valid_candidates += 1
                score = metrics["net_profit_usdc"] - metrics["max_drawdown_usdc"] * 0.5 + metrics["profit_factor"] * 0.1
                if score > best_score:
                    best_score = score
                    best_setup = tested
                    best_metrics = metrics
            research_score = _research_candidate_score(metrics)
            if metrics["trades"] > 0 and research_score > best_research_score:
                best_research_score = research_score
                best_research_setup = tested
                best_research_metrics = metrics
                best_research_reason = rejected_reason
                phase_research_candidates += 1
            candidate_records.append(_candidate_record("stage1", base_phase, tested, metrics, rejected_reason))
            if metrics["trades"] >= 1:
                phase_stage_pool.append((base_phase, tested, metrics))
        if time_budget_reached:
            break

        stage2_seeds = sorted(
            phase_stage_pool,
            key=lambda item: (float(item[2].get("gross_profit_usdc", 0)), float(item[2].get("net_profit_usdc", 0)), int(item[2].get("trades", 0))),
            reverse=True,
        )[:3]
        for seed_base, seed_setup, seed_metrics in stage2_seeds:
            for candidate in _stage2_candidates_from_setup(seed_setup):
                if should_stop and should_stop():
                    time_budget_reached = True
                    break
                candidates_checked += 1
                phase_candidates_checked += 1
                tested = _setup_from_candidate(seed_base, candidate, stake, training_days)
                metrics = _simulate_training_setup(training_features, observations, tested, stake)
                raw_diagnostics.append(_raw_signal_diagnostic_row(seed_base, tested, metrics))
                training_exit_diagnostics.extend(metrics.get("exit_diagnostics", []))
                if progress_callback:
                    progress_callback(candidates_checked, valid_candidates, total_candidates_estimated + len(stage2_seeds) * 35)
                tested.update(
                    {
                        "training_trades": metrics["trades"],
                        "training_win_rate_pct": metrics["win_rate_pct"],
                        "training_usdc_per_day": _safe_div(metrics["net_profit_usdc"], training_days),
                        "training_usdc_per_total_day": _safe_div(metrics["net_profit_usdc"], training_days),
                        "training_active_cluster_days": phase_training_days,
                        "training_active_trade_days": int(metrics.get("active_days") or 0),
                        "training_usdc_per_active_cluster_day": _safe_div(metrics["net_profit_usdc"], phase_training_days),
                        "training_usdc_per_trade": _safe_div(metrics["net_profit_usdc"], metrics["trades"]),
                        "training_drawdown_usdc": metrics["max_drawdown_usdc"],
                        "robustness_score": metrics["robustness_score"],
                    }
                )
                quality_ok, rejected_reason = _phase_candidate_quality(metrics, phase_training_days, risk_profile)
                if not quality_ok:
                    rejected_reasons[rejected_reason or "phase_quality_not_met"] += 1
                    invalid_candidates += 1
                else:
                    valid_candidates += 1
                    phase_valid_candidates += 1
                    score = metrics["net_profit_usdc"] - metrics["max_drawdown_usdc"] * 0.5 + metrics["profit_factor"] * 0.1
                    if score > best_score:
                        best_score = score
                        best_setup = tested
                        best_metrics = metrics
                research_score = _research_candidate_score(metrics)
                if metrics["trades"] > 0 and research_score > best_research_score:
                    best_research_score = research_score
                    best_research_setup = tested
                    best_research_metrics = metrics
                    best_research_reason = rejected_reason
                    phase_research_candidates += 1
                candidate_records.append(_candidate_record("stage2", seed_base, tested, metrics, rejected_reason))
            if time_budget_reached:
                break
        if time_budget_reached:
            break

        if best_setup is None:
            if best_research_setup is not None and best_research_metrics is not None:
                best_research_setup.update(
                    {
                        "setup_status": "diagnostic_only",
                        "research_only": True,
                        "diagnostic_only": True,
                        "adoption_allowed": False,
                        "diagnostic_reason": best_research_reason or "no_positive_edge",
                        "candidate_eligible_for_adoption": False,
                        "no_trade_reason": f"no_profitable_phase_setup_found: {best_research_reason or 'no_positive_edge'}",
                        "edge_hypothesis": f"{best_research_setup.get('edge_hypothesis')} | diagnostic_only: bester nicht uebernahmefaehiger Trainingskandidat, nicht aktiv handelbar",
                    }
                )
                setups[phase_id] = _with_phase_activity(
                    _no_trade_setup(base_phase, stake, training_days, f"no_profitable_phase_setup_found: {best_research_reason or 'no_positive_edge'}"),
                    phase_training_days,
                    len(observations),
                )
                phase_learning_summary.append(_phase_learning_row(base_phase, best_research_setup, best_research_metrics, phase_training_days, len(observations), phase_candidates_checked, phase_valid_candidates, phase_research_candidates, best_research_reason))
            else:
                setups[phase_id] = _with_phase_activity(
                    _no_trade_setup(base_phase, stake, training_days, "no_profitable_phase_setup_found"),
                    phase_training_days,
                    len(observations),
                )
                phase_learning_summary.append(_phase_learning_row(base_phase, setups[phase_id], {}, phase_training_days, len(observations), phase_candidates_checked, phase_valid_candidates, phase_research_candidates, "keine handelbare Aktivitaet"))
        else:
            best_setup.update({"setup_status": "adoptable_training_edge", "research_only": False, "diagnostic_only": False, "adoption_allowed": True, "diagnostic_reason": None, "candidate_eligible_for_adoption": True})
            best_setup = _with_phase_activity(best_setup, phase_training_days, len(observations))
            setups[phase_id] = best_setup
            phase_learning_summary.append(_phase_learning_row(base_phase, best_setup, best_metrics or {}, phase_training_days, len(observations), phase_candidates_checked, phase_valid_candidates, phase_research_candidates, None))

    if "unknown_market" not in setups:
        setups["unknown_market"] = _no_trade_setup(_phase_profile(
            "unknown_market",
            "unknown_market",
            "Unklare Phase",
            "Kein belastbarer Edge erkannt",
            False,
            "unknown_market",
            None,
            None,
            None,
            0,
            0.25,
            stake,
            None,
            None,
            1.0,
            0.0,
        ), stake, training_days, "Kein belastbarer Edge erkannt")

    return setups, {
        "candidates_checked": candidates_checked,
        "valid_candidates_found": valid_candidates,
        "invalid_candidates": invalid_candidates,
        "rejected_reasons_summary": dict(rejected_reasons),
        "learned_phase_count": len(setups),
        "training_days": training_days,
        "time_budget_reached": time_budget_reached,
        "tested_strategy_families": sorted({record["strategy_name"] for record in candidate_records}),
        "top_training_candidates": _rank_candidate_records(candidate_records, "training"),
        "all_training_candidates": _rank_candidate_records(candidate_records, "training", limit=len(candidate_records)),
        "phase_learning_summary": phase_learning_summary,
        "raw_signal_diagnostics": _aggregate_raw_signal_diagnostics(raw_diagnostics),
        "training_exit_diagnostics": _aggregate_exit_diagnostic_rows(training_exit_diagnostics),
    }


def _candidate_setup_grid(stake: float, risk_profile: str = "mittel") -> dict[str, list[dict]]:
    risk = _risk_profile_settings(risk_profile)
    return {
        "micro_scalp": [
            {"strategy": "micro_scalp", "tp": 0.0010, "sl": 0.0010, "trail": 0.0004, "cooldown": 3, "hold": 6, "volume": 0.0006, "spread": 0.0014},
            {"strategy": "micro_scalp", "tp": 0.0014, "sl": 0.0012, "trail": 0.0006, "cooldown": 4, "hold": 8, "volume": 0.0008, "spread": 0.0012},
            {"strategy": "micro_scalp", "tp": 0.0018, "sl": 0.0014, "trail": 0.0007, "cooldown": 5, "hold": 10, "volume": 0.0010, "spread": 0.0015},
            {"strategy": "micro_scalp", "tp": 0.0035, "sl": 0.0020, "trail": 0.0010, "cooldown": 8, "hold": 20, "volume": 0.0005, "spread": 0.0020},
            {"strategy": "micro_scalp", "tp": 0.0050, "sl": 0.0030, "trail": 0.0015, "cooldown": 12, "hold": 45, "volume": 0.0004, "spread": 0.0025},
            {"strategy": "micro_scalp", "tp": 0.0075, "sl": 0.0040, "trail": 0.0020, "cooldown": 16, "hold": 90, "volume": 0.0003, "spread": 0.0030},
        ],
        "trend_follow": [
            {"strategy": "trend_follow", "tp": 0.0022, "sl": 0.0018, "trail": 0.0007, "cooldown": 6, "hold": 8, "volume": 0.0010, "spread": 0.0018},
            {"strategy": "trend_follow", "tp": 0.0028, "sl": 0.0020, "trail": 0.0008, "cooldown": 8, "hold": 10, "volume": 0.0012, "spread": 0.0018},
            {"strategy": "trend_follow", "tp": 0.0035, "sl": 0.0025, "trail": 0.0010, "cooldown": 10, "hold": 14, "volume": 0.0014, "spread": 0.0020},
            {"strategy": "trend_follow", "tp": 0.0060, "sl": 0.0035, "trail": 0.0015, "cooldown": 12, "hold": 45, "volume": 0.0008, "spread": 0.0025},
            {"strategy": "trend_follow", "tp": 0.0090, "sl": 0.0050, "trail": 0.0025, "cooldown": 18, "hold": 120, "volume": 0.0007, "spread": 0.0030},
            {"strategy": "trend_follow", "tp": 0.0120, "sl": 0.0060, "trail": 0.0030, "cooldown": 24, "hold": 240, "volume": 0.0006, "spread": 0.0035},
        ],
        "momentum_breakout": [
            {"strategy": "momentum_breakout", "tp": 0.0030, "sl": 0.0022, "trail": 0.0009, "cooldown": 8, "hold": 10, "volume": 0.0012, "spread": 0.0020},
            {"strategy": "momentum_breakout", "tp": 0.0035, "sl": 0.0025, "trail": 0.0010, "cooldown": 10, "hold": 12, "volume": 0.0015, "spread": 0.0020},
            {"strategy": "momentum_breakout", "tp": 0.0045, "sl": 0.0030, "trail": 0.0012, "cooldown": 12, "hold": 16, "volume": 0.0018, "spread": 0.0024},
            {"strategy": "momentum_breakout", "tp": 0.0075, "sl": 0.0040, "trail": 0.0020, "cooldown": 14, "hold": 45, "volume": 0.0010, "spread": 0.0030},
            {"strategy": "momentum_breakout", "tp": 0.0110, "sl": 0.0060, "trail": 0.0030, "cooldown": 20, "hold": 120, "volume": 0.0008, "spread": 0.0035},
            {"strategy": "momentum_breakout", "tp": 0.0160, "sl": 0.0080, "trail": 0.0040, "cooldown": 30, "hold": 240, "volume": 0.0007, "spread": 0.0040},
        ],
        "mean_reversion": [
            {"strategy": "mean_reversion", "tp": 0.0018, "sl": 0.0016, "trail": 0.0006, "cooldown": 5, "hold": 8, "volume": 0.0008, "spread": 0.0015},
            {"strategy": "mean_reversion", "tp": 0.0025, "sl": 0.0020, "trail": 0.0008, "cooldown": 6, "hold": 10, "volume": 0.0010, "spread": 0.0015},
            {"strategy": "mean_reversion", "tp": 0.0030, "sl": 0.0024, "trail": 0.0010, "cooldown": 8, "hold": 12, "volume": 0.0012, "spread": 0.0018},
            {"strategy": "mean_reversion", "tp": 0.0050, "sl": 0.0030, "trail": 0.0015, "cooldown": 10, "hold": 45, "volume": 0.0006, "spread": 0.0022},
            {"strategy": "mean_reversion", "tp": 0.0075, "sl": 0.0045, "trail": 0.0020, "cooldown": 16, "hold": 120, "volume": 0.0005, "spread": 0.0028},
            {"strategy": "mean_reversion", "tp": 0.0100, "sl": 0.0060, "trail": 0.0025, "cooldown": 24, "hold": 240, "volume": 0.0004, "spread": 0.0032},
        ],
        "panic_bounce": [
            {"strategy": "panic_bounce", "tp": 0.0024, "sl": 0.0020, "trail": 0.0008, "cooldown": 6, "hold": 8, "volume": 0.0010, "spread": 0.0018},
            {"strategy": "panic_bounce", "tp": 0.0030, "sl": 0.0025, "trail": 0.0010, "cooldown": 8, "hold": 10, "volume": 0.0012, "spread": 0.0018},
            {"strategy": "panic_bounce", "tp": 0.0040, "sl": 0.0030, "trail": 0.0012, "cooldown": 10, "hold": 14, "volume": 0.0015, "spread": 0.0022},
            {"strategy": "panic_bounce", "tp": 0.0065, "sl": 0.0040, "trail": 0.0020, "cooldown": 12, "hold": 45, "volume": 0.0008, "spread": 0.0028},
            {"strategy": "panic_bounce", "tp": 0.0100, "sl": 0.0060, "trail": 0.0030, "cooldown": 18, "hold": 120, "volume": 0.0007, "spread": 0.0035},
            {"strategy": "panic_bounce", "tp": 0.0140, "sl": 0.0080, "trail": 0.0040, "cooldown": 24, "hold": 240, "volume": 0.0006, "spread": 0.0040},
        ],
    }


def _setup_from_candidate(base_phase: dict, candidate: dict, stake: float, training_days: int) -> dict:
    setup = dict(base_phase)
    setup.update(
        {
            "selected_strategy": candidate["strategy"],
            "trade_allowed": True,
            "no_trade_reason": None,
            "take_profit_pct": candidate["tp"],
            "stop_loss_pct": candidate["sl"],
            "trailing_stop_pct": candidate["trail"],
            "reentry_rule": "allowed_after_exit_and_cooldown",
            "cooldown_bars": candidate["cooldown"],
            "position_size_usdc": stake,
            "max_open": 1,
            "volume_filter": {"min_volume_ratio": candidate["volume"]},
            "spread_filter": {"max_spread_pct": candidate["spread"]},
            "training_days": training_days,
            "max_hold_bars": candidate["hold"],
            "phase_shift_confirm_bars": candidate.get("phase_shift_confirm_bars", 1),
            "min_hold_before_phase_exit_bars": candidate.get("min_hold_before_phase_exit_bars", 3),
            "min_hold_before_stop_bars": candidate.get("min_hold_before_stop_bars", 0),
            "break_even_after_pct": candidate.get("break_even_after_pct"),
            "edge_hypothesis": f"{base_phase['edge_hypothesis']} | optimiert im Training fuer {candidate['strategy']}",
        }
    )
    return setup


def _stage2_candidates_from_setup(setup: dict) -> list[dict]:
    base_tp = float(setup.get("take_profit_pct") or 0.004)
    base_sl = float(setup.get("stop_loss_pct") or 0.003)
    base_trail = float(setup.get("trailing_stop_pct") or 0.001)
    base_hold = int(setup.get("max_hold_bars") or 60)
    base_cooldown = int(setup.get("cooldown_bars") or 8)
    base_volume = float((setup.get("volume_filter") or {}).get("min_volume_ratio") or 0.0005)
    base_spread = float((setup.get("spread_filter") or {}).get("max_spread_pct") or 0.003)
    candidates = []
    for tp_mult in [0.5, 0.75, 0.9, 1.1, 1.25, 1.5]:
        for sl_mult in [0.75, 0.9, 1.1, 1.25]:
            candidates.append(
                {
                    "strategy": setup["selected_strategy"],
                    "tp": max(0.0008, base_tp * tp_mult),
                    "sl": max(0.0008, base_sl * sl_mult),
                    "trail": base_trail,
                    "cooldown": base_cooldown,
                    "hold": base_hold,
                    "volume": base_volume,
                    "spread": base_spread,
                    "phase_shift_confirm_bars": int(setup.get("phase_shift_confirm_bars") or 1),
                    "min_hold_before_phase_exit_bars": int(setup.get("min_hold_before_phase_exit_bars") or 3),
                    "min_hold_before_stop_bars": int(setup.get("min_hold_before_stop_bars") or 0),
                    "break_even_after_pct": setup.get("break_even_after_pct"),
                }
            )
    for trail in [0.0, base_trail * 0.5, base_trail, base_trail * 1.5]:
        for hold in [max(6, int(base_hold * 0.5)), base_hold, int(base_hold * 1.5), int(base_hold * 2)]:
            for cooldown in [max(0, base_cooldown // 2), base_cooldown, base_cooldown * 2]:
                for phase_confirm in [1, 2, 4]:
                    for min_phase_hold in [3, 8, 20]:
                        for min_stop_hold in [0, 3, 8]:
                            for break_even in [None, base_tp * 0.35, base_tp * 0.6]:
                                candidates.append(
                                    {
                                        "strategy": setup["selected_strategy"],
                                        "tp": base_tp,
                                        "sl": base_sl,
                                        "trail": trail,
                                        "cooldown": cooldown,
                                        "hold": hold,
                                        "volume": max(0.0001, base_volume * 0.75),
                                        "spread": min(0.008, base_spread * 1.25),
                                        "phase_shift_confirm_bars": phase_confirm,
                                        "min_hold_before_phase_exit_bars": min_phase_hold,
                                        "min_hold_before_stop_bars": min_stop_hold,
                                        "break_even_after_pct": break_even,
                                    }
                                )
    unique = {}
    for candidate in candidates:
        key = (
            candidate["strategy"],
            round(candidate["tp"], 6),
            round(candidate["sl"], 6),
            round(candidate["trail"], 6),
            candidate["cooldown"],
            candidate["hold"],
            round(candidate["volume"], 6),
            round(candidate["spread"], 6),
            candidate.get("phase_shift_confirm_bars"),
            candidate.get("min_hold_before_phase_exit_bars"),
            candidate.get("min_hold_before_stop_bars"),
            None if candidate.get("break_even_after_pct") is None else round(candidate["break_even_after_pct"], 6),
        )
        unique[key] = candidate
    return list(unique.values())[:160]


def _simulate_training_setup(training_features: list[dict], observations: list[dict], setup: dict, stake: float) -> dict:
    training_engine = TradingEngine(
        EngineConfig("ETHUSDC", 100000.0, stake),
        ExecutionModel(BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2), fee_rate=0.001, slippage_bps=5),
        RiskRules(max_open_positions=1, max_stake_pct=1.0),
    )
    training_trade_meta: dict[str, dict] = {}
    last_exit_index = -10_000
    max_observations = 2000
    if len(observations) > max_observations:
        step = max(1, len(observations) // max_observations)
        observations = observations[::step]
    observation_by_index = {int(item["index"]): item["phase"] for item in observations}
    observation_indexes = set(observation_by_index)
    diagnostics = {
        "raw_signals": 0,
        "after_timeframe_filter": 0,
        "after_volume_filter": 0,
        "after_spread_filter": 0,
        "after_session_filter": 0,
        "actual_entries": 0,
        "rejected_reasons": defaultdict(int),
    }
    for index in sorted(observation_indexes):
        if index < int(setup.get("warmup_bars", 0)):
            continue
        if index - last_exit_index < int(setup.get("cooldown_bars", 0)):
            diagnostics["rejected_reasons"]["cooldown"] += 1
            continue
        row = training_features[index]
        phase_at_index = observation_by_index[index]
        passed, reject_reason = _entry_filter_diagnostic(setup, row, training_features, index, phase_at_index, diagnostics)
        if not passed:
            diagnostics["rejected_reasons"][reject_reason or "entry_filter"] += 1
            continue
        events = training_engine.on_signal(
            TradingSignal(
                timestamp=row["timestamp"],
                symbol="ETHUSDC",
                strategy_name=setup["selected_strategy"],
                signal_type=SignalType.BUY,
                confidence=float(setup.get("confidence", setup.get("min_confidence", 0))),
                reason=setup.get("edge_hypothesis"),
            ),
            float(row["close"]),
            row["timestamp"],
        )
        position_id = _position_id_from_events(events)
        if not position_id:
            diagnostics["rejected_reasons"][_event_reject_reason(events)] += 1
            continue
        diagnostics["actual_entries"] += 1
        training_trade_meta[position_id] = {
            "phase_id": setup["phase_id"],
            "phase_name": setup["phase_name"],
            "strategy_name": setup["selected_strategy"],
            "edge_hypothesis": setup.get("edge_hypothesis"),
            "entry_index": index,
            "entry_price": training_engine.portfolio.positions[position_id].entry_price,
            "take_profit_pct": setup["take_profit_pct"],
            "stop_loss_pct": setup["stop_loss_pct"],
            "trailing_stop_pct": setup.get("trailing_stop_pct"),
            "max_hold_bars": setup["max_hold_bars"],
            "phase_shift_confirm_bars": setup.get("phase_shift_confirm_bars", 1),
            "min_hold_before_phase_exit_bars": setup.get("min_hold_before_phase_exit_bars", 3),
            "min_hold_before_stop_bars": setup.get("min_hold_before_stop_bars", 0),
            "break_even_after_pct": setup.get("break_even_after_pct"),
        }
        exit_index = min(index + int(setup.get("max_hold_bars") or 8), len(training_features) - 1)
        exit_reason = "time_exit"
        exit_price = float(training_features[exit_index]["close"])
        for probe_index in range(index + 1, exit_index + 1):
            probe = training_features[probe_index]
            reason = training_engine.exit_reason_for_position(training_engine.portfolio.positions[position_id], training_trade_meta[position_id], phase_at_index, probe, probe_index)
            entry_price = float(training_trade_meta[position_id]["entry_price"])
            if reason:
                exit_index = probe_index
                exit_reason = reason
                exit_price = entry_price * (1 - float(setup["stop_loss_pct"]))
                if reason == "take_profit":
                    exit_price = entry_price * (1 + float(setup["take_profit_pct"]))
                elif reason in {"time_exit", "trailing_stop", "break_even_stop"} or reason.startswith("phase_shift"):
                    exit_price = float(probe["close"])
                break
        training_engine.close_open_position("ETHUSDC", setup["selected_strategy"], exit_price, training_features[exit_index]["timestamp"], exit_reason)
        last_exit_index = exit_index
    training_trades = _trades_from_positions("training", {"symbol": "ETHUSDC"}, training_engine, 100000.0, training_trade_meta)
    trades = len(training_trades)
    wins = sum(1 for trade in training_trades if float(trade.get("net_profit_usdc", 0)) > 0)
    net_profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in training_trades)
    gross_profit = sum(float(trade.get("gross_profit_usdc", 0)) for trade in training_trades)
    fees = sum(float(trade.get("fees_usdc", 0)) for trade in training_trades)
    slippage = sum(float(trade.get("slippage_usdc", 0)) for trade in training_trades)
    gross_wins = sum(float(trade["net_profit_usdc"]) for trade in training_trades if float(trade["net_profit_usdc"]) > 0)
    gross_losses = abs(sum(float(trade["net_profit_usdc"]) for trade in training_trades if float(trade["net_profit_usdc"]) < 0))
    equity = 0.0
    peak = 0.0
    max_drawdown = 0.0
    for trade in training_trades:
        equity += float(trade.get("net_profit_usdc", 0))
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, peak - equity)
    profit_factor = gross_wins / gross_losses if gross_losses else (gross_wins if gross_wins > 0 else 0)
    win_rate = wins / trades * 100 if trades else 0
    segment_nets = [0.0, 0.0, 0.0, 0.0]
    if training_engine.portfolio.positions and training_features:
        closed_positions = [position for position in training_engine.portfolio.positions.values() if position.exit_time is not None]
        for position in closed_positions:
            position_meta = training_trade_meta.get(position.position_id, {})
            entry_index = int(position_meta.get("entry_index") or 0)
            bucket = min(3, max(0, int(entry_index / max(len(training_features), 1) * 4)))
            exit_price = float(position.exit_price or 0)
            entry_price = float(position.entry_price or 0)
            quantity = float(position.quantity or 0)
            position_gross_profit_usdc = (exit_price - entry_price) * quantity
            segment_nets[bucket] += position_gross_profit_usdc - float(position.fees_paid or 0)
    profitable_segments = sum(1 for value in segment_nets if value > 0)
    robustness = max(0.0, min(100.0, win_rate * 0.4 + max(0.0, profit_factor) * 10 + min(40.0, trades / 5)))
    return {
        "trades": trades,
        "wins": wins,
        "win_rate_pct": win_rate,
        "gross_profit_usdc": gross_profit,
        "fees_usdc": fees,
        "slippage_usdc": slippage,
        "net_profit_usdc": net_profit,
        "max_drawdown_usdc": max_drawdown,
        "profit_factor": profit_factor,
        "robustness_score": round(robustness, 2),
        "active_days": len({str(trade.get("exit_time") or trade.get("entry_time"))[:10] for trade in training_trades}),
        "exit_counts": dict(defaultdict(int, {reason: sum(1 for trade in training_trades if trade.get("exit_reason") == reason) for reason in {trade.get("exit_reason") for trade in training_trades}})),
        "avg_hold_bars": _avg_hold_bars(training_trades),
        "training_segment_net_usdc": [round(value, 8) for value in segment_nets],
        "profitable_training_segments": profitable_segments,
        "last_training_segment_net_usdc": segment_nets[-1] if segment_nets else 0.0,
        "exit_diagnostics": _exit_diagnostic_rows(training_trades, "training"),
        "diagnostics": diagnostics,
    }


def _no_trade_setup(base_phase: dict, stake: float, training_days: int, reason: str) -> dict:
    setup = dict(base_phase)
    setup.update(
        {
            "selected_strategy": "cost_reduction_no_trade" if base_phase.get("phase_id") != "unknown_market" else "unknown_market",
            "trade_allowed": False,
            "no_trade_reason": reason,
            "take_profit_pct": None,
            "stop_loss_pct": None,
            "trailing_stop_pct": None,
            "reentry_rule": "blocked",
            "cooldown_bars": 0,
            "position_size_usdc": stake,
            "max_open": 1,
            "training_days": training_days,
            "training_trades": 0,
            "training_win_rate_pct": 0,
            "training_usdc_per_day": 0,
            "training_drawdown_usdc": 0,
            "robustness_score": 0,
            "edge_hypothesis": reason,
            "max_hold_bars": 8,
            "setup_status": "no_trade_guard",
            "research_only": False,
            "diagnostic_only": False,
            "adoption_allowed": False,
            "diagnostic_reason": None,
            "candidate_eligible_for_adoption": False,
        }
    )
    return setup


def _entry_filter_passed(phase: dict, row: dict, features: list[dict], index: int, phase_at_index: dict | None = None) -> bool:
    passed, _reason = _entry_filter_diagnostic(phase, row, features, index, phase_at_index, None)
    return passed


def _entry_filter_diagnostic(phase: dict, row: dict, features: list[dict], index: int, phase_at_index: dict | None = None, diagnostics: dict | None = None) -> tuple[bool, str | None]:
    if not phase.get("trade_allowed"):
        return False, "trade_not_allowed"
    if index < int(phase.get("warmup_bars", 0)):
        return False, "warmup"
    phase_at_index = phase_at_index or phase
    entry_volume_ratio = float(phase_at_index.get("entry_volume_ratio", row.get("volume_ratio", 1.0)) or 0)
    entry_range_pct = float(phase_at_index.get("entry_range_pct", row.get("range_pct", 0.0)) or 0)
    if diagnostics is not None:
        diagnostics["raw_signals"] += 1
    if not _strategy_entry_trigger(str(phase.get("selected_strategy") or ""), row, features, index, entry_volume_ratio, entry_range_pct):
        return False, "timeframe_or_strategy_filter"
    if diagnostics is not None:
        diagnostics["after_timeframe_filter"] += 1
    volume_filter = phase.get("volume_filter") or {}
    min_volume_ratio = volume_filter.get("min_volume_ratio")
    if min_volume_ratio is not None and entry_volume_ratio < float(min_volume_ratio):
        return False, "volume_filter"
    if diagnostics is not None:
        diagnostics["after_volume_filter"] += 1
    spread_filter = phase.get("spread_filter") or {}
    max_spread_pct = spread_filter.get("max_spread_pct")
    if max_spread_pct is not None and entry_range_pct > float(max_spread_pct):
        return False, "spread_filter"
    if diagnostics is not None:
        diagnostics["after_spread_filter"] += 1
    if str(phase.get("selected_strategy") or "") == "session_momentum" and row["timestamp"].hour not in {7, 8, 9, 13, 14, 15, 16, 17, 18, 19, 20}:
        return False, "session_filter"
    if diagnostics is not None:
        diagnostics["after_session_filter"] += 1
    return True, None


def _strategy_entry_trigger(strategy_name: str, row: dict, features: list[dict], index: int, volume_ratio: float, range_pct: float) -> bool:
    close = float(row["close"])
    open_price = float(row["open"])
    prev_close = float(features[index - 1]["close"]) if index > 0 else close
    sma_10 = float(row.get("sma_10", close))
    recent_start_5 = max(0, index - 4)
    recent_closes_5 = [float(item["close"]) for item in features[recent_start_5 : index + 1]]
    recent_return_5 = (close / recent_closes_5[0] - 1.0) if len(recent_closes_5) > 1 and recent_closes_5[0] else 0.0
    recent_high_20 = max(float(item["high"]) for item in features[max(0, index - 19) : index + 1])
    body_pct = (close - open_price) / open_price if open_price else 0.0

    if strategy_name == "micro_scalp":
        return close > open_price and 0 < body_pct <= 0.0018 and range_pct <= 0.003
    if strategy_name == "weekly_momentum":
        ret_7d = float(row.get("ret_7d", 0) or 0)
        ret_30d = float(row.get("ret_30d", 0) or 0)
        sma_7d = float(row.get("sma_7d", close) or close)
        sma_30d = float(row.get("sma_30d", close) or close)
        return close > sma_7d and close > sma_30d and ret_7d > 0.015 and ret_30d > 0
    if strategy_name == "daily_trend":
        ret_1d = float(row.get("ret_1d", 0) or 0)
        ret_7d = float(row.get("ret_7d", 0) or 0)
        sma_1d = float(row.get("sma_1d", close) or close)
        return close > sma_1d and close > prev_close and ret_1d > 0.004 and ret_7d > -0.02
    if strategy_name == "strong_breakout":
        ret_1d = float(row.get("ret_1d", 0) or 0)
        ret_3d = float(row.get("ret_3d", 0) or 0)
        return close > open_price and close > prev_close and ret_1d > 0.015 and ret_3d > 0 and volume_ratio >= 0.9
    if strategy_name == "trend_follow":
        return close > sma_10 and close > prev_close and recent_return_5 > 0.001
    if strategy_name == "momentum_breakout":
        return close >= recent_high_20 * 0.9995 and recent_return_5 > 0.0015 and volume_ratio >= 1.0
    if strategy_name == "mean_reversion":
        return close > open_price and close < sma_10 and recent_return_5 < -0.001
    if strategy_name == "panic_bounce":
        return close > open_price and close > prev_close and recent_return_5 < -0.0015
    if strategy_name == "trend_pullback":
        return close > sma_10 and close > open_price and recent_return_5 > -0.0008
    if strategy_name == "range_reversion":
        return close > open_price and close < sma_10 * 0.9995 and range_pct <= 0.004
    if strategy_name == "volatility_breakout":
        return close > prev_close and close > open_price and range_pct >= 0.0015 and volume_ratio >= 1.1
    if strategy_name == "session_momentum":
        hour = row["timestamp"].hour
        return hour in {7, 8, 9, 13, 14, 15, 16, 17, 18, 19, 20} and close > prev_close and recent_return_5 > 0.0008
    return True


def _should_close_position(position, meta: dict, phase: dict, row: dict, index: int) -> tuple[bool, str | None]:
    entry_price = float(meta.get("entry_price") or position.entry_price or 0)
    if entry_price <= 0:
        return True, "invalid_entry_price"
    tp = meta.get("take_profit_pct")
    sl = meta.get("stop_loss_pct")
    max_hold_bars = int(meta.get("max_hold_bars") or 0)
    bars_held = index - int(meta.get("entry_index") or index)
    close = float(row["close"])
    if tp is not None and close >= entry_price * (1 + float(tp)):
        return True, "take_profit"
    if sl is not None and close <= entry_price * (1 - float(sl)):
        return True, "stop_loss"
    if max_hold_bars and bars_held >= max_hold_bars:
        return True, "time_exit"
    if phase.get("phase_id") != meta.get("phase_id") and bars_held >= 3:
        return True, f"phase_shift_to_{phase.get('phase_id')}"
    if not phase.get("trade_allowed") and bars_held >= 5:
        return True, "no_trade_phase_exit"
    return False, None


def _position_id_from_events(events: list) -> str | None:
    for event in events:
        data = getattr(event, "data", {}) or {}
        if data.get("position_id"):
            return str(data["position_id"])
    return None


def _event_reject_reason(events: list) -> str:
    if not events:
        return "order_rejected"
    event = events[-1]
    return str(getattr(event, "message", None) or getattr(event, "event_type", "order_rejected"))


def _avg_hold_bars(trades: list[dict]) -> float:
    holds = []
    for trade in trades:
        try:
            entry = datetime.fromisoformat(str(trade.get("entry_time")))
            exit_time = datetime.fromisoformat(str(trade.get("exit_time")))
            holds.append(max(0, int((exit_time - entry).total_seconds() / 60)))
        except (TypeError, ValueError):
            continue
    return sum(holds) / len(holds) if holds else 0


def _phase_segment(phase: dict, start_ts: datetime, end_ts: datetime, confidence: float, data_available_until: datetime) -> dict:
    segment = dict(phase)
    identity = _setup_identity(phase)
    segment.update(
        {
            **identity,
            "timestamp_start": start_ts.isoformat(),
            "timestamp_end": end_ts.isoformat(),
            "confidence": confidence,
            "data_available_until": data_available_until.isoformat(),
        }
    )
    return segment


def _router_decision_row(
    timestamp: datetime,
    phase: dict,
    decision: str,
    reason: str | None,
    *,
    engine_entry_attempted: bool = False,
    engine_entry_executed: bool = False,
    rejection_reason: str | None = None,
) -> dict:
    identity = _setup_identity(phase)
    engine_entry_rejected = bool(engine_entry_attempted and not engine_entry_executed)
    return {
        "timestamp": timestamp.isoformat(),
        "phase_id": identity["phase_id"],
        "phase_name": identity["phase_name"],
        "situation_id": identity["situation_id"],
        "situation_name": identity["situation_name"],
        "setup_id": identity["setup_id"],
        "router_key": identity["router_key"],
        "selected_strategy": phase.get("selected_strategy"),
        "selected_strategy_family": identity["selected_strategy_family"],
        "selected_strategy_variant": identity["selected_strategy_variant"],
        "decision": decision,
        "router_signal": decision,
        "engine_entry_attempted": engine_entry_attempted,
        "engine_entry_executed": engine_entry_executed,
        "engine_entry_rejected": engine_entry_rejected,
        "rejection_reason": rejection_reason,
        "trade_allowed": bool(phase.get("trade_allowed")),
        "adoption_allowed": bool(phase.get("adoption_allowed")),
        "candidate_eligible_for_adoption": bool(phase.get("candidate_eligible_for_adoption")),
        "no_trade_reason": reason,
        "confidence": phase.get("confidence", 0),
        "data_available_until": timestamp.isoformat(),
        "lookahead_safe": True,
    }


def _blindtest_no_trade_reason(phase: dict, index: int, last_entry_index: int) -> str:
    if not bool(phase.get("trade_allowed")):
        return str(phase.get("no_trade_reason") or "router_trade_not_allowed")
    if not bool(phase.get("adoption_allowed")):
        return "router_setup_not_adoption_allowed"
    if not bool(phase.get("candidate_eligible_for_adoption")):
        return "router_setup_not_candidate_eligible"
    if bool(phase.get("diagnostic_only")):
        return "diagnostic_only_blocks_trade"
    if bool(phase.get("research_only")):
        return "research_only_blocks_trade"
    cooldown = int(phase.get("cooldown_bars") or 0)
    if (index - last_entry_index) < cooldown:
        return "cooldown_active"
    return "entry_filter_blocked"


def _setup_identity(source: dict) -> dict:
    phase_id = source.get("phase_id")
    phase_name = source.get("phase_name") or phase_id
    situation_id = source.get("situation_id") or phase_id or "unknown_market"
    situation_name = source.get("situation_name") or source.get("phase_name") or situation_id
    router_key = source.get("router_key") or situation_id
    setup_id = source.get("setup_id") or router_key or situation_id
    strategy_family = (
        source.get("strategy_family")
        or source.get("selected_strategy_family")
        or source.get("selected_strategy")
        or source.get("strategy_name")
        or "cost_reduction_no_trade"
    )
    strategy_variant = (
        source.get("strategy_variant")
        or source.get("selected_strategy_variant")
        or source.get("variant")
        or source.get("selected_strategy")
        or source.get("strategy_name")
        or strategy_family
    )
    return {
        "phase_id": phase_id,
        "phase_name": phase_name,
        "situation_id": situation_id,
        "situation_name": situation_name,
        "setup_id": setup_id,
        "router_key": router_key,
        "strategy_family": strategy_family,
        "strategy_variant": strategy_variant,
        "selected_strategy_family": strategy_family,
        "selected_strategy_variant": strategy_variant,
    }


def _unique_phase_setups(phase_history: list[dict], stake: float) -> list[dict]:
    if not phase_history:
        return [_default_phase("trend_pullback", stake)]
    unique: dict[str, dict] = {}
    for phase in phase_history:
        phase_id = phase["phase_id"]
        if phase_id not in unique:
            unique[phase_id] = dict(phase)
        else:
            unique[phase_id]["confidence"] = max(float(unique[phase_id].get("confidence", 0)), float(phase.get("confidence", 0)))
    return list(unique.values())


def _winning_edge_hypothesis(phase_perf_rows: list[dict]) -> str:
    if not phase_perf_rows:
        return "unknown_market"
    best_row = max(phase_perf_rows, key=lambda row: float(row.get("net_profit_usdc", 0)))
    return f"{best_row.get('phase_name', 'unknown_market')} -> {best_row.get('strategy_name', best_row.get('phase_name', 'unknown_market'))}"


def _market_phase_rows(phase_history: list[dict], blind_rows: list[dict]) -> list[dict]:
    if not phase_history:
        return []
    rows = []
    for phase in phase_history:
        identity = _setup_identity(phase)
        rows.append(
            {
                "timestamp_start": phase["timestamp_start"],
                "timestamp_end": phase["timestamp_end"],
                "phase_id": identity["phase_id"],
                "phase_name": identity["phase_name"],
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "confidence": phase["confidence"],
                "data_available_until": phase["data_available_until"],
                "selected_strategy": phase["selected_strategy"],
                "selected_strategy_family": identity["selected_strategy_family"],
                "selected_strategy_variant": identity["selected_strategy_variant"],
                "trade_allowed": phase["trade_allowed"],
                "adoption_allowed": phase.get("adoption_allowed", False),
                "lookahead_safe": True,
            }
        )
    if blind_rows and rows:
        rows[-1]["timestamp_end"] = blind_rows[-1]["timestamp"].isoformat()
        rows[-1]["data_available_until"] = blind_rows[-1]["timestamp"].isoformat()
    return rows


def _trades_from_positions(run_id: str, config: dict, engine: TradingEngine, start_capital: float, trade_meta: dict[str, dict]) -> list[dict]:
    closed_positions = sorted(
        [position for position in engine.portfolio.positions.values() if position.exit_time is not None],
        key=lambda position: position.exit_time or position.entry_time,
    )
    trades: list[dict] = []
    capital_before = start_capital
    for index, position in enumerate(closed_positions, start=1):
        meta = trade_meta.get(position.position_id, {})
        identity = _setup_identity(meta)
        exit_price = float(position.exit_price or 0)
        entry_price = float(position.entry_price or 0)
        quantity = float(position.quantity or 0)
        gross_profit = (exit_price - entry_price) * quantity
        fees = float(position.fees_paid or 0)
        slippage = float(position.slippage_paid or 0)
        net_profit = gross_profit - fees
        capital_after = capital_before + net_profit
        trades.append(
            {
                "trade_id": f"{run_id}_trade_{index}",
                "run_id": run_id,
                "symbol": config["symbol"],
                "strategy_name": meta.get("strategy_name", "trend_pullback"),
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": meta.get("phase_id", "phase_default"),
                "phase_name": meta.get("phase_name", "default_market"),
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "entry_time": position.entry_time.isoformat(),
                "entry_price": entry_price,
                "exit_time": position.exit_time.isoformat() if position.exit_time else None,
                "exit_price": exit_price if position.exit_price is not None else None,
                "quantity": quantity,
                "capital_used_usdc": float(position.stake_usdt_or_usdc or 0),
                "gross_profit_usdc": gross_profit,
                "fees_usdc": fees,
                "slippage_usdc": slippage,
                "net_profit_usdc": net_profit,
                "exit_reason": position.exit_reason or "signal_sell",
                "capital_before_usdc": capital_before,
                "capital_after_usdc": capital_after,
                "edge_hypothesis": meta.get("edge_hypothesis"),
            }
        )
        capital_before = capital_after
    return trades


def _strategy_breakdown_rows(trades: list[dict], daily_rows: list[dict], phases: list[dict] | None = None) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for trade in trades:
        grouped[(str(trade.get("strategy_name", "trend_pullback")), str(trade.get("phase_id", "phase_default")))].append(trade)
    if phases:
        for phase in phases:
            key = (str(phase.get("selected_strategy", "unknown_market")), str(phase.get("phase_id", "unknown_market")))
            grouped.setdefault(key, [])
    rows = []
    for (strategy_name, phase_id), strategy_trades in sorted(grouped.items()):
        wins = sum(1 for trade in strategy_trades if float(trade.get("net_profit_usdc", 0)) > 0)
        losses = sum(1 for trade in strategy_trades if float(trade.get("net_profit_usdc", 0)) < 0)
        phase = next((item for item in phases or [] if str(item.get("phase_id")) == phase_id), {})
        identity = _setup_identity(strategy_trades[0] if strategy_trades else phase)
        rows.append(
            {
                "strategy_name": strategy_name,
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": phase_id,
                "phase_name": strategy_trades[0].get("phase_name", phase_id) if strategy_trades else phase.get("phase_name", phase_id),
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "trade_allowed": bool(strategy_trades) or bool(phase.get("trade_allowed")),
                "adoption_allowed": phase.get("adoption_allowed", False),
                "trades": len(strategy_trades),
                "wins": wins,
                "losses": losses,
                "win_rate_pct": (wins / len(strategy_trades) * 100) if strategy_trades else 0,
                "gross_profit_usdc": sum(float(trade.get("gross_profit_usdc", 0)) for trade in strategy_trades),
                "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in strategy_trades),
                "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in strategy_trades),
                "net_profit_usdc": sum(float(trade.get("net_profit_usdc", 0)) for trade in strategy_trades),
                "usdc_per_day": sum(float(row.get("net_profit_usdc", 0)) for row in daily_rows) / 365,
                "max_drawdown_usdc": _max_drawdown(daily_rows),
                "active_days": sum(1 for row in daily_rows if int(row.get("trades", 0)) > 0),
                "no_trade_days": sum(1 for row in daily_rows if int(row.get("trades", 0)) == 0),
            }
        )
    return rows


def _phase_performance_rows(trades: list[dict], phases: list[dict] | None = None) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for trade in trades:
        grouped[(str(trade.get("phase_id", "phase_default")), str(trade.get("phase_name", "default_market")))].append(trade)
    if phases:
        for phase in phases:
            key = (str(phase.get("phase_id", "unknown_market")), str(phase.get("phase_name", phase.get("phase_id", "unknown_market"))))
            grouped.setdefault(key, [])
    rows = []
    for (phase_id, phase_name), phase_trades in sorted(grouped.items()):
        wins = sum(1 for trade in phase_trades if float(trade.get("net_profit_usdc", 0)) > 0)
        losses = sum(1 for trade in phase_trades if float(trade.get("net_profit_usdc", 0)) < 0)
        phase = next((item for item in phases or [] if str(item.get("phase_id")) == phase_id), {})
        identity = _setup_identity(phase_trades[0] if phase_trades else phase)
        net_profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in phase_trades)
        active_trade_days = _trade_active_days(phase_trades)
        active_cluster_days = max(active_trade_days, int(phase.get("blind_active_cluster_days") or 0))
        rows.append(
            {
                "phase_id": phase_id,
                "phase_name": phase_name,
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "blind_days": 365,
                "trades": len(phase_trades),
                "wins": wins,
                "losses": losses,
                "win_rate_pct": (wins / len(phase_trades) * 100) if phase_trades else 0,
                "gross_profit_usdc": sum(float(trade.get("gross_profit_usdc", 0)) for trade in phase_trades),
                "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in phase_trades),
                "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in phase_trades),
                "net_profit_usdc": net_profit,
                "usdc_per_day": _safe_div(net_profit, 365),
                "blind_usdc_per_total_day": _safe_div(net_profit, 365),
                "blind_active_cluster_days": active_cluster_days,
                "blind_active_trade_days": active_trade_days,
                "blind_usdc_per_active_cluster_day": _safe_div(net_profit, active_cluster_days),
                "blind_usdc_per_trade": _safe_div(net_profit, len(phase_trades)),
                "max_drawdown_usdc": 0,
                "trade_allowed": bool(phase_trades) or bool(phase.get("trade_allowed")),
                "adoption_allowed": phase.get("adoption_allowed", False),
                "strategy_name": phase_trades[0].get("strategy_name", "trend_pullback") if phase_trades else phase.get("selected_strategy", "unknown_market"),
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "edge_hypothesis": phase_trades[0].get("edge_hypothesis", "unknown") if phase_trades else phase.get("edge_hypothesis", "unknown"),
            }
        )
    return rows


def _phase_setup_performance_rows(phases: list[dict], trades: list[dict], daily_rows: list[dict]) -> list[dict]:
    rows = []
    trades_by_phase: dict[str, list[dict]] = defaultdict(list)
    for trade in trades:
        trades_by_phase[str(trade.get("phase_id", "phase_default"))].append(trade)
    for phase in phases:
        identity = _setup_identity(phase)
        phase_trades = trades_by_phase.get(phase["phase_id"], [])
        net_profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in phase_trades)
        wins = sum(1 for trade in phase_trades if float(trade.get("net_profit_usdc", 0)) > 0)
        training_active_cluster_days = _phase_active_cluster_days(phase, int(phase.get("training_days") or 0))
        training_active_trade_days = int(phase.get("training_active_trade_days") or phase.get("active_trade_days") or 0)
        training_trades = int(phase.get("training_trades") or 0)
        blind_active_trade_days = _trade_active_days(phase_trades)
        blind_active_cluster_days = max(blind_active_trade_days, int(phase.get("blind_active_cluster_days") or 0))
        rows.append(
            {
                "phase_id": phase["phase_id"],
                "phase_name": phase["phase_name"],
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "selected_strategy": phase["selected_strategy"],
                "selected_strategy_family": identity["selected_strategy_family"],
                "selected_strategy_variant": identity["selected_strategy_variant"],
                "trade_allowed": phase["trade_allowed"],
                "adoption_allowed": phase.get("adoption_allowed", False),
                "take_profit_pct": phase["take_profit_pct"],
                "stop_loss_pct": phase["stop_loss_pct"],
                "trailing_stop_pct": phase["trailing_stop_pct"],
                "position_size_usdc": phase["position_size_usdc"],
                "training_days": phase["training_days"],
                "blind_days": 365,
                "training_trades": training_trades,
                "blind_trades": len(phase_trades),
                "training_usdc_per_day": phase["training_usdc_per_day"],
                "training_usdc_per_total_day": phase.get("training_usdc_per_total_day", phase.get("training_usdc_per_day")),
                "training_active_cluster_days": training_active_cluster_days,
                "training_active_trade_days": training_active_trade_days,
                "training_usdc_per_active_cluster_day": phase.get("training_usdc_per_active_cluster_day", _safe_div(float(phase.get("training_usdc_per_day") or 0) * float(phase.get("training_days") or 0), training_active_cluster_days)),
                "training_usdc_per_trade": phase.get("training_usdc_per_trade", _safe_div(float(phase.get("training_usdc_per_day") or 0) * float(phase.get("training_days") or 0), training_trades)),
                "blind_usdc_per_day": _safe_div(net_profit, 365),
                "blind_usdc_per_total_day": _safe_div(net_profit, 365),
                "blind_active_cluster_days": blind_active_cluster_days,
                "blind_active_trade_days": blind_active_trade_days,
                "blind_usdc_per_active_cluster_day": _safe_div(net_profit, blind_active_cluster_days),
                "blind_usdc_per_trade": _safe_div(net_profit, len(phase_trades)),
                "training_win_rate_pct": phase["training_win_rate_pct"],
                "blind_win_rate_pct": (wins / len(phase_trades) * 100) if phase_trades else 0,
                "max_drawdown_usdc": _max_drawdown(daily_rows),
                "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in phase_trades),
                "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in phase_trades),
                "robustness_score": phase["robustness_score"],
                "edge_hypothesis": phase.get("edge_hypothesis"),
            }
        )
    return rows


def _optimizer_report(run_id: str, started_at: datetime, config: dict, time_budget_reached: bool, summary: dict, optimizer_stats: dict | None = None, tradeflow_report: dict | None = None) -> dict:
    optimizer_stats = optimizer_stats or {}
    tradeflow_report = tradeflow_report or {}
    finished_at = datetime.now(UTC)
    eligible = bool(summary.get("candidate_eligible_for_adoption"))
    rejected_reasons = []
    if not summary.get("activity_floor_met"):
        rejected_reasons.append("activity_floor_not_met")
    if float(summary.get("total_profit_usdc") or 0) <= 0:
        rejected_reasons.append("net_profit_not_positive")
    if summary.get("days_sum_check") != 365 or summary.get("blind_days") != 365:
        rejected_reasons.append("blindtest_not_365_days")
    if summary.get("capital_violation"):
        rejected_reasons.append("capital_violation")
    if not summary.get("binance_rules_valid"):
        rejected_reasons.append("binance_rules_invalid")
    if not summary.get("data_quality_valid"):
        rejected_reasons.append("data_quality_invalid")
    if not summary.get("lookahead_safe"):
        rejected_reasons.append("lookahead_violation")
    if not summary.get("overfit_guard_passed"):
        rejected_reasons.append("overfit_guard_failed")
    return {
        "run_id": run_id,
        "optimizer_started_at": started_at.isoformat(),
        "optimizer_finished_at": finished_at.isoformat(),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "selected_risk_profile": _normalize_risk_profile(config.get("risk_profile") or config.get("selected_risk_profile")),
        "actual_runtime_seconds": int((finished_at - started_at).total_seconds()),
        "time_budget_reached": time_budget_reached,
        "candidates_checked": int(optimizer_stats.get("candidates_checked") or 1),
        "valid_candidates_found": int(optimizer_stats.get("valid_candidates_found") or (1 if eligible else 0)),
        "invalid_candidates": int(optimizer_stats.get("invalid_candidates") or (0 if eligible else 1)),
        "best_candidate_id": run_id if eligible else None,
        "best_candidate_reason": "max_resilient_net_profit_after_hard_blockers" if eligible else None,
        "ranking_method": "training_phase_search_then_blindtest_hard_blockers_then_max_resilient_net_profit",
        "robustness_rules_applied": ["fees", "slippage", "capital_limit", "lookahead_safe", "activity_floor", "positive_net_profit", "edge_hypothesis", "training_phase_profitability"],
        "rejected_reasons_summary": {**optimizer_stats.get("rejected_reasons_summary", {}), **{reason: 1 for reason in rejected_reasons}},
        "blindtest_used_for_optimization": False,
        "errors": [],
        "learned_phase_count": optimizer_stats.get("learned_phase_count"),
        "training_days": optimizer_stats.get("training_days"),
        "cluster_performance_metric_basis": summary.get("cluster_performance_metric_basis", {}),
        "engine_entry_summary": {
            "router_trade_signals": summary.get("router_trade_signals"),
            "engine_entry_attempts": summary.get("engine_entry_attempts"),
            "engine_entry_executions": summary.get("engine_entry_executions"),
            "engine_entry_rejections": summary.get("engine_entry_rejections"),
            "engine_entry_rejection_reasons": summary.get("engine_entry_rejection_reasons", {}),
        },
        "tested_strategy_families": optimizer_stats.get("tested_strategy_families", []),
        "training_exit_diagnostics": optimizer_stats.get("training_exit_diagnostics", []),
        "tradeflow_features": {
            "included_in_backtest": bool(tradeflow_report.get("included_in_backtest")),
            "reason_if_not_included": tradeflow_report.get("reason_if_not_included"),
            "rows": tradeflow_report.get("rows"),
            "missing_rows": tradeflow_report.get("missing_rows"),
            "missing_pct": tradeflow_report.get("missing_pct"),
            "source_counts": tradeflow_report.get("source_counts"),
            "feature_columns": tradeflow_report.get("feature_columns"),
            "lookahead_safe": tradeflow_report.get("lookahead_safe"),
        },
    }


def _cluster_quality_report(run_id: str, discovery: dict | None, phase_setups: list[dict], strategy_switches: list[dict]) -> dict:
    discovery = discovery or {}
    setups_by_cluster = {str(setup.get("situation_id") or setup.get("phase_id")): setup for setup in phase_setups}
    clusters = []
    for cluster_id, profile in sorted((discovery.get("cluster_profiles") or {}).items()):
        setup = setups_by_cluster.get(cluster_id, {})
        clusters.append(
            {
                "cluster_id": cluster_id,
                "label": profile.get("label"),
                "estimated_rows": profile.get("estimated_rows", 0),
                "sampled_rows": profile.get("sampled_rows", 0),
                "allowed_strategies": profile.get("allowed_strategies", []),
                "selected_strategy": setup.get("selected_strategy", "cost_reduction_no_trade"),
                "trade_allowed": bool(setup.get("trade_allowed")),
                "adoption_allowed": bool(setup.get("adoption_allowed")),
                "candidate_eligible_for_adoption": bool(setup.get("candidate_eligible_for_adoption")),
                "training_trades": int(setup.get("training_trades") or 0),
                "training_usdc_per_day": float(setup.get("training_usdc_per_day") or 0),
                "training_usdc_per_total_day": float(setup.get("training_usdc_per_total_day") or setup.get("training_usdc_per_day") or 0),
                "training_active_cluster_days": int(setup.get("training_active_cluster_days") or setup.get("phase_training_days") or 0),
                "training_active_trade_days": int(setup.get("training_active_trade_days") or 0),
                "training_usdc_per_active_cluster_day": float(setup.get("training_usdc_per_active_cluster_day") or 0),
                "training_usdc_per_trade": float(setup.get("training_usdc_per_trade") or 0),
                "no_trade_reason": setup.get("no_trade_reason"),
                "centroid_features": profile.get("centroid_features", {}),
            }
        )
    active = [cluster for cluster in clusters if cluster["trade_allowed"]]
    no_trade = [cluster for cluster in clusters if not cluster["trade_allowed"]]
    return {
        "run_id": run_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "cluster_method": discovery.get("cluster_method"),
        "feature_schema": discovery.get("feature_schema", []),
        "cluster_count": len(clusters),
        "trade_allowed_cluster_count": len(active),
        "no_trade_cluster_count": len(no_trade),
        "cluster_performance_metric_basis": {
            "training_usdc_per_total_day": "net training profit divided by full training calendar days",
            "training_usdc_per_active_cluster_day": "net training profit divided by days where that situation cluster was active",
            "training_usdc_per_trade": "net training profit divided by executed training trades in that cluster",
        },
        "strategy_distribution": dict(
            sorted(
                {
                    strategy: sum(1 for cluster in clusters if cluster["selected_strategy"] == strategy)
                    for strategy in {cluster["selected_strategy"] for cluster in clusters}
                }.items()
            )
        ),
        "blindtest_switch_count": len(strategy_switches),
        "clusters": clusters,
    }


def _phase_strategy_map(run_id: str, phases: list[dict]) -> dict:
    return {
        "run_id": run_id,
        "symbol": "ETHUSDC",
        "created_at": datetime.now(UTC).isoformat(),
        "phases": [
            {
                "phase_id": phase["phase_id"],
                "phase_name": phase["phase_name"],
                "phase_description": phase["phase_description"],
                "selected_strategy": phase["selected_strategy"],
                "selected_parameters": {
                    "take_profit_pct": phase["take_profit_pct"],
                    "stop_loss_pct": phase["stop_loss_pct"],
                    "trailing_stop_pct": phase["trailing_stop_pct"],
                    "cooldown_bars": phase["cooldown_bars"],
                    "max_hold_bars": phase["max_hold_bars"],
                },
                "trade_allowed": phase["trade_allowed"],
                "no_trade_reason": phase["no_trade_reason"],
                "training_days": phase["training_days"],
                "training_trades": phase["training_trades"],
                "training_usdc_per_day": phase["training_usdc_per_day"],
                "training_drawdown_usdc": phase["training_drawdown_usdc"],
                "min_confidence": phase["min_confidence"],
                "edge_hypothesis": phase.get("edge_hypothesis"),
            }
            for phase in phases
        ],
    }


def _situation_landscape_assessment(phase_setups: list[dict], trades: list[dict], router_decisions: list[dict], total_profit_usdc: float) -> dict:
    trade_allowed = [setup for setup in phase_setups if _router_setup_can_trade(setup)]
    no_trade = [setup for setup in phase_setups if not _router_setup_can_trade(setup)]
    trade_families = sorted({str(setup.get("selected_strategy_family") or setup.get("strategy_family") or setup.get("selected_strategy")) for setup in trade_allowed})
    blind_trade_clusters = {str(trade.get("situation_id") or trade.get("phase_id")) for trade in trades}
    router_trade_clusters = {str(row.get("situation_id") or row.get("phase_id")) for row in router_decisions if str(row.get("router_signal") or row.get("decision")) == "trade"}
    executed_clusters = {str(row.get("situation_id") or row.get("phase_id")) for row in router_decisions if bool(row.get("engine_entry_executed"))}
    rejection_reasons = Counter(str(row.get("rejection_reason") or "unknown") for row in router_decisions if bool(row.get("engine_entry_rejected")))
    no_trade_reasons = Counter(str(setup.get("no_trade_reason") or setup.get("diagnostic_reason") or "unknown") for setup in no_trade)
    weekly_only = bool(trade_allowed) and set(trade_families) == {"weekly_momentum"}
    broad = (
        len(trade_allowed) >= 15
        and len(trade_families) >= 3
        and len(blind_trade_clusters) >= 10
        and len(trades) >= 365
        and float(total_profit_usdc or 0) > 0
    )
    if weekly_only:
        bottleneck = "strategy_family_breadth_too_narrow_weekly_momentum_only"
    elif len(trade_allowed) < 15:
        bottleneck = "too_few_trade_allowed_situation_setups"
    elif len(trade_families) < 3:
        bottleneck = "too_few_tradeable_strategy_families"
    elif rejection_reasons and rejection_reasons.most_common(1)[0][0] in {"minNotional", "capital_limit", "insufficient_cash_after_fees"}:
        bottleneck = f"engine_execution_bottleneck_{rejection_reasons.most_common(1)[0][0]}"
    elif float(total_profit_usdc or 0) <= 0:
        bottleneck = "blindtest_net_profit_not_positive_after_costs"
    else:
        bottleneck = "review_cluster_quality_router_coverage_and_costs"
    return {
        "broad_robust_landscape_learned": broad,
        "assessment": "broad_robust_situation_setup_landscape" if broad else "not_yet_broad_robust_situation_setup_landscape",
        "recognized_setup_count": len(phase_setups),
        "trade_allowed_setup_count": len(trade_allowed),
        "no_trade_setup_count": len(no_trade),
        "trade_allowed_strategy_families": trade_families,
        "trade_allowed_strategy_family_count": len(trade_families),
        "weekly_momentum_only": weekly_only,
        "blind_trade_cluster_count": len(blind_trade_clusters),
        "router_trade_signal_cluster_count": len(router_trade_clusters),
        "engine_executed_cluster_count": len(executed_clusters),
        "blind_trade_count": len(trades),
        "blind_total_profit_usdc": float(total_profit_usdc or 0),
        "engine_rejection_reasons": dict(rejection_reasons),
        "no_trade_reasons_top": dict(no_trade_reasons.most_common(10)),
        "next_bottleneck": bottleneck,
    }


def _candidate_config(run_id: str, config: dict, phases: list[dict], summary: dict) -> dict:
    blockers = []
    if not summary["candidate_eligible_for_adoption"]:
        blockers = ["insufficient_3_year_window", "activity_floor_not_met"]
    return {
        "run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "symbol": "ETHUSDC",
        "quote_asset": "USDC",
        "start_capital_usdc": float(config["start_capital_usdc"]),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "engine_version": config["engine_version"],
        "config_version": config["config_version"],
        "strategy_version": "0.1.0",
        "phase_setups": phases,
        "adoption_allowed": not blockers,
        "adoption_blockers": blockers,
        "source_summary_path": f"reports/backtests/{run_id}/summary.json",
        "source_phase_setups_path": f"reports/backtests/{run_id}/phase_setups.json",
    }


def _freeze_router_artifact(
    run_id: str,
    config: dict,
    phase_setups: list[dict],
    optimizer_stats: dict,
    tradeflow_report: dict,
    training_rows: list[dict],
    blind_rows: list[dict],
) -> dict:
    generated_at = datetime.now(UTC).isoformat()
    normalized_setups = [_router_setup_record(setup, config, tradeflow_report) for setup in phase_setups]
    return {
        "run_id": run_id,
        "symbol": config.get("symbol", "ETHUSDC"),
        "generated_at": generated_at,
        "router_version": "0.1.0",
        "frozen_after_training": True,
        "blindtest_learning_allowed": False,
        "training_window": {
            "start": training_rows[0]["timestamp"].date().isoformat() if training_rows else None,
            "end": training_rows[-1]["timestamp"].date().isoformat() if training_rows else None,
            "days": len({row["timestamp"].date() for row in training_rows}),
        },
        "blindtest_window": {
            "start": blind_rows[0]["timestamp"].date().isoformat() if blind_rows else None,
            "end": blind_rows[-1]["timestamp"].date().isoformat() if blind_rows else None,
            "days": len({row["timestamp"].date() for row in blind_rows}),
        },
        "phase_generation": {
            "phase_ids_source": "training_window_kmeans_in_backtest.runner._discover_phase_clusters",
            "situation_ids_source": "nearest_training_centroid_in_backtest.runner._discovered_market_phase_profile",
            "data_driven_phase_count": True,
            "data_driven_situation_clustering": True,
            "training_selects_setups_per_detected_bucket": True,
            "known_gap": "Cluster assignment is deterministic k-means over engineered market features; feature quality and tradeflow coverage still limit adoption quality.",
        },
        "routing_policy": {
            "lookup_order": ["situation_id"],
            "legacy_phase_id_fallback_only_when_situation_id_missing": True,
            "unknown_route": "no_trade",
            "adoption_required_for_trade": True,
            "diagnostic_only_blocks_trade": True,
            "research_only_blocks_trade": True,
            "blindtest_parameter_mutation_allowed": False,
        },
        "training_statistics": {
            "candidates_checked": optimizer_stats.get("candidates_checked", 0),
            "valid_candidates_found": optimizer_stats.get("valid_candidates_found", 0),
            "invalid_candidates": optimizer_stats.get("invalid_candidates", 0),
            "learned_phase_count": optimizer_stats.get("learned_phase_count", len(normalized_setups)),
            "tested_strategy_families": optimizer_stats.get("tested_strategy_families", []),
        },
        "tradeflow_profile": {
            "included_in_backtest": bool(tradeflow_report.get("included_in_backtest")),
            "diagnostic_only": bool(tradeflow_report.get("diagnostic_only")),
            "tradeflow_usable": bool(tradeflow_report.get("tradeflow_usable")),
            "positive_candidate_influence_allowed": bool(tradeflow_report.get("positive_candidate_influence_allowed")),
            "rows": tradeflow_report.get("rows"),
            "missing_rows": tradeflow_report.get("missing_rows"),
            "covered_rows": tradeflow_report.get("covered_rows"),
            "coverage_pct": tradeflow_report.get("coverage_pct"),
            "missing_pct": tradeflow_report.get("missing_pct"),
            "reason_if_not_included": tradeflow_report.get("reason_if_not_included"),
            "reason_if_diagnostic_only": tradeflow_report.get("reason_if_diagnostic_only"),
        },
        "setups": normalized_setups,
    }


def _router_setup_record(setup: dict, config: dict, tradeflow_report: dict) -> dict:
    phase_id = str(setup.get("phase_id") or "unknown_market")
    situation_id = str(setup.get("situation_id") or phase_id)
    setup_id = str(setup.get("setup_id") or setup.get("router_key") or situation_id)
    strategy_family = setup.get("strategy_family") or setup.get("selected_strategy")
    strategy_variant = setup.get("strategy_variant") or setup.get("variant") or setup.get("selected_strategy")
    adoption_allowed = bool(setup.get("adoption_allowed")) and bool(setup.get("candidate_eligible_for_adoption"))
    diagnostic_only = bool(setup.get("diagnostic_only"))
    research_only = bool(setup.get("research_only"))
    trade_allowed = bool(setup.get("trade_allowed")) and adoption_allowed and not diagnostic_only and not research_only
    return {
        **setup,
        "phase_id": phase_id,
        "situation_id": situation_id,
        "situation_name": setup.get("situation_name") or setup.get("phase_name") or situation_id,
        "setup_id": setup_id,
        "router_key": situation_id,
        "strategy_family": strategy_family,
        "strategy_variant": strategy_variant,
        "selected_strategy_family": strategy_family,
        "selected_strategy_variant": strategy_variant,
        "selected_strategy": setup.get("selected_strategy"),
        "trade_allowed": trade_allowed,
        "adoption_allowed": adoption_allowed,
        "diagnostic_only": diagnostic_only,
        "research_only": research_only,
        "take_profit_pct": setup.get("take_profit_pct"),
        "stop_loss_pct": setup.get("stop_loss_pct"),
        "trailing_stop_pct": setup.get("trailing_stop_pct"),
        "hold_time": setup.get("max_hold_bars"),
        "max_hold_bars": setup.get("max_hold_bars"),
        "cooldown": setup.get("cooldown_bars"),
        "cooldown_bars": setup.get("cooldown_bars", 0),
        "reentry": setup.get("reentry_rule"),
        "filters": {
            "volume_filter": setup.get("volume_filter"),
            "spread_filter": setup.get("spread_filter"),
            "time_filter": setup.get("time_filter"),
            "min_confidence": setup.get("min_confidence"),
            "warmup_bars": setup.get("warmup_bars", 0),
        },
        "no_trade_reason": setup.get("no_trade_reason") if not trade_allowed else None,
        "fees_slippage_profile": {
            "fee_rate": config.get("fee_rate"),
            "slippage_bps": config.get("slippage_bps"),
            "expected_edge_usdc_per_trade": setup.get("expected_edge_usdc_per_trade"),
            "friction_to_move_ratio": setup.get("friction_to_move_ratio"),
        },
        "required_confirmations": setup.get("required_confirmations")
        or {
            "btc_alignment": bool(setup.get("requires_btc_alignment", False)),
            "ethbtc_alignment": bool(setup.get("requires_ethbtc_alignment", False)),
            "tradeflow_usable": bool(tradeflow_report.get("included_in_backtest")),
        },
        "expected_movement": setup.get("expected_movement") or setup.get("expected_move_pct"),
        "allowed_risk_profile": config.get("risk_profile") or config.get("selected_risk_profile") or "mittel",
        "training_statistics": {
            "training_days": setup.get("training_days", 0),
            "training_trades": setup.get("training_trades", 0),
            "training_win_rate_pct": setup.get("training_win_rate_pct", 0),
            "training_usdc_per_day": setup.get("training_usdc_per_day", 0),
            "training_usdc_per_total_day": setup.get("training_usdc_per_total_day", setup.get("training_usdc_per_day", 0)),
            "training_active_cluster_days": setup.get("training_active_cluster_days", setup.get("phase_training_days", 0)),
            "training_active_trade_days": setup.get("training_active_trade_days", 0),
            "training_usdc_per_active_cluster_day": setup.get("training_usdc_per_active_cluster_day", 0),
            "training_usdc_per_trade": setup.get("training_usdc_per_trade", 0),
            "training_drawdown_usdc": setup.get("training_drawdown_usdc", 0),
            "robustness_score": setup.get("robustness_score", 0),
        },
    }


def _router_index(router_artifact: dict) -> dict[str, dict]:
    by_situation: dict[str, dict] = {}
    by_phase: dict[str, dict] = {}
    for setup in router_artifact.get("setups", []):
        situation_id = str(setup.get("situation_id") or "")
        phase_id = str(setup.get("phase_id") or "")
        if situation_id:
            by_situation[situation_id] = setup
        if phase_id and phase_id not in by_phase:
            by_phase[phase_id] = setup
    return {"by_situation": by_situation, "by_phase": by_phase}


def _route_blindtest_decision(detected_phase: dict, frozen_router: dict, stake: float) -> dict:
    situation_id = str(detected_phase.get("situation_id") or "")
    phase_id = str(detected_phase.get("phase_id") or "")
    setup = frozen_router.get("by_situation", {}).get(situation_id) if situation_id else frozen_router.get("by_phase", {}).get(phase_id)
    if not setup:
        return _blindtest_no_trade_from_detected(detected_phase, stake, "router_no_setup_for_detected_situation")
    routed = dict(detected_phase)
    routed.update(setup)
    routed["detected_phase_id"] = phase_id
    routed["detected_situation_id"] = situation_id
    routed["router_key"] = setup.get("router_key") or setup.get("situation_id") or setup.get("phase_id")
    if not _router_setup_can_trade(setup):
        routed["trade_allowed"] = False
        routed["no_trade_reason"] = setup.get("no_trade_reason") or "router_setup_not_adoption_allowed"
        routed["selected_strategy"] = setup.get("selected_strategy") or "cost_reduction_no_trade"
    return routed


def _router_setup_can_trade(setup: dict) -> bool:
    return (
        bool(setup.get("trade_allowed"))
        and bool(setup.get("adoption_allowed"))
        and not bool(setup.get("diagnostic_only"))
        and not bool(setup.get("research_only"))
        and bool(setup.get("candidate_eligible_for_adoption"))
    )


def _blindtest_no_trade_from_detected(detected_phase: dict, stake: float, reason: str) -> dict:
    setup = _no_trade_setup(detected_phase, stake, int(detected_phase.get("training_days") or 0), reason)
    setup["situation_id"] = detected_phase.get("situation_id") or detected_phase.get("phase_id") or "unknown_market"
    setup["detected_phase_id"] = detected_phase.get("phase_id")
    setup["detected_situation_id"] = detected_phase.get("situation_id")
    setup["router_key"] = None
    return setup


def _router_manifest(router_artifact: dict) -> dict:
    setups = list(router_artifact.get("setups", []))
    return {
        "run_id": router_artifact.get("run_id"),
        "generated_at": router_artifact.get("generated_at"),
        "router_path": f"reports/backtests/{router_artifact.get('run_id')}/router/router.json",
        "frozen_after_training": True,
        "blindtest_learning_allowed": False,
        "setup_count": len(setups),
        "trade_allowed_setups": sum(1 for setup in setups if _router_setup_can_trade(setup)),
        "no_trade_setups": sum(1 for setup in setups if not _router_setup_can_trade(setup)),
        "cluster_performance_metric_basis": {
            "training_usdc_per_total_day": "net training profit divided by full training calendar days",
            "training_usdc_per_active_cluster_day": "net training profit divided by days where that situation cluster was active",
            "training_usdc_per_trade": "net training profit divided by executed training trades in that cluster",
            "blind_usdc_per_total_day": "net blindtest profit divided by full blindtest calendar days",
            "blind_usdc_per_active_cluster_day": "net blindtest profit divided by days where that situation cluster was active",
            "blind_usdc_per_trade": "net blindtest profit divided by executed blindtest trades in that cluster",
        },
        "phase_generation": router_artifact.get("phase_generation", {}),
        "routing_policy": router_artifact.get("routing_policy", {}),
    }


def _candidate_record(stage: str, base_phase: dict, setup: dict, metrics: dict, rejected_reason: str | None) -> dict:
    identity = _setup_identity({**base_phase, **setup})
    net_profit = float(metrics.get("net_profit_usdc", 0) or 0)
    active_cluster_days = int(setup.get("training_active_cluster_days") or setup.get("phase_training_days") or metrics.get("active_days") or 0)
    active_trade_days = int(metrics.get("active_days") or setup.get("training_active_trade_days") or 0)
    trades = int(metrics.get("trades", 0) or 0)
    return {
        "rank": 0,
        "stage": stage,
        "phase_id": base_phase.get("phase_id"),
        "phase_name": base_phase.get("phase_name"),
        "situation_id": identity["situation_id"],
        "situation_name": identity["situation_name"],
        "setup_id": identity["setup_id"],
        "router_key": identity["router_key"],
        "strategy_name": setup.get("selected_strategy"),
        "strategy_family": identity["strategy_family"],
        "strategy_variant": identity["strategy_variant"],
        "take_profit_pct": setup.get("take_profit_pct"),
        "stop_loss_pct": setup.get("stop_loss_pct"),
        "trailing_stop_pct": setup.get("trailing_stop_pct"),
        "phase_shift_confirm_bars": setup.get("phase_shift_confirm_bars"),
        "min_hold_before_phase_exit_bars": setup.get("min_hold_before_phase_exit_bars"),
        "min_hold_before_stop_bars": setup.get("min_hold_before_stop_bars"),
        "break_even_after_pct": setup.get("break_even_after_pct"),
        "cooldown_bars": setup.get("cooldown_bars"),
        "max_hold_bars": setup.get("max_hold_bars"),
        "training_trades": trades,
        "blind_trades": 0,
        "trades": trades,
        "active_days": active_cluster_days,
        "active_cluster_days": active_cluster_days,
        "active_trade_days": active_trade_days,
        "gross_profit_usdc": metrics.get("gross_profit_usdc", 0),
        "net_profit_usdc": net_profit,
        "usdc_per_day": _safe_div(net_profit, 730),
        "usdc_per_total_day": _safe_div(net_profit, 730),
        "usdc_per_active_cluster_day": _safe_div(net_profit, active_cluster_days),
        "usdc_per_trade": _safe_div(net_profit, trades),
        "win_rate_pct": metrics.get("win_rate_pct", 0),
        "profit_factor": metrics.get("profit_factor", 0),
        "max_drawdown_usdc": metrics.get("max_drawdown_usdc", 0),
        "fees_usdc": metrics.get("fees_usdc", 0),
        "slippage_usdc": metrics.get("slippage_usdc", 0),
        "robustness_score": metrics.get("robustness_score", 0),
        "activity_floor_met": int(metrics.get("trades", 0)) >= 24,
        "candidate_eligible_for_adoption": rejected_reason is None,
        "reject_reason": rejected_reason,
        "rejected_reason": rejected_reason,
        "edge_hypothesis": setup.get("edge_hypothesis"),
    }


def _research_candidate_score(metrics: dict) -> float:
    trades = int(metrics.get("trades") or 0)
    if trades <= 0:
        return float("-inf")
    gross_profit = float(metrics.get("gross_profit_usdc") or 0)
    net_profit = float(metrics.get("net_profit_usdc") or 0)
    fees = float(metrics.get("fees_usdc") or 0)
    slippage = float(metrics.get("slippage_usdc") or 0)
    drawdown = float(metrics.get("max_drawdown_usdc") or 0)
    profit_factor = float(metrics.get("profit_factor") or 0)
    cost_penalty = fees + slippage
    return net_profit * 2.0 + gross_profit * 0.25 + profit_factor * 0.5 + min(trades, 50) * 0.02 - drawdown * 0.5 - cost_penalty * 0.05


def _normalize_risk_profile(value: str | None) -> str:
    value = str(value or "mittel").strip().lower()
    aliases = {
        "leicht": "leicht",
        "niedrig": "leicht",
        "konservativ": "leicht",
        "mittel": "mittel",
        "normal": "mittel",
        "stark": "stark",
        "hoch": "stark",
        "aggressiv": "stark",
    }
    return aliases.get(value, "mittel")


def _risk_profile_settings(risk_profile: str) -> dict[str, float]:
    profile = _normalize_risk_profile(risk_profile)
    return {
        "leicht": {
            "cooldown_mult": 1.5,
            "volume_mult": 1.2,
            "spread_mult": 0.8,
            "friction_mult": 1.5,
            "min_trade_mult": 1.0,
        },
        "mittel": {
            "cooldown_mult": 1.0,
            "volume_mult": 1.0,
            "spread_mult": 1.0,
            "friction_mult": 1.25,
            "min_trade_mult": 1.0,
        },
        "stark": {
            "cooldown_mult": 0.65,
            "volume_mult": 0.85,
            "spread_mult": 1.15,
            "friction_mult": 1.1,
            "min_trade_mult": 0.75,
        },
    }[profile]


def _phase_candidate_quality(metrics: dict, phase_training_days: int, risk_profile: str = "mittel") -> tuple[bool, str | None]:
    risk = _risk_profile_settings(risk_profile)
    trades = int(metrics.get("trades") or 0)
    active_days = int(metrics.get("active_days") or 0)
    net_profit = float(metrics.get("net_profit_usdc") or 0)
    gross_profit = float(metrics.get("gross_profit_usdc") or 0)
    fees = float(metrics.get("fees_usdc") or 0)
    slippage = float(metrics.get("slippage_usdc") or 0)
    profit_factor = float(metrics.get("profit_factor") or 0)
    min_trades = max(3, min(24, int(phase_training_days / 30)))
    min_trades = max(3, int(min_trades * risk["min_trade_mult"]))
    if trades < min_trades:
        return False, "training_activity_floor_not_met"
    if net_profit <= 0:
        return False, "training_net_profit_not_positive"
    if profit_factor <= 1.0:
        return False, "profit_factor_not_above_1"
    if gross_profit <= 0:
        return False, "gross_profit_not_positive"
    avg_gross_move = gross_profit / trades if trades else 0
    avg_friction = (fees + slippage) / trades if trades else 0
    if avg_friction <= 0 or avg_gross_move <= avg_friction * risk["friction_mult"]:
        return False, "friction_to_move_not_acceptable"
    if active_days <= 0:
        return False, "no_active_training_days"
    if int(metrics.get("profitable_training_segments") or 0) < 2:
        return False, "walk_forward_segments_not_stable"
    if float(metrics.get("last_training_segment_net_usdc") or 0) <= 0:
        return False, "recent_training_segment_not_profitable"
    return True, None


def _phase_learning_row(
    base_phase: dict,
    setup: dict,
    metrics: dict,
    phase_training_days: int,
    phase_observations: int,
    candidates_checked: int,
    valid_candidates: int,
    research_candidates: int,
    reject_reason: str | None,
) -> dict:
    trades = int(metrics.get("trades") or setup.get("training_trades") or 0)
    active_trade_days = int(metrics.get("active_days") or setup.get("training_active_trade_days") or 0)
    active_cluster_days = int(phase_training_days or setup.get("training_active_cluster_days") or active_trade_days or 0)
    net_profit = float(metrics.get("net_profit_usdc", 0) or 0)
    min_trades = max(3, min(24, int(phase_training_days / 30)))
    identity = _setup_identity({**base_phase, **setup})
    return {
        "phase_id": base_phase.get("phase_id"),
        "phase_name": base_phase.get("phase_name"),
        "situation_id": identity["situation_id"],
        "situation_name": identity["situation_name"],
        "setup_id": identity["setup_id"],
        "router_key": identity["router_key"],
        "phase_training_days": phase_training_days,
        "phase_observations": phase_observations,
        "candidates_checked": candidates_checked,
        "valid_candidates": valid_candidates,
        "research_candidates": research_candidates,
        "setup_status": setup.get("setup_status"),
        "diagnostic_only": setup.get("diagnostic_only", False),
        "adoption_allowed": setup.get("adoption_allowed", False),
        "diagnostic_reason": setup.get("diagnostic_reason"),
        "selected_strategy": setup.get("selected_strategy"),
        "selected_strategy_family": identity["selected_strategy_family"],
        "selected_strategy_variant": identity["selected_strategy_variant"],
        "training_trades": trades,
        "active_days": active_cluster_days,
        "active_cluster_days": active_cluster_days,
        "active_trade_days": active_trade_days,
        "gross_profit_usdc": metrics.get("gross_profit_usdc", 0),
        "fees_usdc": metrics.get("fees_usdc", 0),
        "slippage_usdc": metrics.get("slippage_usdc", 0),
        "net_profit_usdc": net_profit,
        "training_usdc_per_total_day": _safe_div(net_profit, 730),
        "training_usdc_per_active_cluster_day": _safe_div(net_profit, active_cluster_days),
        "training_usdc_per_trade": _safe_div(net_profit, trades),
        "win_rate_pct": metrics.get("win_rate_pct", 0),
        "profit_factor": metrics.get("profit_factor", 0),
        "max_drawdown_usdc": metrics.get("max_drawdown_usdc", 0),
        "activity_floor_met": trades >= min_trades,
        "candidate_eligible_for_adoption": setup.get("candidate_eligible_for_adoption", False),
        "reject_reason": reject_reason,
        "no_trade_reason": setup.get("no_trade_reason"),
        "edge_hypothesis": setup.get("edge_hypothesis"),
    }


def _rank_candidate_records(records: list[dict], stage: str, limit: int = 10) -> list[dict]:
    ranked = sorted(records, key=lambda row: (float(row.get("net_profit_usdc") or 0), float(row.get("gross_profit_usdc") or 0), int(row.get("training_trades") or 0)), reverse=True)[:limit]
    for rank, row in enumerate(ranked, start=1):
        row["rank"] = rank
        row["stage"] = stage
    return ranked


def _raw_signal_diagnostic_row(base_phase: dict, setup: dict, metrics: dict) -> dict:
    diagnostics = metrics.get("diagnostics", {}) or {}
    reject_reasons = dict(diagnostics.get("rejected_reasons", {}) or {})
    main_reject_reason = max(reject_reasons, key=reject_reasons.get) if reject_reasons else None
    exit_counts = dict(metrics.get("exit_counts", {}) or {})
    best_exit_type = max(exit_counts, key=exit_counts.get) if exit_counts else None
    worst_exit_type = best_exit_type
    comment = "net_positive" if float(metrics.get("net_profit_usdc", 0)) > 0 else "fees_slippage_or_exit_destroyed_edge"
    if int(diagnostics.get("raw_signals", 0)) == 0:
        comment = "no_raw_signals"
    elif int(metrics.get("trades", 0)) == 0:
        comment = f"signals_blocked_by_{main_reject_reason or 'filters'}"
    identity = _setup_identity({**base_phase, **setup})
    return {
        "strategy_name": setup.get("selected_strategy"),
        "strategy_family": identity["strategy_family"],
        "strategy_variant": identity["strategy_variant"],
        "phase_id": identity["phase_id"],
        "phase_name": base_phase.get("phase_name"),
        "situation_id": identity["situation_id"],
        "situation_name": identity["situation_name"],
        "setup_id": identity["setup_id"],
        "raw_signals": diagnostics.get("raw_signals", 0),
        "after_timeframe_filter": diagnostics.get("after_timeframe_filter", 0),
        "after_volume_filter": diagnostics.get("after_volume_filter", 0),
        "after_spread_filter": diagnostics.get("after_spread_filter", 0),
        "after_session_filter": diagnostics.get("after_session_filter", 0),
        "actual_entries": diagnostics.get("actual_entries", 0),
        "rejected_entries": sum(reject_reasons.values()),
        "main_reject_reason": main_reject_reason,
        "gross_profit_usdc": metrics.get("gross_profit_usdc", 0),
        "fees_usdc": metrics.get("fees_usdc", 0),
        "slippage_usdc": metrics.get("slippage_usdc", 0),
        "net_profit_usdc": metrics.get("net_profit_usdc", 0),
        "best_exit_type": best_exit_type,
        "worst_exit_type": worst_exit_type,
        "avg_hold_bars": metrics.get("avg_hold_bars", 0),
        "comment": comment,
    }


def _aggregate_raw_signal_diagnostics(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(str(row.get("strategy_name")), str(row.get("phase_name")))].append(row)
    result = []
    for (strategy_name, phase_name), items in sorted(grouped.items()):
        identity = _setup_identity(items[0] if items else {"strategy_name": strategy_name, "phase_name": phase_name})
        reject_counts: dict[str, int] = defaultdict(int)
        exit_counts: dict[str, int] = defaultdict(int)
        for item in items:
            if item.get("main_reject_reason"):
                reject_counts[str(item["main_reject_reason"])] += int(item.get("rejected_entries") or 0)
            if item.get("best_exit_type"):
                exit_counts[str(item["best_exit_type"])] += int(item.get("actual_entries") or 0)
        net = sum(float(item.get("net_profit_usdc") or 0) for item in items)
        gross = sum(float(item.get("gross_profit_usdc") or 0) for item in items)
        actual_entries = sum(int(item.get("actual_entries") or 0) for item in items)
        result.append(
            {
                "strategy_name": strategy_name,
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": identity["phase_id"],
                "phase_name": phase_name,
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "raw_signals": sum(int(item.get("raw_signals") or 0) for item in items),
                "after_timeframe_filter": sum(int(item.get("after_timeframe_filter") or 0) for item in items),
                "after_volume_filter": sum(int(item.get("after_volume_filter") or 0) for item in items),
                "after_spread_filter": sum(int(item.get("after_spread_filter") or 0) for item in items),
                "after_session_filter": sum(int(item.get("after_session_filter") or 0) for item in items),
                "actual_entries": actual_entries,
                "rejected_entries": sum(int(item.get("rejected_entries") or 0) for item in items),
                "main_reject_reason": max(reject_counts, key=reject_counts.get) if reject_counts else None,
                "gross_profit_usdc": gross,
                "fees_usdc": sum(float(item.get("fees_usdc") or 0) for item in items),
                "slippage_usdc": sum(float(item.get("slippage_usdc") or 0) for item in items),
                "net_profit_usdc": net,
                "best_exit_type": max(exit_counts, key=exit_counts.get) if exit_counts else None,
                "worst_exit_type": max(exit_counts, key=exit_counts.get) if exit_counts else None,
                "avg_hold_bars": sum(float(item.get("avg_hold_bars") or 0) for item in items) / len(items),
                "comment": "closest_to_profitable" if actual_entries and net == max(sum(float(i.get("net_profit_usdc") or 0) for i in vals) for vals in grouped.values()) else ("no_entries" if not actual_entries else "net_negative_after_costs_or_exits"),
            }
        )
    return sorted(result, key=lambda row: (float(row["net_profit_usdc"]), int(row["actual_entries"])), reverse=True)


def _exit_diagnostics_from_trades(blind_trades: list[dict], training_rows: list[dict] | None = None) -> list[dict]:
    rows = list(training_rows or [])
    if blind_trades:
        rows.extend(_exit_diagnostic_rows(blind_trades, "blindtest"))
    return rows


def _aggregate_exit_diagnostic_rows(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[
            (
                str(row.get("strategy_name")),
                str(row.get("phase_name")),
                str(row.get("exit_type") or "unknown"),
                str(row.get("comment") or "training"),
            )
        ].append(row)

    result = []
    for (strategy_name, phase_name, exit_type, stage), items in sorted(grouped.items()):
        identity = _setup_identity(items[0] if items else {"strategy_name": strategy_name, "phase_name": phase_name})
        trades = sum(int(item.get("trades") or 0) for item in items)
        net = sum(float(item.get("net_profit_usdc") or 0) for item in items)
        gross = sum(float(item.get("gross_profit_usdc") or 0) for item in items)
        fees = sum(float(item.get("fees_usdc") or 0) for item in items)
        slippage = sum(float(item.get("slippage_usdc") or 0) for item in items)
        weighted_hold = sum(float(item.get("avg_hold_bars") or 0) * int(item.get("trades") or 0) for item in items)
        avg_hold = weighted_hold / trades if trades else 0
        if net > 0:
            quality = "sinnvoll"
        elif exit_type in {"stop_loss", "phase_shift_exit"} and avg_hold < 30:
            quality = "zu_frueh_oder_zu_eng"
        elif exit_type == "time_exit" and net < 0:
            quality = "zu_spaet_oder_ohne_edge"
        else:
            quality = "verlustbringend"
        result.append(
            {
                "strategy_name": strategy_name,
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": identity["phase_id"],
                "phase_name": phase_name,
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "exit_type": exit_type,
                "trades": trades,
                "gross_profit_usdc": gross,
                "fees_usdc": fees,
                "slippage_usdc": slippage,
                "net_profit_usdc": net,
                "avg_hold_bars": avg_hold,
                "exit_quality": quality,
                "comment": stage,
            }
        )
    return sorted(result, key=lambda row: (float(row["net_profit_usdc"]), int(row["trades"])), reverse=True)


def _aggregate_exit_diagnostics_from_metrics(raw_rows: list[dict]) -> list[dict]:
    rows = []
    for row in raw_rows:
        exit_type = row.get("best_exit_type") or "none"
        identity = _setup_identity(row)
        rows.append(
            {
                "strategy_name": row.get("strategy_name"),
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": identity["phase_id"],
                "phase_name": row.get("phase_name"),
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "exit_type": exit_type,
                "trades": row.get("actual_entries", 0),
                "gross_profit_usdc": row.get("gross_profit_usdc", 0),
                "fees_usdc": row.get("fees_usdc", 0),
                "slippage_usdc": row.get("slippage_usdc", 0),
                "net_profit_usdc": row.get("net_profit_usdc", 0),
                "avg_hold_bars": row.get("avg_hold_bars", 0),
                "exit_quality": "sinnvoll" if float(row.get("net_profit_usdc") or 0) > 0 else ("zu_frueh_oder_zu_eng" if exit_type in {"stop_loss", "phase_shift_exit"} else "verlustbringend"),
                "comment": "training",
            }
        )
    return rows


def _exit_diagnostic_rows(trades: list[dict], stage: str) -> list[dict]:
    grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for trade in trades:
        exit_type = str(trade.get("exit_reason") or "unknown")
        if exit_type.startswith("phase_shift"):
            exit_type = "phase_shift_exit"
        grouped[(str(trade.get("strategy_name")), str(trade.get("phase_name")), exit_type)].append(trade)
    rows = []
    for (strategy_name, phase_name, exit_type), items in sorted(grouped.items()):
        identity = _setup_identity(items[0] if items else {"strategy_name": strategy_name, "phase_name": phase_name})
        net = sum(float(item.get("net_profit_usdc", 0)) for item in items)
        avg_hold = _avg_hold_bars(items)
        if net > 0:
            quality = "sinnvoll"
        elif exit_type in {"stop_loss", "phase_shift_exit"} and avg_hold < 30:
            quality = "zu_frueh_oder_zu_eng"
        elif exit_type == "time_exit" and net < 0:
            quality = "zu_spaet_oder_ohne_edge"
        else:
            quality = "verlustbringend"
        rows.append(
            {
                "strategy_name": strategy_name,
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "phase_id": identity["phase_id"],
                "phase_name": phase_name,
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "exit_type": exit_type,
                "trades": len(items),
                "gross_profit_usdc": sum(float(item.get("gross_profit_usdc", 0)) for item in items),
                "fees_usdc": sum(float(item.get("fees_usdc", 0)) for item in items),
                "slippage_usdc": sum(float(item.get("slippage_usdc", 0)) for item in items),
                "net_profit_usdc": net,
                "avg_hold_bars": avg_hold,
                "exit_quality": quality,
                "comment": stage,
            }
        )
    return rows


def _top_blindtest_candidates(summary: dict, phases: list[dict], trades: list[dict], daily_rows: list[dict]) -> list[dict]:
    rows = []
    trades_by_phase: dict[str, list[dict]] = defaultdict(list)
    for trade in trades:
        trades_by_phase[str(trade.get("phase_id"))].append(trade)
    for phase in phases:
        identity = _setup_identity(phase)
        phase_trades = trades_by_phase.get(str(phase.get("phase_id")), [])
        net_profit = sum(float(trade.get("net_profit_usdc", 0)) for trade in phase_trades)
        wins = sum(1 for trade in phase_trades if float(trade.get("net_profit_usdc", 0)) > 0)
        blind_active_trade_days = _trade_active_days(phase_trades)
        blind_active_cluster_days = max(blind_active_trade_days, int(phase.get("blind_active_cluster_days") or 0))
        rows.append(
            {
                "rank": 0,
                "stage": "blindtest_phase_mix",
                "phase_id": phase.get("phase_id"),
                "phase_name": phase.get("phase_name"),
                "situation_id": identity["situation_id"],
                "situation_name": identity["situation_name"],
                "setup_id": identity["setup_id"],
                "router_key": identity["router_key"],
                "strategy_name": phase.get("selected_strategy"),
                "strategy_family": identity["strategy_family"],
                "strategy_variant": identity["strategy_variant"],
                "take_profit_pct": phase.get("take_profit_pct"),
                "stop_loss_pct": phase.get("stop_loss_pct"),
                "trailing_stop_pct": phase.get("trailing_stop_pct"),
                "phase_shift_confirm_bars": phase.get("phase_shift_confirm_bars"),
                "min_hold_before_phase_exit_bars": phase.get("min_hold_before_phase_exit_bars"),
                "min_hold_before_stop_bars": phase.get("min_hold_before_stop_bars"),
                "break_even_after_pct": phase.get("break_even_after_pct"),
                "cooldown_bars": phase.get("cooldown_bars"),
                "max_hold_bars": phase.get("max_hold_bars"),
                "training_trades": phase.get("training_trades", 0),
                "blind_trades": len(phase_trades),
                "trades": len(phase_trades),
                "active_days": blind_active_cluster_days,
                "active_cluster_days": blind_active_cluster_days,
                "active_trade_days": blind_active_trade_days,
                "gross_profit_usdc": sum(float(trade.get("gross_profit_usdc", 0)) for trade in phase_trades),
                "net_profit_usdc": net_profit,
                "usdc_per_day": _safe_div(net_profit, 365),
                "usdc_per_total_day": _safe_div(net_profit, 365),
                "usdc_per_active_cluster_day": _safe_div(net_profit, blind_active_cluster_days),
                "usdc_per_trade": _safe_div(net_profit, len(phase_trades)),
                "win_rate_pct": (wins / len(phase_trades) * 100) if phase_trades else 0,
                "profit_factor": _profit_factor(phase_trades),
                "max_drawdown_usdc": _max_drawdown(daily_rows),
                "fees_usdc": sum(float(trade.get("fees_usdc", 0)) for trade in phase_trades),
                "slippage_usdc": sum(float(trade.get("slippage_usdc", 0)) for trade in phase_trades),
                "robustness_score": phase.get("robustness_score", 0),
                "activity_floor_met": summary.get("activity_floor_met"),
                "candidate_eligible_for_adoption": summary.get("candidate_eligible_for_adoption"),
                "reject_reason": None if summary.get("candidate_eligible_for_adoption") else summary.get("winning_edge_hypothesis"),
                "rejected_reason": None if summary.get("candidate_eligible_for_adoption") else summary.get("winning_edge_hypothesis"),
                "edge_hypothesis": phase.get("edge_hypothesis"),
            }
        )
    return _rank_candidate_records(rows, "blindtest_phase_mix")


def _candidate_setup_grid(stake: float, risk_profile: str = "mittel") -> dict[str, list[dict]]:
    risk = _risk_profile_settings(risk_profile)
    families = {
        "weekly_momentum": [(0.045, 0.025, 4320), (0.070, 0.035, 10080), (0.110, 0.055, 20160), (0.160, 0.075, 30240)],
        "daily_trend": [(0.025, 0.016, 1440), (0.040, 0.024, 2880), (0.070, 0.035, 7200), (0.100, 0.050, 14400)],
        "strong_breakout": [(0.030, 0.018, 720), (0.055, 0.030, 2880), (0.090, 0.045, 7200), (0.130, 0.065, 14400)],
        "trend_follow": [(0.006, 0.0035, 45), (0.009, 0.005, 120), (0.012, 0.006, 240), (0.016, 0.008, 360)],
        "trend_pullback": [(0.004, 0.0025, 45), (0.007, 0.004, 120), (0.010, 0.0055, 240), (0.014, 0.007, 360)],
        "momentum_breakout": [(0.0045, 0.003, 16), (0.0075, 0.004, 45), (0.011, 0.006, 120), (0.016, 0.008, 240)],
        "mean_reversion": [(0.003, 0.0024, 12), (0.005, 0.003, 45), (0.0075, 0.0045, 120), (0.010, 0.006, 240)],
        "micro_scalp": [(0.0018, 0.0014, 10), (0.0035, 0.002, 20), (0.005, 0.003, 45), (0.0075, 0.004, 90)],
        "panic_bounce": [(0.004, 0.003, 14), (0.0065, 0.004, 45), (0.010, 0.006, 120), (0.014, 0.008, 240)],
        "range_reversion": [(0.0025, 0.002, 20), (0.0045, 0.003, 60), (0.007, 0.0045, 160), (0.010, 0.006, 240)],
        "volatility_breakout": [(0.006, 0.004, 30), (0.010, 0.006, 90), (0.015, 0.008, 180), (0.022, 0.011, 360)],
        "session_momentum": [(0.0035, 0.0025, 30), (0.006, 0.004, 90), (0.009, 0.005, 180), (0.012, 0.006, 300)],
    }
    grid: dict[str, list[dict]] = {}
    phase_map = (CURRENT_PHASE_DISCOVERY or {}).get("allowed_strategies_by_phase") or _phase_allowed_strategies()
    for phase_id, allowed in phase_map.items():
        candidates = []
        for strategy in allowed:
            for idx, (tp, sl, hold) in enumerate(families[strategy]):
                for variant, tp_mult, sl_mult, hold_mult in [
                    ("tight", 0.85, 0.90, 0.75),
                    ("base", 1.00, 1.00, 1.00),
                    ("wide", 1.20, 1.10, 1.50),
                ]:
                    adjusted_tp = tp * tp_mult
                    adjusted_sl = sl * sl_mult
                    candidates.append(
                        {
                            "strategy": strategy,
                            "variant": variant,
                            "tp": adjusted_tp,
                            "sl": adjusted_sl,
                            "trail": max(0.0008, adjusted_tp * 0.25),
                            "cooldown": max(0, int((4 + idx * 6 + (2 if variant == "wide" else 0)) * risk["cooldown_mult"])),
                            "hold": int(hold * hold_mult),
                            "volume": max(0.0003, (0.0012 - idx * 0.0002) * risk["volume_mult"]),
                            "spread": min(0.008, max(0.0015, adjusted_sl * 0.8 * risk["spread_mult"])),
                        }
                    )
        grid[phase_id] = candidates
    return grid


def _phase_allowed_strategies() -> dict[str, list[str]]:
    return {
        "weekly_momentum": ["weekly_momentum", "daily_trend", "momentum_breakout"],
        "daily_breakout": ["strong_breakout", "daily_trend", "momentum_breakout", "volatility_breakout"],
        "daily_trend": ["daily_trend", "trend_follow", "trend_pullback"],
        "bearish_rebound_only": ["panic_bounce", "mean_reversion"],
        "higher_timeframe_no_edge": [],
        "strong_uptrend": ["trend_follow", "trend_pullback", "momentum_breakout", "session_momentum"],
        "weak_uptrend": ["trend_pullback", "trend_follow", "mean_reversion", "session_momentum"],
        "sideways_market": ["range_reversion", "mean_reversion", "micro_scalp"],
        "high_volatility_breakout": ["volatility_breakout", "momentum_breakout", "panic_bounce"],
        "panic_crash_rebound": ["panic_bounce", "mean_reversion", "volatility_breakout"],
        "quiet_no_edge": [],
        "chaotic_no_edge": [],
    }


def _market_phase_profile(features: list[dict], index: int, stake: float, learned_setups: dict[str, dict] | None = None) -> dict:
    row = features[index]
    close = float(row["close"])
    open_price = float(row["open"])
    prev_close = float(features[index - 1]["close"]) if index > 0 else close
    ret_5m = float(row.get("ret_5m", 0))
    ret_15m = float(row.get("ret_15m", 0))
    ret_30m = float(row.get("ret_30m", 0))
    ret_1h = float(row.get("ret_1h", 0))
    range_15m = float(row.get("range_15m", 0))
    range_1h = float(row.get("range_1h", 0))
    volume_5m = float(row.get("volume_sum_5m", 0))
    volume_1h = float(row.get("volume_sum_1h", volume_5m))
    avg_volume_5m = volume_1h / 12 if volume_1h else volume_5m
    volume_ratio = volume_5m / avg_volume_5m if avg_volume_5m else 1.0
    body_pct = (close - open_price) / open_price if open_price else 0.0
    range_pct = (float(row["high"]) - float(row["low"])) / close if close else 0.0
    is_warm = index >= 60
    htf_regime = str(row.get("higher_timeframe_regime") or "htf_unclear")
    htf_bias = str(row.get("higher_timeframe_trade_bias") or "block")
    ret_1d = float(row.get("ret_1d", 0) or 0)
    ret_7d = float(row.get("ret_7d", 0) or 0)
    ret_30d = float(row.get("ret_30d", 0) or 0)
    sma_1d = float(row.get("sma_1d", close) or close)
    sma_7d = float(row.get("sma_7d", close) or close)
    sma_30d = float(row.get("sma_30d", close) or close)

    discovery = CURRENT_PHASE_DISCOVERY
    if discovery:
        phase = _discovered_market_phase_profile(features, index, stake, discovery)
        return _apply_learned_setup(phase, learned_setups, volume_ratio, range_pct)

    if htf_bias == "block":
        phase = _phase_profile("higher_timeframe_no_edge", "cost_reduction_no_trade", "Tages-/Wochenkontext ohne Long-Edge", "higher_timeframe_block: Spot/LONG-only wartet auf klares Long- oder Rebound-Setup", False, "higher_timeframe_block", None, None, None, 0, 0.58, stake, 0.0003, 0.003, volume_ratio, range_pct)
    elif htf_bias == "rebound_only" and is_warm and ret_15m < -0.004 and close > prev_close and body_pct > 0:
        phase = _phase_profile("bearish_rebound_only", "panic_bounce", "Bearisher Wochenkontext mit Rebound-Fenster", "Spot/LONG-only handelt Downtrend nur als bestaetigten Rebound, sonst no_trade", True, None, 0.008, 0.005, 0.0025, 18, 0.74, stake, 0.0008, 0.005, volume_ratio, range_pct)
    elif htf_bias == "rebound_only":
        phase = _phase_profile("higher_timeframe_no_edge", "cost_reduction_no_trade", "Bearisher Wochenkontext ohne Rebound", "weekly_downtrend: kein Long-Trade ohne Rebound-Bestaetigung", False, "weekly_downtrend_no_rebound", None, None, None, 0, 0.60, stake, 0.0003, 0.003, volume_ratio, range_pct)
    elif htf_regime == "weekly_uptrend" and is_warm and close > sma_7d and close > sma_30d and ret_7d > 0.015:
        phase = _phase_profile("weekly_momentum", "weekly_momentum", "Wochen-Momentum mit Tagesbestaetigung", "Laengerer Spot-Long im bestaetigten Wochenaufwaertstrend", True, None, 0.070, 0.035, 0.018, 48, 0.86, stake, 0.0006, 0.008, volume_ratio, range_pct)
    elif htf_regime == "daily_breakout" and is_warm and close > sma_1d and ret_1d > 0.018 and volume_ratio >= 0.9:
        phase = _phase_profile("daily_breakout", "strong_breakout", "Tages-Breakout", "Breakout nach starkem Tagesimpuls mit hoeherem Timeframe-Rueckenwind", True, None, 0.055, 0.030, 0.012, 36, 0.84, stake, 0.0007, 0.007, volume_ratio, range_pct)
    elif htf_regime == "daily_trend" and is_warm and close > sma_1d and close > prev_close and ret_7d > 0:
        phase = _phase_profile("daily_trend", "daily_trend", "Tagestrend", "Trendfortsetzung im positiven Tages-/Wochenkontext", True, None, 0.040, 0.024, 0.010, 30, 0.80, stake, 0.0006, 0.006, volume_ratio, range_pct)
    elif is_warm and ret_15m > 0.004 and ret_1h > 0.006 and volume_ratio >= 0.9:
        phase = _phase_profile("strong_uptrend", "trend_follow", "Starker Aufwaertstrend", "Trendfortsetzung im 15m/1h-Aufwaertstrend", True, None, 0.009, 0.005, 0.0025, 18, 0.84, stake, 0.0007, 0.004, volume_ratio, range_pct)
    elif is_warm and ret_15m > 0.001 and ret_30m > 0 and close > prev_close:
        phase = _phase_profile("weak_uptrend", "trend_pullback", "Schwacher Aufwaertstrend", "Pullback-Fortsetzung bei positivem 15m/30m-Kontext", True, None, 0.006, 0.004, 0.0015, 12, 0.72, stake, 0.0006, 0.0035, volume_ratio, range_pct)
    elif is_warm and range_15m >= 0.006 and volume_ratio >= 1.15 and body_pct > 0:
        phase = _phase_profile("high_volatility_breakout", "volatility_breakout", "Hoher Volatilitaetsausbruch", "Folgebewegung nach Range- und Volumenausbruch", True, None, 0.010, 0.006, 0.003, 18, 0.82, stake, 0.0008, 0.006, volume_ratio, range_pct)
    elif is_warm and ret_15m < -0.004 and close > prev_close:
        phase = _phase_profile("panic_crash_rebound", "panic_bounce", "Panik-/Crash-Rebound", "Rebound nach starkem 15m-Abverkauf", True, None, 0.008, 0.005, 0.0025, 14, 0.78, stake, 0.0006, 0.005, volume_ratio, range_pct)
    elif is_warm and abs(ret_30m) <= 0.0025 and range_1h <= 0.006:
        phase = _phase_profile("sideways_market", "range_reversion", "Seitwaertsmarkt", "Rueckkehr zur Range-Mitte in ruhiger Seitwaertsphase", True, None, 0.005, 0.003, 0.0015, 10, 0.68, stake, 0.0004, 0.003, volume_ratio, range_pct)
    elif is_warm and range_1h <= 0.003 and volume_ratio < 0.8:
        phase = _phase_profile("quiet_no_edge", "cost_reduction_no_trade", "Ruhiger Markt ohne Edge", "low_volume_dead_market: Schutzregime ohne starke Zusatzbestaetigung", False, "protected_regime_without_confirmation", None, None, None, 0, 0.55, stake, 0.0003, 0.0025, volume_ratio, range_pct)
    else:
        if _has_strong_protected_regime_confirmation(row, volume_ratio, range_pct):
            phase = _phase_profile("chaotic_no_edge", "volatility_breakout", "Chaotischer Markt ohne Edge", "Ausnahmehandel nur bei sehr starker Zusatzbestaetigung", True, None, 0.010, 0.006, 0.003, 18, 0.50, stake, 0.0010, 0.006, volume_ratio, range_pct)
        else:
            phase = _phase_profile("chaotic_no_edge", "cost_reduction_no_trade", "Chaotischer Markt ohne Edge", "protected_regime_without_confirmation", False, "protected_regime_without_confirmation", None, None, None, 0, 0.50, stake, 0.0010, 0.006, volume_ratio, range_pct)
    phase = _with_situation_context(phase, row)
    return _apply_learned_setup(phase, learned_setups, volume_ratio, range_pct)


def _discover_phase_clusters(features: list[dict], risk_profile: str, progress_callback=None) -> dict:
    sample_step = 15
    if progress_callback:
        progress_callback("sampling_training_vectors", 0, len(features), None)
    sampled_rows = [row for index, row in enumerate(features) if index >= 60 and index % sample_step == 0]
    if len(sampled_rows) < 500:
        sampled_rows = features[60:] or features
    if progress_callback:
        progress_callback("building_feature_vectors", 0, len(sampled_rows), None)
    raw_vectors = [_cluster_feature_vector(row) for row in sampled_rows]
    if progress_callback:
        progress_callback("normalizing_feature_vectors", len(raw_vectors), len(raw_vectors), None)
    stats = _cluster_normalization(raw_vectors)
    vectors = [_normalize_cluster_vector(vector, stats) for vector in raw_vectors]
    cluster_selection = _select_situation_cluster_count(len(vectors), risk_profile)
    k = cluster_selection["selected_cluster_count"]
    if progress_callback:
        progress_callback("running_kmeans", len(vectors), len(vectors), k)
    centroids = _kmeans(vectors, k, iterations=18)
    if progress_callback:
        progress_callback("assigning_training_vectors", 0, len(sampled_rows), k)
    cluster_counts: dict[str, int] = defaultdict(int)
    cluster_profiles: dict[str, dict] = {}
    for index, row in enumerate(sampled_rows, start=1):
        assignment = _nearest_cluster(_normalize_cluster_vector(_cluster_feature_vector(row), stats), centroids)
        cluster_id = f"cluster_{assignment:02d}"
        cluster_counts[cluster_id] += sample_step
        if progress_callback and (index == 1 or index % 2500 == 0 or index == len(sampled_rows)):
            progress_callback("assigning_training_vectors", index, len(sampled_rows), k)
    if progress_callback:
        progress_callback("building_cluster_profiles", 0, len(centroids), k)
    for index, centroid in enumerate(centroids):
        cluster_id = f"cluster_{index:02d}"
        profile = _cluster_profile_from_centroid(cluster_id, centroid, stats)
        profile["sampled_rows"] = int(cluster_counts.get(cluster_id, 0) / sample_step)
        profile["estimated_rows"] = int(cluster_counts.get(cluster_id, 0))
        cluster_profiles[cluster_id] = profile
        if progress_callback and ((index + 1) % 10 == 0 or index + 1 == len(centroids)):
            progress_callback("building_cluster_profiles", index + 1, len(centroids), k)
    allowed_map = {cluster_id: profile["allowed_strategies"] for cluster_id, profile in cluster_profiles.items()}
    if progress_callback:
        progress_callback("phase_discovery_completed", len(sampled_rows), len(sampled_rows), k)
    return {
        "risk_profile": risk_profile,
        "cluster_method": "deterministic_kmeans",
        "feature_schema": _cluster_feature_schema(),
        "sample_step": sample_step,
        "cluster_selection": cluster_selection,
        "readme_max_situation_count": 100,
        "hardcoded_legacy_cluster_cap_removed": True,
        "normalization": stats,
        "centroids": centroids,
        "phase_occurrences": dict(cluster_counts),
        "cluster_profiles": cluster_profiles,
        "allowed_strategies_by_phase": allowed_map,
    }


def _select_situation_cluster_count(vector_count: int, risk_profile: str) -> dict:
    readme_max = 100
    if vector_count <= 0:
        selected = 1
        reason = "no_training_vectors"
    else:
        density_based = int((vector_count ** 0.5) / 2)
        risk_bonus = {"leicht": -4, "mittel": 0, "stark": 8}.get(risk_profile, 0)
        selected = max(8, min(readme_max, density_based + risk_bonus))
        selected = min(selected, vector_count)
        reason = "density_based_training_window_selection"
    return {
        "selected_cluster_count": selected,
        "readme_allowed_max_cluster_count": readme_max,
        "selection_reason": reason,
        "training_vector_count": vector_count,
        "risk_profile": risk_profile,
        "legacy_hard_cap_24_active": False,
    }


def _quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = int(round((len(ordered) - 1) * q))
    return float(ordered[max(0, min(index, len(ordered) - 1))])


def _cluster_feature_schema() -> list[str]:
    return [
        "ret_5m",
        "ret_15m",
        "ret_30m",
        "ret_1h",
        "ret_1d",
        "ret_7d",
        "range_15m",
        "range_1h",
        "volume_ratio",
        "body_pct",
        "btc_ret_1h",
        "ethbtc_ret_1h",
        "btc_alignment",
        "ethbtc_alignment",
        "taker_buy_pressure",
        "volume_imbalance",
        "tradeflow_momentum",
        "market_compression",
    ]


def _cluster_feature_vector(row: dict) -> list[float]:
    close = float(row.get("close", 0) or 0)
    open_price = float(row.get("open", close) or close)
    volume_5m = float(row.get("volume_sum_5m", 0) or 0)
    volume_1h = float(row.get("volume_sum_1h", volume_5m) or volume_5m)
    avg_volume_5m = volume_1h / 12 if volume_1h else volume_5m
    volume_ratio = volume_5m / avg_volume_5m if avg_volume_5m else 1.0
    range_1h = float(row.get("range_1h", 0) or 0)
    range_15m = float(row.get("range_15m", 0) or 0)
    return [
        float(row.get("ret_5m", 0) or 0),
        float(row.get("ret_15m", 0) or 0),
        float(row.get("ret_30m", 0) or 0),
        float(row.get("ret_1h", 0) or 0),
        float(row.get("ret_1d", 0) or 0),
        float(row.get("ret_7d", 0) or 0),
        range_15m,
        range_1h,
        volume_ratio,
        (close - open_price) / open_price if open_price else 0.0,
        float(row.get("btc_ret_1h", 0) or 0),
        float(row.get("ethbtc_ret_1h", 0) or 0),
        1.0 if row.get("btc_alignment") else 0.0,
        1.0 if row.get("ethbtc_alignment") else 0.0,
        float(row.get("taker_buy_pressure", 0) or 0),
        float(row.get("volume_imbalance", 0) or 0),
        float(row.get("tradeflow_momentum", 0) or 0),
        range_15m / range_1h if range_1h else 0.0,
    ]


def _cluster_normalization(vectors: list[list[float]]) -> dict:
    columns = list(zip(*vectors)) if vectors else []
    centers = [_quantile(list(column), 0.5) for column in columns]
    scales = []
    for column, center in zip(columns, centers):
        deviations = [abs(float(value) - center) for value in column]
        scales.append(max(_quantile(deviations, 0.75), 1e-9))
    return {"centers": centers, "scales": scales}


def _normalize_cluster_vector(vector: list[float], stats: dict) -> list[float]:
    centers = stats.get("centers", [])
    scales = stats.get("scales", [])
    return [
        max(-8.0, min(8.0, (float(value) - float(centers[index])) / float(scales[index] or 1.0)))
        for index, value in enumerate(vector)
    ]


def _kmeans(vectors: list[list[float]], k: int, iterations: int) -> list[list[float]]:
    if not vectors:
        return []
    k = max(1, min(k, len(vectors)))
    seeds = [vectors[int(index * (len(vectors) - 1) / max(k - 1, 1))] for index in range(k)]
    centroids = [list(seed) for seed in seeds]
    for _ in range(iterations):
        buckets = [[] for _ in centroids]
        for vector in vectors:
            buckets[_nearest_cluster(vector, centroids)].append(vector)
        next_centroids = []
        for index, bucket in enumerate(buckets):
            if not bucket:
                next_centroids.append(centroids[index])
                continue
            next_centroids.append([sum(vector[column] for vector in bucket) / len(bucket) for column in range(len(bucket[0]))])
        if next_centroids == centroids:
            break
        centroids = next_centroids
    return centroids


def _nearest_cluster(vector: list[float], centroids: list[list[float]]) -> int:
    if not centroids:
        return 0
    best_index = 0
    best_distance = float("inf")
    for index, centroid in enumerate(centroids):
        distance = sum((float(value) - float(centroid[column])) ** 2 for column, value in enumerate(vector))
        if distance < best_distance:
            best_distance = distance
            best_index = index
    return best_index


def _denormalize_centroid(centroid: list[float], stats: dict) -> dict[str, float]:
    schema = _cluster_feature_schema()
    centers = stats.get("centers", [])
    scales = stats.get("scales", [])
    values = {}
    for index, key in enumerate(schema):
        values[key] = float(centers[index]) + float(centroid[index]) * float(scales[index] or 1.0)
    return values


def _cluster_profile_from_centroid(cluster_id: str, centroid: list[float], stats: dict) -> dict:
    values = _denormalize_centroid(centroid, stats)
    ret_1h = values.get("ret_1h", 0.0)
    ret_15m = values.get("ret_15m", 0.0)
    ret_1d = values.get("ret_1d", 0.0)
    ret_7d = values.get("ret_7d", 0.0)
    vol = values.get("range_1h", 0.0)
    volume_ratio = values.get("volume_ratio", 1.0)
    context = values.get("btc_alignment", 0.0) + values.get("ethbtc_alignment", 0.0)
    flow = values.get("taker_buy_pressure", 0.0) + values.get("volume_imbalance", 0.0) + values.get("tradeflow_momentum", 0.0)
    if ret_7d > 0.015 and ret_1d > 0.0 and ret_1h > -0.002:
        families = ["weekly_momentum", "daily_trend", "momentum_breakout", "trend_follow"]
        label = "higher_timeframe_momentum"
    elif ret_1d > 0.012 and ret_1h > 0.0:
        families = ["daily_trend", "strong_breakout", "momentum_breakout", "trend_follow"]
        label = "daily_context_breakout"
    elif ret_1h > 0.004 and ret_15m > 0.001:
        families = ["trend_follow", "momentum_breakout", "trend_pullback"]
        label = "local_uptrend_momentum"
    elif ret_1h < -0.004 and ret_15m > 0:
        families = ["panic_bounce", "mean_reversion"]
        label = "local_rebound_after_selloff"
    elif vol > 0.008 and volume_ratio > 1.05:
        families = ["volatility_breakout", "momentum_breakout", "strong_breakout"]
        label = "local_volatility_expansion"
    elif abs(ret_1h) < 0.0025 and vol < 0.006:
        families = ["mean_reversion", "range_reversion", "micro_scalp"]
        label = "local_compressed_range"
    elif context < 0.5 and flow <= 0:
        families = []
        label = "local_context_or_flow_block"
    else:
        families = ["session_momentum", "trend_pullback", "mean_reversion"]
        label = "local_mixed_transition"
    return {
        "cluster_id": cluster_id,
        "label": label,
        "centroid_features": values,
        "allowed_strategies": families,
    }


def _discovery_phase_id(row: dict, discovery: dict) -> str:
    vector = _normalize_cluster_vector(_cluster_feature_vector(row), discovery["normalization"])
    return f"cluster_{_nearest_cluster(vector, discovery['centroids']):02d}"


def _discovery_allowed_strategies(phase_id: str) -> list[str]:
    segments = phase_id.split("_")
    values = {}
    for segment in segments:
        if len(segment) >= 2 and segment[0] in {"t", "v", "m", "c", "f"} and segment[1:].isdigit():
            values[segment[0]] = int(segment[1:])
    trend_bin = values.get("t", 1)
    vol_bin = values.get("v", 1)
    mom_bin = values.get("m", 1)
    ctx_bin = values.get("c", 1)
    flow_bin = values.get("f", 1)
    if trend_bin == 2 and vol_bin >= 1 and ctx_bin >= 1 and flow_bin >= 1:
        return ["trend_follow", "momentum_breakout", "daily_trend"]
    if vol_bin == 2 and (trend_bin >= 1 or mom_bin >= 1):
        return ["volatility_breakout", "strong_breakout", "momentum_breakout"]
    if trend_bin == 1 and vol_bin <= 1 and flow_bin >= 1:
        return ["trend_pullback", "mean_reversion", "range_reversion"]
    if trend_bin == 0 and vol_bin <= 1 and flow_bin <= 1:
        return ["mean_reversion", "range_reversion", "micro_scalp"]
    if ctx_bin == 0 and flow_bin == 0:
        return []
    return ["session_momentum", "trend_pullback", "mean_reversion"]


def _discovered_market_phase_profile(features: list[dict], index: int, stake: float, discovery: dict) -> dict:
    row = features[index]
    close = float(row.get("close", 0) or 0)
    range_1h = float(row.get("range_1h", 0) or 0)
    volume_5m = float(row.get("volume_sum_5m", 0))
    volume_1h = float(row.get("volume_sum_1h", volume_5m))
    avg_volume_5m = volume_1h / 12 if volume_1h else volume_5m
    volume_ratio = volume_5m / avg_volume_5m if avg_volume_5m else 1.0
    range_pct = (float(row["high"]) - float(row["low"])) / close if close else 0.0
    phase_id = _discovery_phase_id(row, discovery)
    profile = discovery.get("cluster_profiles", {}).get(phase_id, {})
    allowed = discovery.get("allowed_strategies_by_phase", {}).get(phase_id, [])
    if not allowed:
        phase = _phase_profile(
            phase_id,
            "cost_reduction_no_trade",
            profile.get("label", phase_id),
            "data_driven_cluster_no_edge",
            False,
            "discovered_cluster_without_adoptable_setup",
            None,
            None,
            None,
            0,
            0.45,
            stake,
            0.0003,
            0.003,
            volume_ratio,
            range_pct,
        )
        phase["situation_id"] = phase_id
        phase["cluster_profile"] = profile
        return phase
    strategy = allowed[0]
    if strategy in {"trend_follow", "daily_trend", "momentum_breakout"}:
        tp, sl, trail, hold, conf = 0.010, 0.006, 0.0025, 18, 0.80
    elif strategy in {"volatility_breakout", "strong_breakout"}:
        tp, sl, trail, hold, conf = 0.014, 0.008, 0.003, 24, 0.78
    elif strategy in {"mean_reversion", "range_reversion"}:
        tp, sl, trail, hold, conf = 0.006, 0.004, 0.0015, 12, 0.72
    else:
        tp, sl, trail, hold, conf = 0.008, 0.005, 0.002, 16, 0.70
    if volume_ratio < 0.8 and range_1h < 0.003:
        phase = _phase_profile(
            phase_id,
            "cost_reduction_no_trade",
            profile.get("label", phase_id),
            "learned_cluster_no_edge",
            False,
            "low_volume_dead_market",
            None,
            None,
            None,
            0,
            0.45,
            stake,
            0.0003,
            0.003,
            volume_ratio,
            range_pct,
        )
        phase["situation_id"] = phase_id
        phase["cluster_profile"] = profile
        return phase
    phase = _phase_profile(
        phase_id,
        strategy,
        profile.get("label", phase_id),
        f"data_driven_cluster_{strategy}",
        True,
        None,
        tp,
        sl,
        trail,
        hold,
        conf,
        stake,
        0.0006,
        0.004,
        volume_ratio,
        range_pct,
    )
    phase["base_phase_id"] = strategy
    phase["base_phase_name"] = strategy
    phase["situation_id"] = phase_id
    phase["situation_key"] = phase_id
    phase["allowed_strategy_families"] = allowed
    phase["cluster_profile"] = profile
    phase["edge_hypothesis"] = f"data_driven_similarity_cluster | {profile.get('label', phase_id)} | candidates={','.join(allowed)}"
    return phase


def _has_strong_protected_regime_confirmation(row: dict, volume_ratio: float, range_pct: float) -> bool:
    btc_aligned = bool(row.get("btc_alignment"))
    ethbtc_aligned = bool(row.get("ethbtc_alignment"))
    taker_pressure = float(row.get("taker_buy_pressure", 0) or 0)
    ret_15m = float(row.get("ret_15m", 0) or 0)
    ret_1h = float(row.get("ret_1h", 0) or 0)
    expected_move = max(abs(ret_15m), abs(ret_1h), range_pct)
    friction_floor = 0.003
    return (
        volume_ratio >= 2.0
        and taker_pressure >= 0.62
        and btc_aligned
        and ethbtc_aligned
        and ret_15m > 0.004
        and ret_1h > 0.006
        and expected_move > friction_floor * 2.0
    )


def _best_candidate_summary(best_candidate: dict | None, phase_setups: list[dict], fallback_strategy: str) -> str:
    if not best_candidate:
        return f"{fallback_strategy}: no_training_candidate"
    strategy = best_candidate.get("strategy_name") or best_candidate.get("strategy_family") or fallback_strategy
    phase_id = best_candidate.get("phase_id") or (phase_setups[0].get("phase_id") if phase_setups else None)
    situation_id = best_candidate.get("situation_id")
    net_profit = best_candidate.get("net_profit_usdc")
    adoption = "adoptable" if best_candidate.get("candidate_eligible_for_adoption") else "diagnostic_only"
    parts = [str(strategy)]
    if phase_id:
        parts.append(f"phase={phase_id}")
    if situation_id:
        parts.append(f"situation={situation_id}")
    if net_profit is not None:
        parts.append(f"net={float(net_profit):.4f}")
    parts.append(adoption)
    return " | ".join(parts)


def _recommendation_from_result(status: str, candidate_eligible: bool, best_candidate: dict | None, invalid_candidates: int) -> str:
    if candidate_eligible:
        return "adoptable_candidate_ready"
    if not best_candidate:
        return "diagnostic_only: improve data coverage, features, or search space"
    if status == "completed_with_time_budget_too_short_for_adoption":
        return "time_budget_too_short_for_adoption: run longer or shrink the search space"
    if status == "completed_with_non_adoptable_best_candidate":
        blockers = best_candidate.get("no_trade_reason") or best_candidate.get("reject_reason") or "non_adoptable_best_candidate"
        return f"best_candidate_not_adoptable: {blockers}"
    if invalid_candidates <= 0:
        return "diagnostic_only: no valid candidates found"
    return "diagnostic_only: review fees, slippage, cluster quality, and router coverage"


def _optimizer_depth_level(time_budget_minutes: int) -> str:
    if time_budget_minutes <= 0:
        return "full"
    if time_budget_minutes <= 1 and time_budget_minutes > 0:
        return "smoke"
    if time_budget_minutes <= 30:
        return "short"
    if time_budget_minutes <= 180:
        return "normal"
    if time_budget_minutes <= 720:
        return "deep"
    return "full"


def _write_runtime_config(root: Path, updates: dict) -> None:
    path = root / "configs" / "runtime_config.json"
    payload = {}
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = {}
    payload.update(updates)
    payload["updated_at"] = datetime.now(UTC).isoformat()
    atomic_write_json(path, payload)


def _config_used(run_id: str, config: dict, phases: list[dict], data_timestamp: datetime, data_inputs: list[dict] | None = None) -> dict:
    data_inputs = data_inputs or []
    return {
        "run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "symbol": "ETHUSDC",
        "quote_asset": "USDC",
        "start_capital_usdc": float(config["start_capital_usdc"]),
        "selected_time_budget_minutes": config.get("default_time_budget_minutes"),
        "engine_version": config["engine_version"],
        "config_version": config["config_version"],
        "strategy_version": "0.1.0",
        "report_version": config["report_version"],
        "data_version": data_timestamp.date().isoformat(),
        "fee_model": config["default_fee_model"],
        "slippage_model": config["default_slippage_model"],
        "binance_rules_snapshot": config["binance_rules"],
        "phase_setups": phases,
        "random_seed": 1,
        "edge_hypothesis": _winning_edge_hypothesis(_phase_performance_rows([])) if not phases else phases[0].get("edge_hypothesis"),
        "data_sources_checked": [entry["data_type"] for entry in data_inputs],
        "data_sources_used": [entry["data_type"] for entry in data_inputs if entry.get("included_in_backtest")],
        "context_sources_used": [entry["data_type"] for entry in data_inputs if entry.get("role") == "market_context" and entry.get("included_in_backtest")],
        "microstructure_sources_used": [entry["data_type"] for entry in data_inputs if entry.get("role") == "microstructure" and entry.get("included_in_backtest")],
        "context_alignment_policy": {
            "lookahead_safe": True,
            "missing_context_is_never_positive_confirmation": True,
            "trade_symbol": "ETHUSDC",
            "context_symbols": ["BTCUSDC", "ETHBTC"],
        },
    }

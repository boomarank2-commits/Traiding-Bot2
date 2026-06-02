import json
import os
import subprocess
import shutil
import sys
import threading
import time
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backtest.runner import BacktestRunner
from backtest.reports import atomic_write_json
from data_pipeline.data_catalog import data_catalog
from data_pipeline.downloader import (
    DownloadRequest,
    download_binance_book_ticker,
    download_binance_klines,
    download_binance_orderbook_snapshot,
    download_binance_recent_trades,
    read_download_status,
    write_download_status,
)
from data_pipeline.exchange_info_loader import default_ethusdc_rules
from data_pipeline.updater import refresh_backtest_data
from data_pipeline.validator import validate_kline_csv


class TradingBotApi:
    def __init__(self, root: Path = Path(".")) -> None:
        self.root = root
        self._ensure_workspace()
        self._lock = threading.Lock()
        self._state = {
            "status": "idle",
            "status_message": "Bereit",
            "progress_pct": 0,
            "selected_time_budget_minutes": None,
            "actual_runtime_seconds": None,
            "run_classification": None,
            "optimizer_depth_level": None,
            "current_strategy": None,
            "current_phase": None,
            "best_candidate_so_far": None,
            "best_candidate_diagnostic_only": None,
            "best_candidate_no_trade_reason": None,
            "diagnostic_best_candidate": None,
            "time_budget_reached": False,
            "readme_compliant_backtest": None,
            "readme_compliant_backtest_completed": None,
            "reason_not_readme_compliant": None,
            "phase_discovery_done": None,
            "situation_clustering_done": None,
            "per_cluster_optimization_done": None,
            "router_artifact_written": None,
            "frozen_router_blindtest_done": None,
            "checked_candidates": 0,
            "usdc_per_day": 0,
            "trades_per_day": 0,
            "drawdown_usdc": 0,
            "data_prep_seconds": 0,
            "feature_build_seconds": 0,
            "optimizer_seconds": 0,
            "last_error": None,
            "restzeit": None,
            "log_excerpt": "",
        }
        self._live_collector_stop = threading.Event()
        threading.Thread(target=self._live_collection_worker, daemon=True).start()

    def _ensure_workspace(self) -> None:
        for relative in [
            "configs/adopted_configs",
            "data/raw/binance/ETHUSDC/klines_1m",
            "data/raw/binance/ETHUSDC/agg_trades",
            "data/raw/binance/ETHUSDC/trades",
            "data/raw/binance/ETHUSDC/book_ticker",
            "data/raw/binance/ETHUSDC/orderbook_snapshots",
            "data/raw/binance/ETHUSDC/exchange_info",
            "data/raw/binance/ETHUSDC/fee_reference",
            "data/raw/binance/ETHUSDC/download_manifests",
            "data/raw/binance/BTCUSDC/klines_1m",
            "data/raw/binance/BTCUSDC/download_manifests",
            "data/raw/binance/ETHBTC/klines_1m",
            "data/raw/binance/ETHBTC/download_manifests",
            "data/processed/ETHUSDC/klines_1m",
            "data/processed/ETHUSDC/agg_trades_1m",
            "data/processed/ETHUSDC/trades_1m",
            "data/processed/ETHUSDC/book_ticker_1m",
            "data/processed/ETHUSDC/orderbook_1m",
            "data/processed/ETHUSDC/merged_market_data",
            "data/processed/BTCUSDC/klines_1m",
            "data/processed/BTCUSDC/multi_timeframe",
            "data/processed/ETHBTC/klines_1m",
            "data/processed/ETHBTC/multi_timeframe",
            "data/features/ETHUSDC/candle_features",
            "data/features/ETHUSDC/volume_features",
            "data/features/ETHUSDC/tradeflow_features",
            "data/features/ETHUSDC/spread_features",
            "data/features/ETHUSDC/orderbook_features",
            "data/features/ETHUSDC/final_feature_matrix",
            "data/features/market_context/btc_context_features",
            "data/features/market_context/ethbtc_strength_features",
            "data/features/market_context/alignment_features",
            "data/features/market_context/context_quality",
            "data/features/microstructure/spread_features",
            "data/features/microstructure/orderbook_imbalance_features",
            "data/features/microstructure/taker_pressure_features",
            "data/features/microstructure/liquidity_features",
            "data/cache/backtest_cache",
            "data/cache/optimizer_cache",
            "data/cache/ui_cache",
            "reports/backtests",
            "reports/data_quality",
            "reports/comparisons",
            "reports/adopted",
            "reports/paper/sessions",
            "reports/live/test_trades",
            "reports/live/sessions",
            "logs",
            "ui/static",
        ]:
            (self.root / relative).mkdir(parents=True, exist_ok=True)

    def read_default_config(self) -> dict:
        return json.loads((self.root / "configs" / "default_config.json").read_text(encoding="utf-8"))

    def start_download(self) -> None:
        self._start_worker(self._download_worker, "downloading_data")

    def start_backtest(self, start_capital_usdc: float | None = None, time_budget_minutes: int | None = None, risk_profile: str | None = None) -> None:
        risk_profile = self._normalize_risk_profile(risk_profile)
        atomic_write_json(self.root / "configs" / "candidate_config.json", {})
        self._write_runtime(
            {
                "mode": "backtest",
                "active_run_id": None,
                "active_report_dir": None,
                "active_progress_path": None,
                "final_summary_path": None,
                "runtime_consistency_status": "consistent",
                "runtime_consistency_errors": [],
                "last_action": "start_backtest",
                "ui_selected_start_capital_usdc": start_capital_usdc,
                "ui_selected_time_budget_minutes": time_budget_minutes,
                "selected_time_budget_minutes": time_budget_minutes,
                "ui_selected_risk_profile": risk_profile,
                "selected_risk_profile": risk_profile,
                "actual_runtime_seconds": None,
                "run_classification": None,
                "optimizer_depth_level": None,
                "best_candidate_so_far": None,
                "best_candidate_diagnostic_only": None,
                "best_candidate_no_trade_reason": None,
                "diagnostic_best_candidate": None,
                "time_budget_reached": None,
                "readme_compliant_backtest": None,
                "readme_compliant_backtest_completed": None,
                "reason_not_readme_compliant": None,
                "phase_discovery_done": None,
                "situation_clustering_done": None,
                "per_cluster_optimization_done": None,
                "router_artifact_written": None,
                "frozen_router_blindtest_done": None,
                "checked_candidates": 0,
                "usdc_per_day": 0,
                "trades_per_day": 0,
                "drawdown_usdc": 0,
                "data_prep_seconds": None,
                "feature_build_seconds": None,
                "optimizer_seconds": None,
                "current_step": None,
                "processed_rows": None,
                "processed_feature_group": None,
                "current_phase_discovery_step": None,
                "processed_vectors": None,
                "total_vectors": None,
                "current_cluster_count": None,
                "tested_cluster_count": None,
                "current_feature_group": None,
            }
        )
        self._set_state(
            status_message="Backtest startet: Daten werden vorab aktualisiert",
            progress_pct=0,
            current_strategy=None,
            checked_candidates=0,
            usdc_per_day=0,
            trades_per_day=0,
            drawdown_usdc=0,
            last_error=None,
        )
        self._start_backtest_process(start_capital_usdc, time_budget_minutes, risk_profile)

    def pause_backtest(self) -> None:
        self._write_runtime({"is_paused": True, "last_action": "pause_backtest"})
        self._set_state(status="paused", status_message="Backtest pausiert")

    def resume_backtest(self) -> None:
        self._write_runtime({"is_paused": False, "last_action": "resume_backtest"})
        self._set_state(status="running", status_message="Backtest laeuft weiter")

    def abort_backtest(self) -> None:
        self._write_runtime({"abort_requested": True, "last_action": "abort_backtest"})
        self._set_state(status="aborted", status_message="Backtest abgebrochen")

    def restart_backtest(self) -> None:
        self.abort_backtest()
        self.start_backtest()

    def adopt_candidate_config(self) -> bool:
        consistency = self._runtime_consistency()
        if consistency["status"] != "consistent":
            self._set_state(last_error="Uebernahme gesperrt: inconsistent_runtime_state")
            self._write_runtime({
                "runtime_consistency_status": "inconsistent_runtime_state",
                "runtime_consistency_errors": consistency["errors"],
                "last_action": "adopt_candidate_blocked_inconsistent_runtime",
            })
            return False
        candidate = self.root / "configs" / "candidate_config.json"
        active = self.root / "configs" / "active_config.json"
        if not candidate.exists() or candidate.read_text(encoding="utf-8").strip() in ("", "{}"):
            self._set_state(last_error="Keine Kandidatenkonfiguration vorhanden")
            return False
        candidate_payload = json.loads(candidate.read_text(encoding="utf-8"))
        if not candidate_payload.get("adoption_allowed"):
            self._set_state(last_error="Kandidat nicht uebernehmbar")
            return False
        runtime = self._read_json("configs/runtime_config.json")
        if candidate_payload.get("run_id") != runtime.get("active_run_id"):
            self._set_state(last_error="Kandidat gehoert nicht zur aktuellen active_run_id")
            self._write_runtime({
                "runtime_consistency_status": "inconsistent_runtime_state",
                "runtime_consistency_errors": ["candidate_run_id_mismatch"],
                "last_action": "adopt_candidate_blocked_run_mismatch",
            })
            return False
        archive_path = None
        if active.exists() and active.read_text(encoding="utf-8").strip() not in ("", "{}"):
            archive_dir = self.root / "configs" / "adopted_configs"
            archive_dir.mkdir(parents=True, exist_ok=True)
            archive_path = archive_dir / f"active_previous_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{candidate_payload['run_id']}.json"
            shutil.copyfile(active, archive_path)
        active_payload = {
            "active_run_id": candidate_payload["run_id"],
            "adopted_at": datetime.now(UTC).isoformat(),
            "symbol": "ETHUSDC",
            "quote_asset": "USDC",
            "start_capital_usdc": candidate_payload["start_capital_usdc"],
            "engine_version": candidate_payload["engine_version"],
            "config_version": candidate_payload["config_version"],
            "strategy_version": candidate_payload["strategy_version"],
            "phase_setups": candidate_payload["phase_setups"],
            "source_candidate_config": "configs/candidate_config.json",
            "previous_active_config_archive": str(archive_path) if archive_path else None,
        }
        atomic_write_json(active, active_payload)
        adopted_path = self.root / "configs" / "adopted_configs" / f"adopted_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{candidate_payload['run_id']}.json"
        atomic_write_json(adopted_path, active_payload)
        self._write_runtime({"active_run_id": candidate_payload["run_id"], "last_action": "adopt_candidate_config"})
        return True

    def reset_bot(self) -> None:
        self._write_runtime({"mode": "idle", "active_process": None, "is_paused": False, "abort_requested": False, "last_action": "reset_bot"})
        self._set_state(status="idle", status_message="Zurueckgesetzt", progress_pct=0, current_strategy=None, checked_candidates=0, last_error=None)

    def start_test_trade(self) -> None:
        test_trade_id = f"test_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}"
        active = self._read_json("configs/active_config.json")
        consistency = self._runtime_consistency()
        report = {
            "test_trade_id": test_trade_id,
            "active_run_id": active.get("active_run_id"),
            "symbol": "ETHUSDC",
            "quote_asset": "USDC",
            "started_at": datetime.now(UTC).isoformat(),
            "finished_at": datetime.now(UTC).isoformat(),
            "status": "failed",
            "entry_order_id": None,
            "exit_order_id": None,
            "entry_price": None,
            "exit_price": None,
            "quantity": None,
            "capital_used_usdc": None,
            "fees_usdc": None,
            "slippage_usdc": None,
            "net_profit_usdc": None,
            "engine_expected_exit_reason": None,
            "actual_exit_reason": None,
            "deviation_notes": [],
        }
        if not active:
            report["deviation_notes"] = ["active_config_missing"]
            atomic_write_json(self.root / "reports" / "live" / "test_trades" / test_trade_id / "summary.json", report)
            self._set_state(
                status="idle",
                last_error="Testtrade gesperrt: active_config.json fehlt",
            )
            return
        if consistency["status"] != "consistent":
            report["deviation_notes"] = ["inconsistent_runtime_state", *consistency["errors"]]
            atomic_write_json(self.root / "reports" / "live" / "test_trades" / test_trade_id / "summary.json", report)
            self._write_runtime({
                "runtime_consistency_status": "inconsistent_runtime_state",
                "runtime_consistency_errors": consistency["errors"],
                "last_action": "testtrade_blocked_inconsistent_runtime",
            })
            self._set_state(status="idle", last_error="Testtrade gesperrt: inconsistent_runtime_state")
            return
        report["deviation_notes"] = ["real_order_execution_not_started_without_explicit_order_adapter_confirmation"]
        atomic_write_json(self.root / "reports" / "live" / "test_trades" / test_trade_id / "summary.json", report)
        self._set_state(status="idle", last_error="Testtrade nicht gestartet: echte Orderbestaetigung fehlt")

    def status(self) -> dict:
        with self._lock:
            state = dict(self._state)
        local_status = str(state.get("status") or "")
        runtime = self._read_json("configs/runtime_config.json")
        if runtime:
            if runtime.get("last_error") is not None:
                state["last_error"] = runtime.get("last_error")
            if runtime.get("status_message") is not None:
                state["status_message"] = runtime.get("status_message")
            if runtime.get("mode") is not None:
                state["status"] = runtime.get("mode")
            if runtime.get("progress_pct") is not None:
                state["progress_pct"] = runtime.get("progress_pct")
            if runtime.get("active_process") is not None:
                state["restzeit"] = runtime.get("active_process")
            if runtime.get("ui_selected_start_capital_usdc") is not None:
                state["ui_selected_start_capital_usdc"] = runtime.get("ui_selected_start_capital_usdc")
            if runtime.get("ui_selected_time_budget_minutes") is not None:
                state["ui_selected_time_budget_minutes"] = runtime.get("ui_selected_time_budget_minutes")
            if runtime.get("ui_selected_risk_profile") is not None:
                state["ui_selected_risk_profile"] = runtime.get("ui_selected_risk_profile")
        consistency = self._runtime_consistency()
        state["runtime_consistency_status"] = consistency["status"]
        state["runtime_consistency_errors"] = consistency["errors"]
        if consistency["status"] != "consistent":
            state["status"] = "inconsistent_runtime_state"
            state["status_message"] = "Runtime-Zustand ist widerspruechlich"
            state["last_error"] = "; ".join(consistency["errors"])
            self._document_runtime_conflict(consistency["errors"])
        downloads = data_catalog(self.root)
        if downloads:
            state["downloads"] = downloads
            state["download"] = downloads[0]
        state["download_status"] = self._read_json("reports/data_quality/download_status.json")
        download_status = state["download_status"]
        if download_status:
            state["download_active_data_type"] = download_status.get("active_data_type")
            state["download_active_progress_pct"] = self._active_download_progress(download_status)
            state["download_overall_progress_pct"] = download_status.get("overall_progress_pct")
        state["active_config"] = self._read_json("configs/active_config.json")
        state["candidate_config"] = self._read_json("configs/candidate_config.json")
        latest_progress = self._latest_progress()
        runtime_status = str(state.get("status") or "")
        stale_runtime_progress = (
            local_status == "idle"
            and runtime_status in {"running", "downloading_data", "validating_data", "preparing_data", "optimizing"}
            and self._progress_is_stale(latest_progress)
        )
        if stale_runtime_progress:
            state["status"] = "idle"
            state["status_message"] = "Kein laufender Backtest: letzter Lauf wurde unterbrochen"
            state["last_error"] = "Letzter Backtest ist nicht mehr aktiv. Bitte Backtest neu starten."
            runtime_status = "idle"
        if consistency["status"] == "consistent" and latest_progress and not runtime_status.startswith(("failed", "aborted")) and str(latest_progress.get("status") or "").startswith(("running", "completed")):
            state["latest_progress"] = latest_progress
            if latest_progress.get("progress_pct") is not None:
                state["progress_pct"] = latest_progress.get("progress_pct")
            if latest_progress.get("phase") is not None:
                state["current_phase"] = latest_progress.get("phase")
            if latest_progress.get("current_strategy") is not None:
                state["current_strategy"] = latest_progress.get("current_strategy")
            if latest_progress.get("checked_candidates") is not None:
                state["checked_candidates"] = latest_progress.get("checked_candidates")
            if latest_progress.get("current_usdc_per_day") is not None:
                state["usdc_per_day"] = latest_progress.get("current_usdc_per_day")
            if latest_progress.get("current_trades_per_day") is not None:
                state["trades_per_day"] = latest_progress.get("current_trades_per_day")
            if latest_progress.get("current_drawdown_usdc") is not None:
                state["drawdown_usdc"] = latest_progress.get("current_drawdown_usdc")
        state["latest_summary"] = self._latest_summary()
        state["log_excerpt"] = self._log_excerpt()
        return state

    def _progress_is_stale(self, progress: dict) -> bool:
        if not progress:
            return True
        if not str(progress.get("status") or "").startswith("running"):
            return False
        updated_at = self._parse_timestamp(progress.get("updated_at"))
        if updated_at is None:
            return True
        return datetime.now(UTC) - updated_at > timedelta(minutes=5)

    def _parse_timestamp(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    def _download_worker(self) -> None:
        config = self.read_default_config()
        try:
            self._set_state(status="downloading_data", status_message="Datenkatalog wird geprueft und aktualisiert", progress_pct=1)
            refresh_backtest_data(self.root, config, max_age_days=7)
            self._set_state(status="completed", status_message="Download abgeschlossen", progress_pct=100)
        except Exception as exc:
            status_path = self.root / "reports" / "data_quality" / "download_status.json"
            write_download_status(status_path, {**self._failed_download_payload(config), "error": str(exc)})
            self._set_state(status="failed", status_message="Download fehlgeschlagen", last_error=str(exc))

    def _live_collection_worker(self) -> None:
        while not self._live_collector_stop.wait(300):
            try:
                config = self.read_default_config()
                symbol_dir = self.root / "data" / "raw" / "binance" / config["symbol"]
                download_binance_recent_trades(config["symbol"], symbol_dir / "trades")
                download_binance_book_ticker(config["symbol"], symbol_dir / "book_ticker")
                download_binance_orderbook_snapshot(config["symbol"], symbol_dir / "orderbook_snapshots")
            except Exception as exc:
                self._set_state(last_error=f"Live-Sammlung: {exc}")

    def _backtest_worker(self, start_capital_usdc: float | None = None, time_budget_minutes: int | None = None, risk_profile: str | None = None) -> None:
        try:
            self._write_runtime(
                {
                    "mode": "preparing_data",
                    "active_run_id": None,
                    "active_report_dir": None,
                    "active_progress_path": None,
                    "final_summary_path": None,
                    "runtime_consistency_status": "consistent",
                    "runtime_consistency_errors": [],
                    "active_process": "Backtest-Worker startet",
                    "last_action": "backtest_worker_started",
                    "last_error": None,
                    "ui_selected_start_capital_usdc": start_capital_usdc,
                    "ui_selected_time_budget_minutes": time_budget_minutes,
                    "selected_time_budget_minutes": time_budget_minutes,
                    "ui_selected_risk_profile": self._normalize_risk_profile(risk_profile),
                    "selected_risk_profile": self._normalize_risk_profile(risk_profile),
                }
            )
            log_path = self.root / "logs" / "backtest.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            config = self.read_default_config()
            if start_capital_usdc is not None:
                config["start_capital_usdc"] = float(start_capital_usdc)
                config["start_capital"] = float(start_capital_usdc)
            if time_budget_minutes is not None:
                config["default_time_budget_minutes"] = int(time_budget_minutes)
            risk_profile = self._normalize_risk_profile(risk_profile or config.get("default_risk_profile") or config.get("risk_profile"))
            stake_pct = self._risk_stake_pct(risk_profile)
            start_capital = float(config["start_capital_usdc"])
            config["risk_profile"] = risk_profile
            config["selected_risk_profile"] = risk_profile
            config["max_stake_pct"] = stake_pct
            config["stake"] = round(start_capital * stake_pct, 8)
            self._set_state(status="downloading_data", status_message="Backtest startet: Daten werden heruntergeladen", progress_pct=1)
            refresh_result = refresh_backtest_data(self.root, config, max_age_days=7)
            if refresh_result.get("refreshed"):
                self._set_state(status="validating_data", status_message="Backtest startet: Daten werden validiert", progress_pct=65)
            download_status = self._read_json("reports/data_quality/download_status.json")
            if download_status.get("blocking_backtest", True):
                detail = self._download_blocking_detail(download_status)
                self._write_runtime(
                    {
                        "last_action": "backtest_blocked_by_data_readiness",
                        "last_error": detail["message"],
                        "blocking_data_type": detail["data_type"],
                        "blocking_data_file": detail["storage_path"],
                        "blocking_data_status": detail["status"],
                        "blocking_data_reason": detail["reason"],
                    }
                )
                raise RuntimeError(detail["message"])
            self._write_runtime(
                {
                    "mode": "backtest",
                    "active_process": "Backtest laeuft",
                    "ui_selected_start_capital_usdc": float(config["start_capital_usdc"]),
                    "ui_selected_time_budget_minutes": int(config.get("default_time_budget_minutes") or 0),
                    "selected_time_budget_minutes": int(config.get("default_time_budget_minutes") or 0),
                    "ui_selected_risk_profile": risk_profile,
                    "selected_risk_profile": risk_profile,
                }
            )
            self._set_state(status="running", status_message="Backtest laeuft: Training und Optimierung werden gestartet", progress_pct=1)
            result = BacktestRunner(self.root, config, default_ethusdc_rules()).run()
            summary = result["summary"]
            final_status = summary.get("status") or "completed_with_diagnostic_result_only"
            candidate_ok = bool(summary.get("candidate_eligible_for_adoption"))
            status_message_map = {
                "completed_with_adoptable_candidate": "Backtest abgeschlossen: uebernehmbarer Kandidat gefunden",
                "completed_with_non_adoptable_best_candidate": "Backtest abgeschlossen: bester Kandidat nicht uebernehmbar",
                "completed_with_diagnostic_result_only": "Backtest abgeschlossen: diagnostischer Stand gespeichert",
                "completed_with_time_budget_exhausted": "Backtest abgeschlossen: Zeitbudget ausgeschöpft",
                "completed_with_time_budget_too_short_for_adoption": "Backtest abgeschlossen: Zeitbudget zu kurz fuer Adoption",
            }
            status_message = status_message_map.get(final_status, "Backtest abgeschlossen")
            self._set_state(
                status=final_status,
                status_message=status_message,
                progress_pct=100,
                selected_time_budget_minutes=summary.get("time_budget_minutes"),
                actual_runtime_seconds=int(summary.get("optimizer_seconds") or 0),
                current_strategy=summary.get("strategy_name"),
                best_candidate_so_far=summary.get("best_candidate_so_far"),
                best_candidate_diagnostic_only=bool(summary.get("best_candidate_diagnostic_only")),
                best_candidate_no_trade_reason=summary.get("best_candidate_no_trade_reason"),
                diagnostic_best_candidate=summary.get("best_candidate_training_stats"),
                time_budget_reached=bool(summary.get("time_budget_reached")),
                readme_compliant_backtest=bool(summary.get("readme_compliant_backtest")),
                readme_compliant_backtest_completed=bool(summary.get("readme_compliant_backtest_completed")),
                run_classification=summary.get("run_classification"),
                optimizer_depth_level=summary.get("optimizer_depth_level"),
                phase_discovery_done=summary.get("phase_discovery_done"),
                situation_clustering_done=summary.get("situation_clustering_done"),
                per_cluster_optimization_done=summary.get("per_cluster_optimization_done"),
                router_artifact_written=summary.get("router_artifact_written"),
                frozen_router_blindtest_done=summary.get("frozen_router_blindtest_done"),
                checked_candidates=int(summary.get("tested_candidates") or (self._latest_optimizer_report() or {}).get("candidates_checked") or 0),
                usdc_per_day=summary["usdc_per_day"],
                trades_per_day=summary["trades_per_day"],
                drawdown_usdc=summary["max_drawdown_usdc"],
                data_prep_seconds=int(summary.get("data_prep_seconds") or 0),
                feature_build_seconds=int(summary.get("feature_build_seconds") or 0),
                optimizer_seconds=int(summary.get("optimizer_seconds") or 0),
                last_error=None if candidate_ok else summary.get("recommendation"),
            )
        except Exception as exc:
            error_text = traceback.format_exc()
            log_path = self.root / "logs" / "backtest.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(error_text, encoding="utf-8")
            self._set_state(status="failed", status_message="Backtest fehlgeschlagen", last_error=str(exc))

    def _start_worker(self, target, status: str) -> None:
        with self._lock:
            if self._state["status"] in {"downloading_data", "validating_data", "running", "optimizing"}:
                self._state["last_error"] = "Prozess laeuft bereits"
                return
            self._state.update({"status": status, "progress_pct": 0, "last_error": None})
        threading.Thread(target=target, daemon=True).start()

    def _start_backtest_process(self, start_capital_usdc: float | None, time_budget_minutes: int | None, risk_profile: str | None) -> None:
        with self._lock:
            if self._state["status"] in {"downloading_data", "validating_data", "running", "optimizing"}:
                self._state["last_error"] = "Prozess laeuft bereits"
                return
            self._state.update({"status": "preparing_data", "progress_pct": 0, "last_error": None})
        command = [
            sys.executable,
            str(self.root / "run_backtest_worker.py"),
            str(start_capital_usdc),
            str(time_budget_minutes),
            str(risk_profile),
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        subprocess.Popen(command, cwd=self.root, creationflags=creationflags)

    def _set_state(self, **updates) -> None:
        with self._lock:
            self._state.update(updates)
            runtime_updates = {}
            for key in [
                "status",
                "status_message",
                "progress_pct",
                "selected_time_budget_minutes",
                "actual_runtime_seconds",
                "run_classification",
                "optimizer_depth_level",
                "current_strategy",
                "current_phase",
                "best_candidate_so_far",
                "best_candidate_diagnostic_only",
                "best_candidate_no_trade_reason",
                "diagnostic_best_candidate",
                "time_budget_reached",
                "readme_compliant_backtest",
                "readme_compliant_backtest_completed",
                "reason_not_readme_compliant",
                "phase_discovery_done",
                "situation_clustering_done",
                "per_cluster_optimization_done",
                "router_artifact_written",
                "frozen_router_blindtest_done",
                "checked_candidates",
                "usdc_per_day",
                "trades_per_day",
                "drawdown_usdc",
                "data_prep_seconds",
                "feature_build_seconds",
                "optimizer_seconds",
                "last_error",
                "restzeit",
            ]:
                if key in updates:
                    runtime_updates[key] = updates[key]
            if runtime_updates:
                runtime_updates["mode"] = updates.get("status", self._state.get("status"))
                runtime_updates["active_process"] = updates.get("status_message", self._state.get("status_message"))
                self._write_runtime(runtime_updates)

    def _write_runtime(self, updates: dict) -> None:
        path = self.root / "configs" / "runtime_config.json"
        payload = self._read_json("configs/runtime_config.json")
        payload.update(updates)
        payload.setdefault("active_report_dir", None)
        payload.setdefault("active_progress_path", None)
        payload.setdefault("final_summary_path", None)
        payload.setdefault("runtime_consistency_status", "consistent")
        payload.setdefault("runtime_consistency_errors", [])
        payload["updated_at"] = datetime.now(UTC).isoformat()
        atomic_write_json(path, payload)

    def _runtime_consistency(self) -> dict:
        runtime = self._read_json("configs/runtime_config.json")
        errors: list[str] = []
        active_run_id = runtime.get("active_run_id")
        reports_root = self.root / "reports" / "backtests"
        if active_run_id:
            run_dir = reports_root / str(active_run_id)
            progress_path = run_dir / "progress.json"
            summary_path = run_dir / "summary.json"
            if runtime.get("active_report_dir") and self._runtime_path(runtime["active_report_dir"]) != run_dir:
                errors.append("active_report_dir_mismatch")
            if runtime.get("active_progress_path") and self._runtime_path(runtime["active_progress_path"]) != progress_path:
                errors.append("active_progress_path_mismatch")
            if progress_path.exists():
                progress = self._read_json(str(progress_path.relative_to(self.root)))
                if progress.get("run_id") and progress.get("run_id") != active_run_id:
                    errors.append("progress_run_id_mismatch")
            elif str(runtime.get("status") or runtime.get("mode") or "") in {"running", "backtest", "optimizing"}:
                errors.append("active_progress_missing")
            if summary_path.exists():
                summary = self._read_json(str(summary_path.relative_to(self.root)))
                if summary.get("run_id") and summary.get("run_id") != active_run_id:
                    errors.append("summary_run_id_mismatch")
            candidate = self._read_json("configs/candidate_config.json")
            if candidate and candidate.get("run_id") and candidate.get("run_id") != active_run_id:
                errors.append("candidate_run_id_mismatch")
        else:
            candidate = self._read_json("configs/candidate_config.json")
            if candidate and candidate.get("run_id"):
                errors.append("candidate_without_active_run_id")
        return {
            "status": "inconsistent_runtime_state" if errors else "consistent",
            "errors": errors,
        }

    def _runtime_path(self, value: str) -> Path:
        path = Path(str(value))
        if not path.is_absolute():
            path = self.root / path
        return path

    def _document_runtime_conflict(self, errors: list[str]) -> None:
        if not errors:
            return
        log_path = self.root / "logs" / "errors.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        line = f"{datetime.now(UTC).isoformat()} inconsistent_runtime_state: {', '.join(errors)}\n"
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line)

    def _read_json(self, relative: str) -> dict:
        path = self.root / relative
        if not path.exists():
            return {}
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {}

    def _latest_summary(self) -> dict:
        root = self.root / "reports" / "backtests"
        active_run_id = self._read_json("configs/runtime_config.json").get("active_run_id")
        if active_run_id:
            summary = root / str(active_run_id) / "summary.json"
            if summary.exists():
                try:
                    return json.loads(summary.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    return {}
        return {}

    def _latest_optimizer_report(self) -> dict:
        root = self.root / "reports" / "backtests"
        active_run_id = self._read_json("configs/runtime_config.json").get("active_run_id")
        if active_run_id:
            report = root / str(active_run_id) / "optimizer_report.json"
            if report.exists():
                try:
                    return json.loads(report.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    return {}
        return {}

    def _latest_progress(self) -> dict:
        root = self.root / "reports" / "backtests"
        active_run_id = self._read_json("configs/runtime_config.json").get("active_run_id")
        if active_run_id:
            progress = root / str(active_run_id) / "progress.json"
            if progress.exists():
                try:
                    return json.loads(progress.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    return {}
        return {}

    def _log_excerpt(self) -> str:
        candidates = [
            self.root / "logs" / "app.log",
            self.root / "logs" / "ui.log",
            self.root / "logs" / "backtest.log",
        ]
        for path in candidates:
            if not path.exists():
                continue
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            if lines:
                return "\n".join(lines[-30:])
        return ""

    def _failed_download_payload(self, config: dict) -> dict:
        storage_path = self.root / "data" / "raw" / "binance" / config["symbol"] / f"klines_{config.get('timeframe', '1m')}"
        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "symbol": config["symbol"],
            "overall_status": "failed",
            "blocking_backtest": True,
            "items": [{
                "data_name": "klines_1m",
                "symbol": config["symbol"],
                "data_type": "klines_1m",
                "required": True,
                "status": "failed",
                "storage_path": str(storage_path),
                "last_download_at": None,
                "data_start": None,
                "data_end": None,
                "data_age_days": None,
                "update_required": True,
                "progress_pct": 0,
                "available_days": 0,
                "required_min_days": 1095,
                "included_in_backtest": False,
                "error": None,
            }],
        }

    def _download_blocking_detail(self, download_status: dict) -> dict:
        for item in download_status.get("items", []):
            required = bool(item.get("required"))
            status = str(item.get("status") or "")
            progress_pct = int(item.get("progress_pct") or 0)
            available_days = int(item.get("available_days") or 0)
            required_days = int(item.get("required_min_days") or 0)
            included = bool(item.get("included_in_backtest"))
            update_required = bool(item.get("update_required"))
            if not required:
                continue
            blocked = (
                status not in {"current", "completed", "present"}
                or progress_pct < 100
                or available_days < required_days
                or not included
                or update_required
            )
            if not blocked:
                continue
            data_type = str(item.get("data_type") or item.get("data_name") or "unknown")
            reason = item.get("error")
            if not reason:
                if available_days < required_days:
                    reason = f"Mindesthistorie nicht erreicht: {available_days}/{required_days} Tage"
                elif progress_pct < 100:
                    reason = f"Fortschritt unvollstaendig: {progress_pct}%"
                elif update_required:
                    reason = "Daten sind aelter als erlaubter Aktualisierungsstandard"
                elif not included:
                    reason = "Datensatz ist nicht fuer Backtest freigegeben"
                else:
                    reason = f"Status {status}"
            return {
                "data_type": data_type,
                "storage_path": item.get("storage_path"),
                "status": status,
                "reason": reason,
                "message": (
                    "Downloadphase blockiert Backtest: "
                    f"{data_type} status={status}, progress={progress_pct}%, "
                    f"available_days={available_days}/{required_days}, reason={reason}"
                ),
            }
        return {
            "data_type": None,
            "storage_path": None,
            "status": download_status.get("overall_status"),
            "reason": "download_status.blocking_backtest=true ohne konkreten Pflichtdatensatz",
            "message": "Downloadphase blockiert Backtest: keine konkrete Pflichtdaten-Ursache im Status gefunden",
        }

    def _active_download_progress(self, download_status: dict) -> int:
        active_type = download_status.get("active_data_type")
        for item in download_status.get("items", []):
            if item.get("data_type") == active_type:
                return int(item.get("progress_pct") or 0)
        return int(download_status.get("overall_progress_pct") or 0)

    def _normalize_risk_profile(self, value: str | None) -> str:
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

    def _risk_stake_pct(self, risk_profile: str) -> float:
        return {
            "leicht": 0.5,
            "mittel": 1.0,
            "stark": 1.0,
        }.get(risk_profile, 1.0)

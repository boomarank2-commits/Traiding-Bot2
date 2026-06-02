from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from data_pipeline.data_catalog import data_catalog
from ui.api import TradingBotApi
from backtest.reports import atomic_write_json


class FileCommunicationRulesTest(unittest.TestCase):
    def test_anchor_files_exist(self) -> None:
        for path in [
            "00_MASTER_PROJEKTREGELN_UND_WAHRHEIT.md",
            "02_BACKTEST_TRAINING_OPTIMIERUNG_BLINDTEST.md",
            "03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md",
            "04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md",
        ]:
            self.assertTrue(Path(path).exists(), path)

    def test_ui_responsive_rule_is_documented(self) -> None:
        text = Path("03_UI_DASHBOARD_BEDIENUNG_STARTDIALOG.md").read_text(encoding="utf-8")
        self.assertIn("Responsive Fensteraufteilung", text)
        self.assertIn("Akzeptanzkriterium", text)

    def test_testtrade_report_path_is_documented(self) -> None:
        text = Path("04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md").read_text(encoding="utf-8")
        self.assertIn("reports/live/test_trades/<test_trade_id>/", text)

    def test_pre_backtest_data_rule_is_documented(self) -> None:
        communication = Path("04_DATEIEN_ORDNER_REPORTS_KOMMUNIKATION.md").read_text(encoding="utf-8")
        final_goal = Path("05_FINAL_BOT_ZIEL.md").read_text(encoding="utf-8")
        for text in [communication, final_goal]:
            self.assertIn("Datenarten aus dem Datenkatalog", text)
            self.assertIn("Standard `7 Tage`", text)
            self.assertIn("Live-Daten", text)
            self.assertIn("diagnostic_only", text)

    def test_user_start_bat_uses_project_directory_and_ui_module(self) -> None:
        text = Path("Start_Bot_UI.bat").read_text(encoding="utf-8")
        self.assertIn('cd /d "%~dp0"', text)
        self.assertIn("python -m ui.app", text)

    def test_ui_backtest_worker_starts_from_project_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            api = TradingBotApi(root)
            with patch("ui.api.subprocess.Popen") as popen:
                api._start_backtest_process(1000, 30, "mittel")

            self.assertTrue(popen.called)
            _args, kwargs = popen.call_args
            command = _args[0]
            self.assertEqual(kwargs.get("cwd"), root)
            self.assertEqual(Path(command[1]), root / "run_backtest_worker.py")

    def test_backtest_worker_clears_stale_active_run_before_data_phase(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            api = TradingBotApi(root)
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "completed_with_adoptable_candidate",
                    "active_run_id": "run_old",
                    "active_report_dir": "reports/backtests/run_old",
                    "active_progress_path": "reports/backtests/run_old/progress.json",
                    "final_summary_path": "reports/backtests/run_old/summary.json",
                },
            )

            api._backtest_worker(start_capital_usdc=100, time_budget_minutes=1, risk_profile="mittel")
            runtime = api._read_json("configs/runtime_config.json")

            self.assertIsNone(runtime.get("active_run_id"))
            self.assertIsNone(runtime.get("active_report_dir"))
            self.assertIsNone(runtime.get("active_progress_path"))
            self.assertIsNone(runtime.get("final_summary_path"))

    def test_data_catalog_returns_professional_backtest_data_types(self) -> None:
        items = data_catalog(Path("."))
        data_types = [item["data_type"] for item in items]
        for expected in [
            "klines_1m",
            "agg_trades",
            "trades",
            "book_ticker",
            "orderbook_snapshots",
            "exchange_info",
            "fee_reference",
            "btc_usdc_klines_1m",
            "ethbtc_klines_1m",
            "derived_timeframes",
            "market_context_features",
            "microstructure_features",
        ]:
            self.assertIn(expected, data_types)
        roles = {item["data_type"]: item.get("role") for item in items}
        self.assertEqual(roles["btc_usdc_klines_1m"], "market_context")
        self.assertEqual(roles["ethbtc_klines_1m"], "market_context")
        self.assertNotIn("btc_usdt_klines_1m", data_types)

    def test_ui_does_not_use_old_progress_without_active_run_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            api = TradingBotApi(root)
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "idle",
                    "active_run_id": None,
                    "runtime_consistency_status": "consistent",
                },
            )
            atomic_write_json(
                root / "reports" / "backtests" / "run_old" / "progress.json",
                {
                    "run_id": "run_old",
                    "status": "running",
                    "progress_pct": 77,
                    "current_strategy": "old_strategy",
                },
            )

            state = api.status()

            self.assertNotIn("latest_progress", state)
            self.assertNotEqual(state.get("progress_pct"), 77)
            self.assertEqual(state.get("runtime_consistency_status"), "consistent")

    def test_candidate_from_other_run_blocks_adoption(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            api = TradingBotApi(root)
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "completed_with_adoptable_candidate",
                    "active_run_id": "run_current",
                    "runtime_consistency_status": "consistent",
                },
            )
            atomic_write_json(
                root / "configs" / "candidate_config.json",
                {
                    "run_id": "run_old",
                    "adoption_allowed": True,
                    "start_capital_usdc": 100,
                    "engine_version": "test",
                    "config_version": "test",
                    "strategy_version": "test",
                    "phase_setups": [],
                },
            )

            self.assertFalse(api.adopt_candidate_config())
            runtime = api._read_json("configs/runtime_config.json")
            self.assertEqual(runtime.get("runtime_consistency_status"), "inconsistent_runtime_state")

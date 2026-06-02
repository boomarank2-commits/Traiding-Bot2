from pathlib import Path
import tempfile
import unittest

from backtest.reports import atomic_write_json
from core.runtime_guard import trading_runtime_guard
from live.live_runner import LiveRunner
from paper.paper_runner import PaperRunner


class RuntimeTradingGuardTest(unittest.TestCase):
    def test_trading_guard_blocks_without_active_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            guard = trading_runtime_guard(root)

            self.assertFalse(guard["allowed"])
            self.assertEqual(guard["reason"], "active_config_missing")

    def test_trading_guard_blocks_inconsistent_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            atomic_write_json(root / "configs" / "active_config.json", {"active_run_id": "run_ok"})
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "idle",
                    "runtime_consistency_status": "inconsistent_runtime_state",
                    "runtime_consistency_errors": ["candidate_run_id_mismatch"],
                },
            )

            guard = trading_runtime_guard(root)

            self.assertFalse(guard["allowed"])
            self.assertEqual(guard["reason"], "inconsistent_runtime_state")

    def test_trading_guard_blocks_while_backtest_is_active(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            atomic_write_json(root / "configs" / "active_config.json", {"active_run_id": "run_ok"})
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "backtest",
                    "runtime_consistency_status": "consistent",
                    "runtime_consistency_errors": [],
                },
            )

            guard = trading_runtime_guard(root)

            self.assertFalse(guard["allowed"])
            self.assertEqual(guard["reason"], "backtest_or_data_process_active")

    def test_live_runner_status_uses_runtime_guard(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            active_path = root / "configs" / "active_config.json"
            atomic_write_json(active_path, {"active_run_id": "run_ok"})
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "idle",
                    "runtime_consistency_status": "inconsistent_runtime_state",
                    "runtime_consistency_errors": ["runtime_conflict"],
                },
            )

            runner = LiveRunner(engine=None, active_config_path=active_path)

            self.assertEqual(runner.status(), "blocked:inconsistent_runtime_state")

    def test_paper_runner_blocks_signals_when_guard_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            runner = PaperRunner(engine=None, root=Path(temp))

            with self.assertRaisesRegex(RuntimeError, "paper_trading_blocked:active_config_missing"):
                runner.handle_signal(signal=None, market_price=0)

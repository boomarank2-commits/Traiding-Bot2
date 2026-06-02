import json
from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from backtest.runner import BacktestRunner
from backtest.reports import atomic_write_json
from data_pipeline.exchange_info_loader import default_ethusdc_rules
from paper.paper_runner import PaperRunner
from core.signal import SignalType, TradingSignal


class BacktestPaperParityTest(unittest.TestCase):
    def test_backtest_and_paper_use_same_engine_instance_type(self) -> None:
        config = json.loads(Path("configs/default_config.json").read_text(encoding="utf-8"))
        engine = BacktestRunner(Path("."), config, default_ethusdc_rules()).build_engine()
        signal = TradingSignal(datetime(2026, 5, 23), "ETHUSDC", "test", SignalType.HOLD)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            atomic_write_json(root / "configs" / "active_config.json", {"active_run_id": "run_adopted"})
            atomic_write_json(
                root / "configs" / "runtime_config.json",
                {
                    "mode": "idle",
                    "runtime_consistency_status": "consistent",
                    "runtime_consistency_errors": [],
                },
            )
            paper = PaperRunner(engine, root=root)

            self.assertIs(paper.engine, engine)
            self.assertEqual(paper.handle_signal(signal, 2000.0), [])

    def test_engine_caps_entry_stake_to_available_cash_after_loss(self) -> None:
        config = json.loads(Path("configs/default_config.json").read_text(encoding="utf-8"))
        config["start_capital_usdc"] = 100.0
        config["start_capital"] = 100.0
        config["stake"] = 100.0
        engine = BacktestRunner(Path("."), config, default_ethusdc_rules()).build_engine()

        first_events = engine.on_signal(
            TradingSignal(datetime(2026, 5, 23, 10, 0), "ETHUSDC", "test", SignalType.BUY),
            2000.0,
            datetime(2026, 5, 23, 10, 0),
        )
        first_position_id = next((event.data.get("position_id") for event in first_events if event.data.get("position_id")), None)
        self.assertIsNotNone(first_position_id)

        engine.close_open_position("ETHUSDC", "test", 1980.0, datetime(2026, 5, 23, 10, 5), "test_loss")
        self.assertLess(engine.portfolio.cash, 100.0)

        second_events = engine.on_signal(
            TradingSignal(datetime(2026, 5, 23, 10, 6), "ETHUSDC", "test", SignalType.BUY),
            1980.0,
            datetime(2026, 5, 23, 10, 6),
        )
        second_position_id = next((event.data.get("position_id") for event in second_events if event.data.get("position_id")), None)

        self.assertIsNotNone(second_position_id)

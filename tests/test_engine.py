from datetime import datetime
import unittest

from core.binance_rules import BinanceRules
from core.engine import EngineConfig, TradingEngine
from core.events import EventType
from core.execution import ExecutionModel
from core.risk import RiskRules
from core.signal import SignalType, TradingSignal


def make_engine() -> TradingEngine:
    rules = BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2)
    execution = ExecutionModel(rules, fee_rate=0.001, slippage_bps=5)
    risk = RiskRules(max_open_positions=1, max_stake_pct=1.0)
    return TradingEngine(EngineConfig("ETHUSDC", 1000.0, 100.0), execution, risk)


class EngineTest(unittest.TestCase):
    def test_engine_opens_long_position(self) -> None:
        engine = make_engine()
        now = datetime(2026, 5, 23)
        signal = TradingSignal(now, "ETHUSDC", "test", SignalType.BUY)

        events = engine.on_signal(signal, market_price=2000.0, timestamp=now)

        self.assertEqual(events[-1].event_type, EventType.POSITION_OPENED)
        self.assertEqual(engine.portfolio.open_position_count, 1)

    def test_engine_rejects_second_position_by_risk(self) -> None:
        engine = make_engine()
        now = datetime(2026, 5, 23)
        signal = TradingSignal(now, "ETHUSDC", "test", SignalType.BUY)

        engine.on_signal(signal, market_price=2000.0, timestamp=now)
        events = engine.on_signal(signal, market_price=2000.0, timestamp=now)

        self.assertEqual(events[-1].event_type, EventType.CAPITAL_BLOCKED)

    def test_engine_can_use_full_cash_stake_with_fee_included(self) -> None:
        rules = BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2)
        execution = ExecutionModel(rules, fee_rate=0.001, slippage_bps=5)
        risk = RiskRules(max_open_positions=1, max_stake_pct=1.0)
        engine = TradingEngine(EngineConfig("ETHUSDC", 100.0, 100.0), execution, risk)
        now = datetime(2026, 5, 23)
        signal = TradingSignal(now, "ETHUSDC", "test", SignalType.BUY)

        events = engine.on_signal(signal, market_price=2000.0, timestamp=now)

        self.assertEqual(events[-1].event_type, EventType.POSITION_OPENED)
        self.assertGreaterEqual(engine.portfolio.cash, 0)

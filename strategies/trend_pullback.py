from collections.abc import Mapping
from datetime import datetime
from typing import Any

from core.signal import SignalType, TradingSignal
from core.strategy_base import StrategyBase


class TrendPullbackStrategy(StrategyBase):
    name = "trend_pullback"

    def generate_signal(self, market_row: Mapping[str, Any]) -> TradingSignal:
        close = float(market_row.get("close", 0))
        open_price = float(market_row.get("open", close))
        signal_type = SignalType.BUY if close > open_price * 1.002 else SignalType.HOLD
        return TradingSignal(
            timestamp=market_row.get("timestamp", datetime.utcnow()),
            symbol=market_row.get("symbol", "ETHUSDC"),
            strategy_name=self.name,
            signal_type=signal_type,
            reason="close_above_open_threshold" if signal_type is SignalType.BUY else "no_signal",
        )

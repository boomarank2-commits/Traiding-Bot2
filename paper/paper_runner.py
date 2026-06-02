from pathlib import Path

from core.engine import TradingEngine
from core.runtime_guard import trading_runtime_guard
from core.signal import TradingSignal


class PaperRunner:
    def __init__(self, engine: TradingEngine, root: Path = Path(".")) -> None:
        self.engine = engine
        self.root = root

    def handle_signal(self, signal: TradingSignal, market_price: float):
        guard = trading_runtime_guard(self.root)
        if not guard["allowed"]:
            raise RuntimeError(f"paper_trading_blocked:{guard['reason']}")
        return self.engine.on_signal(signal, market_price, signal.timestamp)

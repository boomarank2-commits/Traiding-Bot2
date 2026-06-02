from pathlib import Path

from core.engine import TradingEngine
from core.runtime_guard import trading_runtime_guard


class LiveRunner:
    def __init__(self, engine: TradingEngine, active_config_path: Path) -> None:
        self.engine = engine
        self.active_config_path = active_config_path

    def status(self) -> str:
        if not self.active_config_path.exists() or self.active_config_path.read_text(encoding="utf-8").strip() in ("", "{}"):
            return "disabled"
        guard = trading_runtime_guard(self.active_config_path.parent.parent)
        if not guard["allowed"]:
            return f"blocked:{guard['reason']}"
        return "ready"

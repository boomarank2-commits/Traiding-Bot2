from dataclasses import dataclass


@dataclass
class UIState:
    current_view: str = "dashboard"
    backtest_status: str = "idle"
    live_status: str = "disabled"
    download_status: str = "missing"

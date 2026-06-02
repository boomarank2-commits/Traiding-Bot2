from dataclasses import dataclass


@dataclass(frozen=True)
class DownloadStatusView:
    name: str
    status: str
    progress_pct: float
    last_download: str | None
    data_age_days: int | None
    warning: str | None
    error: str | None


@dataclass(frozen=True)
class BacktestProgressView:
    run_id: str | None
    status: str
    progress_pct: float
    current_strategy: str | None
    checked_candidates: int
    current_usdc_per_day: float
    current_trades_per_day: float
    current_drawdown_usdc: float
    last_error: str | None


@dataclass(frozen=True)
class SummaryView:
    usdc_per_day: float
    trades_per_day: float
    best_day_usdc: float
    worst_day_usdc: float
    best_full_month_usdc: float
    worst_full_month_usdc: float
    positive_days: int
    negative_days: int
    neutral_days: int
    no_trade_days: int

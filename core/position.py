from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class PositionSide(StrEnum):
    LONG = "LONG"


class PositionStatus(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


@dataclass
class Position:
    position_id: str
    symbol: str
    side: PositionSide
    entry_time: datetime
    entry_price: float
    quantity: float
    stake_usdt_or_usdc: float
    fees_paid: float
    slippage_paid: float
    status: PositionStatus = PositionStatus.OPEN
    exit_time: datetime | None = None
    exit_price: float | None = None
    exit_reason: str | None = None

    def __post_init__(self) -> None:
        if self.side is not PositionSide.LONG:
            raise ValueError("only LONG positions are allowed")
        if self.entry_price <= 0:
            raise ValueError("entry_price must be positive")
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")

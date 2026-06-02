from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    ORDER_INTENT = "ORDER_INTENT"
    ORDER_FILLED = "ORDER_FILLED"
    ORDER_REJECTED = "ORDER_REJECTED"
    POSITION_OPENED = "POSITION_OPENED"
    POSITION_CLOSED = "POSITION_CLOSED"
    STOP_LOSS_HIT = "STOP_LOSS_HIT"
    TAKE_PROFIT_HIT = "TAKE_PROFIT_HIT"
    TRAILING_STOP_HIT = "TRAILING_STOP_HIT"
    CAPITAL_BLOCKED = "CAPITAL_BLOCKED"
    BINANCE_RULE_BLOCKED = "BINANCE_RULE_BLOCKED"


@dataclass(frozen=True)
class EngineEvent:
    event_type: EventType
    timestamp: datetime
    symbol: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)

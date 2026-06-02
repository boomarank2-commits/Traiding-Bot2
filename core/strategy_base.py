from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any

from core.signal import TradingSignal


class StrategyBase(ABC):
    name: str

    @abstractmethod
    def generate_signal(self, market_row: Mapping[str, Any]) -> TradingSignal:
        raise NotImplementedError

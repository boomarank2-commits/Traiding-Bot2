from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from core.events import EngineEvent, EventType
from core.execution import ExecutionModel
from core.portfolio import Portfolio
from core.position import Position, PositionSide
from core.risk import RiskRules
from core.signal import SignalType, TradingSignal


@dataclass(frozen=True)
class EngineConfig:
    symbol: str
    start_capital: float
    stake: float


@dataclass
class TradingEngine:
    config: EngineConfig
    execution: ExecutionModel
    risk: RiskRules
    portfolio: Portfolio = field(init=False)
    events: list[EngineEvent] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.portfolio = Portfolio(cash=self.config.start_capital)

    def on_signal(self, signal: TradingSignal, market_price: float, timestamp: datetime) -> list[EngineEvent]:
        if signal.symbol != self.config.symbol:
            return [self._event(EventType.ORDER_REJECTED, timestamp, signal.symbol, "symbol mismatch")]
        if signal.signal_type is SignalType.HOLD:
            return []
        if signal.signal_type is SignalType.BUY:
            return self._open_long(signal, market_price, timestamp)
        if signal.signal_type is SignalType.SELL:
            return self._close_first_long(signal, market_price, timestamp)
        return [self._event(EventType.ORDER_REJECTED, timestamp, signal.symbol, "invalid signal")]

    def close_open_position(self, symbol: str, strategy_name: str, market_price: float, timestamp: datetime, reason: str) -> list[EngineEvent]:
        return self._close_first_long(
            TradingSignal(
                timestamp=timestamp,
                symbol=symbol,
                strategy_name=strategy_name,
                signal_type=SignalType.SELL,
                reason=reason,
            ),
            market_price,
            timestamp,
        )

    def exit_reason_for_position(self, position, trade_meta: dict, phase: dict, market_row: dict, row_index: int) -> str | None:
        entry_price = float(trade_meta.get("entry_price") or position.entry_price or 0)
        if entry_price <= 0:
            return "invalid_entry_price"
        take_profit_pct = trade_meta.get("take_profit_pct")
        stop_loss_pct = trade_meta.get("stop_loss_pct")
        max_hold_bars = int(trade_meta.get("max_hold_bars") or 0)
        min_hold_before_stop = int(trade_meta.get("min_hold_before_stop_bars") or 0)
        min_hold_before_phase_exit = int(trade_meta.get("min_hold_before_phase_exit_bars") or 3)
        phase_shift_confirm_bars = int(trade_meta.get("phase_shift_confirm_bars") or 1)
        break_even_after_pct = trade_meta.get("break_even_after_pct")
        trailing_stop_pct = trade_meta.get("trailing_stop_pct")
        bars_held = row_index - int(trade_meta.get("entry_index") or row_index)
        close = float(market_row["close"])
        high_watermark = max(float(trade_meta.get("high_watermark") or entry_price), close)
        trade_meta["high_watermark"] = high_watermark
        if take_profit_pct is not None and close >= entry_price * (1 + float(take_profit_pct)):
            return "take_profit"
        if break_even_after_pct is not None and high_watermark >= entry_price * (1 + float(break_even_after_pct)) and close <= entry_price:
            return "break_even_stop"
        if trailing_stop_pct is not None and float(trailing_stop_pct) > 0 and close <= high_watermark * (1 - float(trailing_stop_pct)) and bars_held >= min_hold_before_stop:
            return "trailing_stop"
        if stop_loss_pct is not None and bars_held >= min_hold_before_stop and close <= entry_price * (1 - float(stop_loss_pct)):
            return "stop_loss"
        if max_hold_bars and bars_held >= max_hold_bars:
            return "time_exit"
        if phase.get("phase_id") != trade_meta.get("phase_id") and bars_held >= min_hold_before_phase_exit:
            trade_meta["phase_shift_bars"] = int(trade_meta.get("phase_shift_bars") or 0) + 1
            if int(trade_meta["phase_shift_bars"]) < phase_shift_confirm_bars:
                return None
            return f"phase_shift_to_{phase.get('phase_id')}"
        if phase.get("phase_id") == trade_meta.get("phase_id"):
            trade_meta["phase_shift_bars"] = 0
        if not phase.get("trade_allowed") and bars_held >= 5:
            return "no_trade_phase_exit"
        return None

    def _open_long(self, signal: TradingSignal, market_price: float, timestamp: datetime) -> list[EngineEvent]:
        entry_stake = min(float(self.config.stake), max(0.0, float(self.portfolio.cash) - float(self.risk.min_cash_after_trade)))
        allowed, reason = self.risk.validate_entry(self.portfolio, entry_stake, self.config.start_capital)
        if not allowed:
            return [self._event(EventType.CAPITAL_BLOCKED, timestamp, signal.symbol, reason or "blocked")]
        fill = self.execution.market_buy(entry_stake, market_price)
        if not fill.accepted:
            return [self._event(EventType.BINANCE_RULE_BLOCKED, timestamp, signal.symbol, fill.reject_reason or "rejected")]
        position = Position(
            position_id=str(uuid4()),
            symbol=signal.symbol,
            side=PositionSide.LONG,
            entry_time=timestamp,
            entry_price=fill.price,
            quantity=fill.quantity,
            stake_usdt_or_usdc=fill.notional,
            fees_paid=fill.fee,
            slippage_paid=fill.slippage_paid,
        )
        self.portfolio.add_position(position)
        return [
            self._event(EventType.ORDER_FILLED, timestamp, signal.symbol, "buy filled", {"position_id": position.position_id}),
            self._event(EventType.POSITION_OPENED, timestamp, signal.symbol, "long opened", {"position_id": position.position_id}),
        ]

    def _close_first_long(self, signal: TradingSignal, market_price: float, timestamp: datetime) -> list[EngineEvent]:
        open_positions = self.portfolio.open_positions
        if not open_positions:
            return [self._event(EventType.ORDER_REJECTED, timestamp, signal.symbol, "no open position")]
        position = open_positions[0]
        fill = self.execution.market_sell(position.quantity, market_price)
        if not fill.accepted:
            return [self._event(EventType.BINANCE_RULE_BLOCKED, timestamp, signal.symbol, fill.reject_reason or "rejected")]
        closed = self.portfolio.close_position(position.position_id, fill.price, fill.fee)
        closed.exit_time = timestamp
        closed.exit_reason = signal.reason or "signal_sell"
        closed.slippage_paid += fill.slippage_paid
        return [
            self._event(EventType.ORDER_FILLED, timestamp, signal.symbol, "sell filled", {"position_id": closed.position_id}),
            self._event(EventType.POSITION_CLOSED, timestamp, signal.symbol, "long closed", {"position_id": closed.position_id}),
        ]

    def _event(self, event_type: EventType, timestamp: datetime, symbol: str, message: str, data: dict | None = None) -> EngineEvent:
        event = EngineEvent(event_type, timestamp, symbol, message, data or {})
        self.events.append(event)
        return event

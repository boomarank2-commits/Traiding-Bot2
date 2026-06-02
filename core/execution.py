from dataclasses import dataclass

from core.binance_rules import BinanceRules
from core.fees import calculate_fee
from core.signal import SignalType
from core.slippage import apply_slippage


@dataclass(frozen=True)
class FillResult:
    accepted: bool
    price: float
    quantity: float
    notional: float
    fee: float
    slippage_paid: float
    reject_reason: str | None = None


@dataclass(frozen=True)
class ExecutionModel:
    rules: BinanceRules
    fee_rate: float
    slippage_bps: float

    def market_buy(self, stake: float, market_price: float) -> FillResult:
        fill_price = self.rules.round_price(apply_slippage(market_price, self.slippage_bps, SignalType.BUY))
        max_notional = stake / (1 + self.fee_rate) if self.fee_rate > 0 else stake
        quantity = self.rules.round_quantity(max_notional / fill_price)
        accepted, reason = self.rules.validate_order(fill_price, quantity)
        notional = fill_price * quantity
        fee = calculate_fee(notional, self.fee_rate) if accepted else 0.0
        slippage_paid = max(fill_price - market_price, 0.0) * quantity if accepted else 0.0
        return FillResult(accepted, fill_price, quantity, notional, fee, slippage_paid, reason)

    def market_sell(self, quantity: float, market_price: float) -> FillResult:
        fill_price = self.rules.round_price(apply_slippage(market_price, self.slippage_bps, SignalType.SELL))
        sell_quantity = self.rules.round_quantity(quantity)
        accepted, reason = self.rules.validate_order(fill_price, sell_quantity)
        notional = fill_price * sell_quantity
        fee = calculate_fee(notional, self.fee_rate) if accepted else 0.0
        slippage_paid = max(market_price - fill_price, 0.0) * sell_quantity if accepted else 0.0
        return FillResult(accepted, fill_price, sell_quantity, notional, fee, slippage_paid, reason)

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN


def _decimal(value: float | str) -> Decimal:
    return Decimal(str(value))


@dataclass(frozen=True)
class BinanceRules:
    tick_size: float
    step_size: float
    min_qty: float
    min_notional: float
    quantity_precision: int
    price_precision: int

    def round_price(self, price: float) -> float:
        tick = _decimal(self.tick_size)
        rounded = (_decimal(price) / tick).to_integral_value(rounding=ROUND_DOWN) * tick
        return float(round(rounded, self.price_precision))

    def round_quantity(self, quantity: float) -> float:
        step = _decimal(self.step_size)
        rounded = (_decimal(quantity) / step).to_integral_value(rounding=ROUND_DOWN) * step
        return float(round(rounded, self.quantity_precision))

    def validate_order(self, price: float, quantity: float) -> tuple[bool, str | None]:
        if quantity < self.min_qty:
            return False, "minQty"
        if price * quantity < self.min_notional:
            return False, "minNotional"
        return True, None

from core.signal import SignalType


def apply_slippage(price: float, slippage_bps: float, signal_type: SignalType) -> float:
    if price <= 0:
        raise ValueError("price must be positive")
    if slippage_bps < 0:
        raise ValueError("slippage_bps must not be negative")
    factor = slippage_bps / 10_000
    if signal_type is SignalType.BUY:
        return price * (1 + factor)
    if signal_type is SignalType.SELL:
        return price * (1 - factor)
    return price

def calculate_fee(notional: float, fee_rate: float) -> float:
    if notional < 0:
        raise ValueError("notional must not be negative")
    if fee_rate < 0:
        raise ValueError("fee_rate must not be negative")
    return notional * fee_rate

def build_spot_order(intent: dict) -> dict:
    return {
        "symbol": intent["symbol"],
        "side": intent["side"],
        "type": "MARKET",
        "quantity": intent["quantity"],
    }

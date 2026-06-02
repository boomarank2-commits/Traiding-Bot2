def normalize_market_tick(tick: dict) -> dict:
    return {
        "timestamp": tick["timestamp"],
        "symbol": tick["symbol"],
        "open": tick["price"],
        "high": tick["price"],
        "low": tick["price"],
        "close": tick["price"],
        "volume": tick.get("volume", 0),
    }

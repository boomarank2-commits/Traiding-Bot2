def smoke_check(config: dict) -> tuple[bool, str | None]:
    required = ("symbol", "start_capital", "stake", "fee_rate", "slippage_bps")
    missing = [key for key in required if key not in config]
    if missing:
        return False, f"missing config keys: {missing}"
    if float(config["stake"]) > float(config["start_capital"]):
        return False, "stake exceeds capital"
    if float(config["fee_rate"]) <= 0:
        return False, "missing fees"
    if float(config["slippage_bps"]) <= 0:
        return False, "missing slippage"
    return True, None

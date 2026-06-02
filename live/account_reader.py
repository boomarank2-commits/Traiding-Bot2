def quote_balance(account: dict, quote_asset: str = "USDC") -> float:
    balances = account.get("balances", {})
    return float(balances.get(quote_asset, 0.0))

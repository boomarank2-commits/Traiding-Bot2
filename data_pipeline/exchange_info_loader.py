import json
import urllib.parse
import urllib.request
from pathlib import Path

from core.binance_rules import BinanceRules


def default_ethusdc_rules() -> BinanceRules:
    return BinanceRules(0.01, 0.0001, 0.0001, 5.0, 4, 2)


def load_exchange_info(symbol: str, target_dir: Path) -> BinanceRules:
    target_dir.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode({"symbol": symbol})
    url = f"https://api.binance.com/api/v3/exchangeInfo?{params}"
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    (target_dir / f"{symbol}_exchange_info.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    symbol_info = payload["symbols"][0]
    filters = {entry["filterType"]: entry for entry in symbol_info["filters"]}
    lot = filters["LOT_SIZE"]
    price = filters["PRICE_FILTER"]
    notional = filters.get("MIN_NOTIONAL") or filters.get("NOTIONAL")
    return BinanceRules(
        tick_size=float(price["tickSize"]),
        step_size=float(lot["stepSize"]),
        min_qty=float(lot["minQty"]),
        min_notional=float(notional.get("minNotional", 5.0)),
        quantity_precision=int(symbol_info["baseAssetPrecision"]),
        price_precision=int(symbol_info["quoteAssetPrecision"]),
    )

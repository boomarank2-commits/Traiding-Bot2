from pathlib import Path
from datetime import UTC, datetime

from data_pipeline.downloader import read_download_status


DOWNLOAD_DATA_TYPES = [
    {
        "data_name": "klines_1m",
        "data_type": "klines_1m",
        "market_symbol": "ETHUSDC",
        "role": "trade_market",
        "folder": "klines_1m",
        "required": True,
        "required_min_days": 1095,
        "historical": True,
        "kind": "klines",
    },
    {
        "data_name": "agg_trades",
        "data_type": "agg_trades",
        "market_symbol": "ETHUSDC",
        "role": "microstructure",
        "folder": "agg_trades",
        "required": True,
        "required_min_days": 7,
        "historical": True,
        "kind": "agg_trades",
    },
    {
        "data_name": "trades",
        "data_type": "trades",
        "market_symbol": "ETHUSDC",
        "role": "microstructure",
        "folder": "trades",
        "required": True,
        "required_min_days": 1,
        "historical": True,
        "kind": "recent_snapshot",
    },
    {
        "data_name": "book_ticker",
        "data_type": "book_ticker",
        "market_symbol": "ETHUSDC",
        "role": "microstructure",
        "folder": "book_ticker",
        "required": False,
        "required_min_days": 30,
        "historical": False,
        "kind": "recent_snapshot",
    },
    {
        "data_name": "orderbook_snapshots",
        "data_type": "orderbook_snapshots",
        "market_symbol": "ETHUSDC",
        "role": "microstructure",
        "folder": "orderbook_snapshots",
        "required": False,
        "required_min_days": 30,
        "historical": False,
        "kind": "recent_snapshot",
    },
    {
        "data_name": "exchange_info",
        "data_type": "exchange_info",
        "market_symbol": "ETHUSDC",
        "role": "execution_rules",
        "folder": "exchange_info",
        "required": True,
        "required_min_days": 1,
        "historical": True,
        "kind": "exchange_info",
    },
    {
        "data_name": "fee_reference",
        "data_type": "fee_reference",
        "market_symbol": "ETHUSDC",
        "role": "execution_rules",
        "folder": "fee_reference",
        "required": False,
        "required_min_days": 1,
        "historical": True,
        "kind": "fee_reference",
    },
    {
        "data_name": "btc_usdc_klines_1m",
        "data_type": "btc_usdc_klines_1m",
        "market_symbol": "BTCUSDC",
        "role": "market_context",
        "folder": "klines_1m",
        "required": False,
        "required_min_days": 1095,
        "historical": True,
        "kind": "klines",
    },
    {
        "data_name": "ethbtc_klines_1m",
        "data_type": "ethbtc_klines_1m",
        "market_symbol": "ETHBTC",
        "role": "market_context",
        "folder": "klines_1m",
        "required": False,
        "required_min_days": 1095,
        "historical": True,
        "kind": "klines",
    },
    {
        "data_name": "derived_timeframes",
        "data_type": "derived_timeframes",
        "market_symbol": "ETHUSDC",
        "role": "derived_features",
        "folder": "final_feature_matrix",
        "required": False,
        "required_min_days": 1095,
        "historical": True,
        "kind": "derived",
    },
    {
        "data_name": "market_context_features",
        "data_type": "market_context_features",
        "market_symbol": "ETHUSDC",
        "role": "derived_features",
        "folder": "market_context",
        "required": False,
        "required_min_days": 1095,
        "historical": True,
        "kind": "derived",
    },
    {
        "data_name": "microstructure_features",
        "data_type": "microstructure_features",
        "market_symbol": "ETHUSDC",
        "role": "derived_features",
        "folder": "microstructure",
        "required": False,
        "required_min_days": 30,
        "historical": True,
        "kind": "derived",
    },
    {
        "data_name": "tradeflow_features",
        "data_type": "tradeflow_features",
        "market_symbol": "ETHUSDC",
        "role": "derived_features",
        "folder": "tradeflow_features",
        "required": False,
        "required_min_days": 1,
        "historical": True,
        "kind": "derived",
    },
    {
        "data_name": "taker_pressure_features",
        "data_type": "taker_pressure_features",
        "market_symbol": "ETHUSDC",
        "role": "derived_features",
        "folder": "taker_pressure_features",
        "required": False,
        "required_min_days": 1,
        "historical": True,
        "kind": "derived",
    },
]


def data_catalog(root: Path = Path(".")) -> list[dict]:
    status_path = root / "reports" / "data_quality" / "download_status.json"
    status = read_download_status(status_path)
    items_by_type = {}
    if status:
        for item in status.get("items", [status]):
            items_by_type[item.get("data_type")] = item

    result = []
    for spec in DOWNLOAD_DATA_TYPES:
        item = dict(items_by_type.get(spec["data_type"], {}))
        default = _default_item(root, spec)
        default.update(item)
        default["required"] = spec["required"]
        default["required_min_days"] = spec["required_min_days"]
        default["live_collected"] = not spec["historical"]
        default["market_symbol"] = spec.get("market_symbol", "ETHUSDC")
        default["role"] = spec.get("role", "trade_market")
        if spec["data_type"] in {"book_ticker", "orderbook_snapshots"}:
            default["available_days"] = max(int(default.get("available_days") or 0), _snapshot_available_days(Path(default["storage_path"])))
        default["available_days"] = int(default.get("available_days") or 0)
        default["included_in_backtest"] = _included_in_backtest(default)
        result.append(default)
    return result


def _default_item(root: Path, spec: dict) -> dict:
    live_collected = not spec["historical"]
    return {
        "data_name": spec["data_name"],
        "symbol": "ETHUSDC",
        "market_symbol": spec.get("market_symbol", "ETHUSDC"),
        "data_type": spec["data_type"],
        "role": spec.get("role", "trade_market"),
        "required": spec["required"],
        "status": "missing" if spec["required"] else "optional_missing",
        "storage_path": str(_storage_path(root, spec)),
        "last_download_at": None,
        "data_start": None,
        "data_end": None,
        "data_age_days": None,
        "update_required": spec["required"],
        "progress_pct": 0,
        "available_days": 0,
        "required_min_days": spec["required_min_days"],
        "included_in_backtest": False,
        "live_collected": live_collected,
        "error": "wird gesammelt" if live_collected else None,
    }


def _storage_path(root: Path, spec: dict) -> Path:
    if spec.get("role") == "derived_features":
        if spec["data_type"] == "tradeflow_features":
            return root / "data" / "features" / "ETHUSDC" / "tradeflow_features"
        if spec["data_type"] == "taker_pressure_features":
            return root / "data" / "features" / "microstructure" / "taker_pressure_features"
        if spec["data_type"] == "market_context_features":
            return root / "data" / "features" / "market_context"
        if spec["data_type"] == "microstructure_features":
            return root / "data" / "features" / "microstructure"
        return root / "data" / "features" / "ETHUSDC" / spec["folder"]
    return root / "data" / "raw" / "binance" / spec.get("market_symbol", "ETHUSDC") / spec["folder"]


def _included_in_backtest(item: dict) -> bool:
    return (
        item.get("status") in {"current", "completed", "present"}
        and int(item.get("progress_pct") or 0) >= 100
        and int(item.get("available_days") or 0) >= int(item.get("required_min_days") or 0)
        and not item.get("error")
    )


def _snapshot_available_days(storage_path: Path) -> int:
    if not storage_path.exists():
        return 0
    dates = set()
    for path in storage_path.glob("*.json"):
        if path.name.endswith("_latest.json"):
            continue
        dates.add(datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).date())
    return len(dates)

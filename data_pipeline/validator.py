import csv
import json
import os
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path


REQUIRED_CANDLE_FIELDS = ("timestamp", "open", "high", "low", "close", "volume")


def validate_candles(candles: Iterable[Mapping]) -> dict:
    rows = list(candles)
    errors: list[str] = []
    timestamps = [row.get("timestamp") for row in rows]
    if not rows:
        errors.append("missing_candles")
    if len(timestamps) != len(set(timestamps)):
        errors.append("duplicate_candles")
    if timestamps != sorted(timestamps):
        errors.append("wrong_order")
    for row in rows:
        missing = [field for field in REQUIRED_CANDLE_FIELDS if field not in row]
        if missing:
            errors.append("missing_fields")
            break
        if any(float(row[field]) <= 0 for field in ("open", "high", "low", "close")):
            errors.append("invalid_prices")
            break
        if float(row["volume"]) < 0:
            errors.append("invalid_volume")
            break
    return {
        "status": "completed" if not errors else "blocking_backtest",
        "errors": sorted(set(errors)),
        "expected_count": None,
        "actual_count": len(rows),
    }


def validate_kline_csv(csv_path: Path, report_path: Path, symbol: str = "ETHUSDC", data_type: str = "klines_1m", required_min_days: int = 1095) -> dict:
    rows = []
    with csv_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    "timestamp": int(row["open_time"]),
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row["volume"]),
                }
            )
    result = validate_candles(rows)
    timestamps = [row["timestamp"] for row in rows]
    rows_by_date = defaultdict(int)
    for ts in timestamps:
        rows_by_date[datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()] += 1
    complete_days = sum(1 for count in rows_by_date.values() if count >= 1440)
    partial_days = sorted(day.isoformat() for day, count in rows_by_date.items() if count < 1440)
    start = datetime.fromtimestamp(min(timestamps) / 1000, tz=timezone.utc).date().isoformat() if timestamps else None
    end = datetime.fromtimestamp(max(timestamps) / 1000, tz=timezone.utc).date().isoformat() if timestamps else None
    errors = list(result["errors"])
    if complete_days < required_min_days:
        errors.append("not_enough_complete_utc_days")
    quality = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "symbol": symbol,
        "data_type": data_type,
        "storage_path": str(csv_path),
        "valid": not errors,
        "blocking_backtest": bool(errors),
        "data_start": start,
        "data_end": end,
        "available_days": complete_days,
        "calendar_days_seen": len(rows_by_date),
        "required_min_days": required_min_days,
        "missing_intervals": partial_days,
        "duplicate_rows": max(0, len(timestamps) - len(set(timestamps))),
        "invalid_rows": 0,
        "warnings": [],
        "errors": sorted(set(errors)),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = report_path.with_name(f"{report_path.name}.tmp")
    tmp_path.write_text(json.dumps(quality, indent=2), encoding="utf-8")
    os.replace(tmp_path, report_path)
    return quality

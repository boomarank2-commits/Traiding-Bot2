import csv
import json
import math
import os
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path


TRADEFLOW_FIELDS = [
    "timestamp",
    "tradeflow_source",
    "tradeflow_missing",
    "trade_count",
    "taker_buy_count",
    "taker_sell_count",
    "taker_buy_volume",
    "taker_sell_volume",
    "taker_buy_pressure",
    "taker_sell_pressure",
    "buy_sell_imbalance",
    "volume_imbalance",
    "aggressive_flow",
    "tradeflow_momentum",
    "rolling_tradeflow_1m",
    "rolling_tradeflow_5m",
    "rolling_tradeflow_15m",
    "rolling_tradeflow_30m",
    "lookahead_safe",
]

MIN_POSITIVE_TRADEFLOW_COVERAGE_PCT = 80.0

TAKER_PRESSURE_FIELDS = [
    "timestamp",
    "tradeflow_source",
    "tradeflow_missing",
    "taker_buy_pressure",
    "taker_sell_pressure",
    "taker_buy_volume",
    "taker_sell_volume",
    "volume_imbalance",
    "lookahead_safe",
]


def build_tradeflow_feature_files(root: Path, symbol: str, rows: list[dict]) -> dict:
    agg_by_minute = _load_agg_trades(root / "data" / "raw" / "binance" / symbol / "agg_trades" / f"{symbol}_agg_trades.csv")
    trades_by_minute = _load_recent_trades(root / "data" / "raw" / "binance" / symbol / "trades")
    feature_rows = _build_rows(rows, agg_by_minute, trades_by_minute)

    tradeflow_path = root / "data" / "features" / symbol / "tradeflow_features" / f"{symbol}_tradeflow_features.csv"
    taker_path = root / "data" / "features" / "microstructure" / "taker_pressure_features" / f"{symbol}_taker_pressure_features.csv"
    _write_csv(tradeflow_path, TRADEFLOW_FIELDS, feature_rows)
    _write_csv(taker_path, TAKER_PRESSURE_FIELDS, [{key: row[key] for key in TAKER_PRESSURE_FIELDS} for row in feature_rows])

    report = _quality_report(symbol, feature_rows, tradeflow_path, taker_path)
    report_path = root / "reports" / "data_quality" / f"{symbol}_tradeflow_features_quality.json"
    _write_json(report_path, report)
    _update_download_status(root, report)
    return report


def merge_tradeflow_features(rows: list[dict], report: dict) -> None:
    path = Path(str(report.get("tradeflow_feature_path") or ""))
    if not path.exists():
        _mark_missing(rows)
        return
    positive_candidate_influence_allowed = bool(report.get("positive_candidate_influence_allowed"))
    by_timestamp = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for item in csv.DictReader(handle):
            by_timestamp[item["timestamp"]] = item
    numeric_fields = set(TRADEFLOW_FIELDS) - {"timestamp", "tradeflow_source", "tradeflow_missing", "lookahead_safe"}
    for row in rows:
        key = _timestamp_key(row["timestamp"])
        item = by_timestamp.get(key)
        if not item:
            _apply_missing(row)
            continue
        row["tradeflow_source"] = item.get("tradeflow_source") or "missing"
        row["tradeflow_missing"] = _to_bool(item.get("tradeflow_missing"))
        row["tradeflow_lookahead_safe"] = _to_bool(item.get("lookahead_safe"))
        for field in numeric_fields:
            row[field] = float(item.get(field) or 0) if positive_candidate_influence_allowed else 0.0
        row["tradeflow_diagnostic_only"] = not positive_candidate_influence_allowed
        row["tradeflow_usable"] = positive_candidate_influence_allowed


def _build_rows(rows: list[dict], agg_by_minute: dict[int, dict], trades_by_minute: dict[int, dict]) -> list[dict]:
    result = []
    rolling_windows = {1: deque(), 5: deque(), 15: deque(), 30: deque()}
    previous_5m = 0.0
    for row in rows:
        minute_ms = _minute_ms(row["timestamp"])
        source = "agg_trades" if minute_ms in agg_by_minute else ("trades" if minute_ms in trades_by_minute else "missing")
        aggregate = agg_by_minute.get(minute_ms) or trades_by_minute.get(minute_ms) or _empty_aggregate()
        total_volume = aggregate["taker_buy_volume"] + aggregate["taker_sell_volume"]
        trade_count = aggregate["taker_buy_count"] + aggregate["taker_sell_count"]
        if total_volume > 0:
            taker_buy_pressure = aggregate["taker_buy_volume"] / total_volume
            taker_sell_pressure = aggregate["taker_sell_volume"] / total_volume
            volume_imbalance = (aggregate["taker_buy_volume"] - aggregate["taker_sell_volume"]) / total_volume
        else:
            taker_buy_pressure = 0.0
            taker_sell_pressure = 0.0
            volume_imbalance = 0.0
        buy_sell_imbalance = ((aggregate["taker_buy_count"] - aggregate["taker_sell_count"]) / trade_count) if trade_count else 0.0
        aggressive_flow = volume_imbalance * math.log1p(total_volume)
        for minutes, window in rolling_windows.items():
            window.append((minute_ms, volume_imbalance))
            cutoff = minute_ms - (minutes - 1) * 60_000
            while window and window[0][0] < cutoff:
                window.popleft()
        rolling = {minutes: _avg(value for _ts, value in window) for minutes, window in rolling_windows.items()}
        tradeflow_momentum = rolling[1] - previous_5m
        previous_5m = rolling[5]
        result.append(
            {
                "timestamp": _timestamp_key(row["timestamp"]),
                "tradeflow_source": source,
                "tradeflow_missing": source == "missing",
                "trade_count": trade_count,
                "taker_buy_count": aggregate["taker_buy_count"],
                "taker_sell_count": aggregate["taker_sell_count"],
                "taker_buy_volume": round(aggregate["taker_buy_volume"], 12),
                "taker_sell_volume": round(aggregate["taker_sell_volume"], 12),
                "taker_buy_pressure": round(taker_buy_pressure, 8),
                "taker_sell_pressure": round(taker_sell_pressure, 8),
                "buy_sell_imbalance": round(buy_sell_imbalance, 8),
                "volume_imbalance": round(volume_imbalance, 8),
                "aggressive_flow": round(aggressive_flow, 8),
                "tradeflow_momentum": round(tradeflow_momentum, 8),
                "rolling_tradeflow_1m": round(rolling[1], 8),
                "rolling_tradeflow_5m": round(rolling[5], 8),
                "rolling_tradeflow_15m": round(rolling[15], 8),
                "rolling_tradeflow_30m": round(rolling[30], 8),
                "lookahead_safe": True,
            }
        )
    return result


def _load_agg_trades(path: Path) -> dict[int, dict]:
    by_minute = defaultdict(_empty_aggregate)
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            timestamp = _int_value(row.get("T"))
            quantity = _float_value(row.get("q"))
            is_buyer_maker = _to_bool(row.get("m"))
            if timestamp is None:
                continue
            aggregate = by_minute[_floor_minute(timestamp)]
            if is_buyer_maker:
                aggregate["taker_sell_count"] += 1
                aggregate["taker_sell_volume"] += quantity
            else:
                aggregate["taker_buy_count"] += 1
                aggregate["taker_buy_volume"] += quantity
    return dict(by_minute)


def _load_recent_trades(folder: Path) -> dict[int, dict]:
    by_minute = defaultdict(_empty_aggregate)
    if not folder.exists():
        return {}
    for path in sorted(folder.glob("*.json"), key=lambda item: item.stat().st_mtime):
        if path.name.endswith("_latest.json"):
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, list):
            continue
        for row in payload:
            timestamp = _int_value(row.get("time"))
            quantity = _float_value(row.get("qty"))
            is_buyer_maker = _to_bool(row.get("isBuyerMaker"))
            if timestamp is None:
                continue
            aggregate = by_minute[_floor_minute(timestamp)]
            if is_buyer_maker:
                aggregate["taker_sell_count"] += 1
                aggregate["taker_sell_volume"] += quantity
            else:
                aggregate["taker_buy_count"] += 1
                aggregate["taker_buy_volume"] += quantity
    return dict(by_minute)


def _quality_report(symbol: str, rows: list[dict], tradeflow_path: Path, taker_path: Path) -> dict:
    total_rows = len(rows)
    missing_rows = sum(1 for row in rows if row["tradeflow_missing"])
    covered_rows = max(0, total_rows - missing_rows)
    coverage_pct = round((covered_rows / max(total_rows, 1)) * 100, 6)
    feature_quality_valid = total_rows > 0
    tradeflow_usable = feature_quality_valid and coverage_pct >= MIN_POSITIVE_TRADEFLOW_COVERAGE_PCT
    timestamps = [row["timestamp"] for row in rows]
    duplicate_rows = max(0, len(timestamps) - len(set(timestamps)))
    source_counts = {
        "agg_trades": sum(1 for row in rows if row["tradeflow_source"] == "agg_trades"),
        "trades": sum(1 for row in rows if row["tradeflow_source"] == "trades"),
        "missing": missing_rows,
    }
    errors = []
    if duplicate_rows:
        errors.append("duplicate_feature_timestamps")
    if timestamps != sorted(timestamps):
        errors.append("feature_timestamps_not_sorted")
    if errors:
        tradeflow_usable = False
    return {
        "symbol": symbol,
        "data_type": "tradeflow_features",
        "generated_at": datetime.now(UTC).isoformat(),
        "tradeflow_feature_path": str(tradeflow_path),
        "taker_pressure_feature_path": str(taker_path),
        "data_start": timestamps[0] if timestamps else None,
        "data_end": timestamps[-1] if timestamps else None,
        "rows": total_rows,
        "missing_rows": missing_rows,
        "covered_rows": covered_rows,
        "coverage_pct": coverage_pct,
        "missing_pct": round((missing_rows / max(total_rows, 1)) * 100, 6),
        "source_counts": source_counts,
        "feature_columns": TRADEFLOW_FIELDS,
        "lookahead_safe": True,
        "missing_values_are_neutral": not tradeflow_usable,
        "tradeflow_usable": tradeflow_usable,
        "tradeflow_diagnostic_only": not tradeflow_usable,
        "diagnostic_only": not tradeflow_usable,
        "positive_candidate_influence_allowed": tradeflow_usable,
        "min_positive_coverage_pct": MIN_POSITIVE_TRADEFLOW_COVERAGE_PCT,
        "included_in_backtest": total_rows > 0 and not errors,
        "reason_if_not_included": None if total_rows > 0 and not errors else "feature_quality_errors_or_empty",
        "reason_if_diagnostic_only": None if tradeflow_usable else "tradeflow_coverage_below_minimum_for_positive_candidate_influence",
        "errors": errors,
    }


def _update_download_status(root: Path, report: dict) -> None:
    status_path = root / "reports" / "data_quality" / "download_status.json"
    if not status_path.exists():
        return
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    items = status.get("items", [])
    rows = int(report.get("rows") or 0)
    missing_rows = int(report.get("missing_rows") or 0)
    complete_days = _complete_days_from_rows(rows)
    for data_type, storage_path in {
        "microstructure_features": root / "data" / "features" / "microstructure",
        "tradeflow_features": root / "data" / "features" / "ETHUSDC" / "tradeflow_features",
        "taker_pressure_features": root / "data" / "features" / "microstructure" / "taker_pressure_features",
    }.items():
        item = _find_item(items, data_type)
        if item is None:
            continue
        item.update(
            {
                "status": "current" if report.get("included_in_backtest") else "optional_missing",
                "storage_path": str(storage_path),
                "last_download_at": report.get("generated_at"),
                "data_start": report.get("data_start"),
                "data_end": report.get("data_end"),
                "data_age_days": 0,
                "update_required": False,
                "progress_pct": 100 if report.get("included_in_backtest") else 0,
                "available_days": complete_days,
                "included_in_backtest": bool(report.get("included_in_backtest")),
                "error": None if report.get("included_in_backtest") else report.get("reason_if_not_included"),
                "feature_rows": rows,
                "feature_missing_rows": missing_rows,
                "feature_coverage_pct": report.get("coverage_pct"),
                "diagnostic_only": report.get("diagnostic_only"),
                "tradeflow_usable": report.get("tradeflow_usable"),
                "positive_candidate_influence_allowed": report.get("positive_candidate_influence_allowed"),
                "reason_if_diagnostic_only": report.get("reason_if_diagnostic_only"),
            }
        )
    status["items"] = items
    status["last_update_at"] = datetime.now(UTC).isoformat()
    _write_json(status_path, status)


def _find_item(items: list[dict], data_type: str) -> dict | None:
    for item in items:
        if item.get("data_type") == data_type:
            return item
    return None


def _complete_days_from_rows(rows: int) -> int:
    return rows // 1440


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    with tmp_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp_path, path)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def _mark_missing(rows: list[dict]) -> None:
    for row in rows:
        _apply_missing(row)


def _apply_missing(row: dict) -> None:
    row["tradeflow_source"] = "missing"
    row["tradeflow_missing"] = True
    row["tradeflow_lookahead_safe"] = True
    row["tradeflow_diagnostic_only"] = True
    row["tradeflow_usable"] = False
    for field in set(TRADEFLOW_FIELDS) - {"timestamp", "tradeflow_source", "tradeflow_missing", "lookahead_safe"}:
        row[field] = 0.0


def _empty_aggregate() -> dict:
    return {
        "taker_buy_count": 0,
        "taker_sell_count": 0,
        "taker_buy_volume": 0.0,
        "taker_sell_volume": 0.0,
    }


def _minute_ms(value: datetime) -> int:
    return _floor_minute(int(value.timestamp() * 1000))


def _floor_minute(timestamp_ms: int) -> int:
    return timestamp_ms - (timestamp_ms % 60_000)


def _timestamp_key(value: datetime) -> str:
    return value.astimezone(UTC).replace(second=0, microsecond=0).isoformat()


def _avg(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def _int_value(value) -> int | None:
    if value in (None, ""):
        return None
    return int(float(value))


def _float_value(value) -> float:
    if value in (None, ""):
        return 0.0
    return float(value)


def _to_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}

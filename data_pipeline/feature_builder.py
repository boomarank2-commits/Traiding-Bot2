import json
import os
from bisect import bisect_right
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from data_pipeline.downloader import read_download_status, write_download_status


def build_features(candles: Iterable[Mapping], context: Mapping[str, Iterable[Mapping]] | None = None) -> list[dict]:
    rows = [dict(row) for row in candles]
    all_closes = [float(row["close"]) for row in rows]
    all_volumes = [float(row["volume"]) for row in rows]
    close_prefix = [0.0]
    volume_prefix = [0.0]
    for close in all_closes:
        close_prefix.append(close_prefix[-1] + close)
    for volume in all_volumes:
        volume_prefix.append(volume_prefix[-1] + volume)
    for index, row in enumerate(rows):
        closes = [float(r["close"]) for r in rows[max(0, index - 9) : index + 1]]
        row["sma_10"] = sum(closes) / len(closes)
        for minutes, key in [(5, "5m"), (15, "15m"), (30, "30m"), (60, "1h")]:
            window = rows[max(0, index - minutes + 1) : index + 1]
            window_closes = [float(r["close"]) for r in window]
            window_volumes = [float(r["volume"]) for r in window]
            first_close = window_closes[0] if window_closes else float(row["close"])
            last_close = window_closes[-1] if window_closes else float(row["close"])
            high = max(float(r["high"]) for r in window) if window else float(row["high"])
            low = min(float(r["low"]) for r in window) if window else float(row["low"])
            row[f"ret_{key}"] = (last_close / first_close - 1.0) if first_close else 0.0
            row[f"range_{key}"] = ((high - low) / last_close) if last_close else 0.0
            row[f"sma_{key}"] = sum(window_closes) / len(window_closes) if window_closes else last_close
            row[f"volume_sum_{key}"] = sum(window_volumes)
        for minutes, key in [(1440, "1d"), (4320, "3d"), (10080, "7d"), (20160, "14d"), (43200, "30d")]:
            start = max(0, index - minutes + 1)
            length = index - start + 1
            first_close = all_closes[start] if all_closes else float(row["close"])
            last_close = all_closes[index] if all_closes else float(row["close"])
            row[f"ret_{key}"] = (last_close / first_close - 1.0) if first_close else 0.0
            row[f"sma_{key}"] = (close_prefix[index + 1] - close_prefix[start]) / length if length else last_close
            row[f"volume_sum_{key}"] = volume_prefix[index + 1] - volume_prefix[start]
        close = float(row["close"])
        ret_1d = float(row.get("ret_1d", 0) or 0)
        ret_7d = float(row.get("ret_7d", 0) or 0)
        ret_30d = float(row.get("ret_30d", 0) or 0)
        sma_7d = float(row.get("sma_7d", close) or close)
        sma_30d = float(row.get("sma_30d", close) or close)
        if index < 1440:
            regime = "htf_warmup"
            bias = "block"
        elif index >= 10080 and ret_7d < -0.06 and close < sma_7d:
            regime = "weekly_downtrend"
            bias = "rebound_only"
        elif index >= 43200 and ret_30d > 0.03 and ret_7d > 0.015 and close > sma_7d and close > sma_30d:
            regime = "weekly_uptrend"
            bias = "long"
        elif ret_1d > 0.025 and ret_7d > -0.02:
            regime = "daily_breakout"
            bias = "long"
        elif index >= 10080 and close > sma_7d and ret_7d > 0.005:
            regime = "daily_trend"
            bias = "long"
        elif index >= 10080 and abs(ret_7d) <= 0.02:
            regime = "weekly_range"
            bias = "caution"
        else:
            regime = "htf_unclear"
            bias = "block"
        row["higher_timeframe_regime"] = regime
        row["higher_timeframe_trade_bias"] = bias
    if context:
        _apply_market_context(rows, context)
    return rows


def write_feature_artifacts(root: Path, symbol: str, rows: list[dict], context_sources: Mapping[str, Iterable[Mapping]] | None = None) -> dict:
    """Persist compact quality artifacts for generated in-memory feature groups."""
    generated_at = datetime.now(UTC).isoformat()
    feature_keys = sorted(key for key in (rows[-1].keys() if rows else []) if key not in {"timestamp", "symbol", "open", "high", "low", "close", "volume"})
    data_start = rows[0]["timestamp"].isoformat() if rows else None
    data_end = rows[-1]["timestamp"].isoformat() if rows else None
    available_days = len({row["timestamp"].date() for row in rows if row.get("timestamp")}) if rows else 0
    context_sources = context_sources or {}
    btc_missing = sum(1 for row in rows if row.get("btc_context_missing"))
    ethbtc_missing = sum(1 for row in rows if row.get("ethbtc_context_missing"))
    total_rows = max(len(rows), 1)
    has_context_features = any(key.startswith("btc_") or key.startswith("ethbtc_") for key in feature_keys)

    final_dir = root / "data" / "features" / symbol / "final_feature_matrix"
    context_dir = root / "data" / "features" / "market_context" / "context_quality"
    final_path = final_dir / f"{symbol}_final_feature_matrix_quality.json"
    context_path = context_dir / f"{symbol}_market_context_features_quality.json"

    final_report = {
        "symbol": symbol,
        "data_type": "derived_timeframes",
        "generated_at": generated_at,
        "artifact_path": str(final_path),
        "artifact_kind": "feature_quality_manifest",
        "full_matrix_persisted": False,
        "full_matrix_persisted_reason": "avoid_large_duplicate_cache; backtest uses same generated rows in memory and records this manifest",
        "rows": len(rows),
        "feature_count": len(feature_keys),
        "feature_columns": feature_keys,
        "data_start": data_start,
        "data_end": data_end,
        "available_days": available_days,
        "included_in_backtest": bool(rows),
        "lookahead_safe": True,
    }
    context_report = {
        "symbol": symbol,
        "data_type": "market_context_features",
        "generated_at": generated_at,
        "artifact_path": str(context_path),
        "artifact_kind": "feature_quality_manifest",
        "source_symbols": sorted(context_sources.keys()),
        "rows": len(rows),
        "data_start": data_start,
        "data_end": data_end,
        "available_days": available_days if has_context_features else 0,
        "included_in_backtest": has_context_features and bool(rows),
        "btc_context_missing_rows": btc_missing,
        "ethbtc_context_missing_rows": ethbtc_missing,
        "btc_context_available_pct": round((total_rows - btc_missing) / total_rows * 100, 6),
        "ethbtc_context_available_pct": round((total_rows - ethbtc_missing) / total_rows * 100, 6),
        "missing_context_is_never_positive_confirmation": True,
        "lookahead_safe": True,
    }
    _write_json(final_path, final_report)
    _write_json(context_path, context_report)
    _update_feature_download_status(root, final_report, context_report)
    return {"derived_timeframes": final_report, "market_context_features": context_report}


def _apply_market_context(rows: list[dict], context: Mapping[str, Iterable[Mapping]]) -> None:
    btc_rows = list(context.get("BTCUSDC") or [])
    ethbtc_rows = list(context.get("ETHBTC") or [])
    _apply_context_series(rows, btc_rows, "btc")
    _apply_context_series(rows, ethbtc_rows, "ethbtc")
    for row in rows:
        btc_15m = float(row.get("btc_ret_15m", 0) or 0)
        btc_1h = float(row.get("btc_ret_1h", 0) or 0)
        btc_1d = float(row.get("btc_ret_1d", 0) or 0)
        ethbtc_15m = float(row.get("ethbtc_ret_15m", 0) or 0)
        ethbtc_1h = float(row.get("ethbtc_ret_1h", 0) or 0)
        ethbtc_1d = float(row.get("ethbtc_ret_1d", 0) or 0)
        row["btc_alignment"] = bool(not row.get("btc_context_missing") and btc_15m > -0.002 and btc_1h > -0.004 and btc_1d > -0.025)
        row["ethbtc_alignment"] = bool(not row.get("ethbtc_context_missing") and ethbtc_15m > -0.0015 and ethbtc_1h > -0.003 and ethbtc_1d > -0.02)
        row["market_context_allowed"] = bool(row["btc_alignment"] and row["ethbtc_alignment"])


def _apply_context_series(rows: list[dict], context_rows: list[dict], prefix: str) -> None:
    if not context_rows:
        for row in rows:
            row[f"{prefix}_context_missing"] = True
            for key in ("5m", "15m", "30m", "1h", "1d", "7d", "14d", "30d"):
                row[f"{prefix}_ret_{key}"] = 0.0
        return
    context_rows = sorted(context_rows, key=lambda item: item["timestamp"])
    timestamps = [item["timestamp"] for item in context_rows]
    closes = [float(item["close"]) for item in context_rows]
    for row in rows:
        context_index = bisect_right(timestamps, row["timestamp"]) - 1
        if context_index < 0:
            row[f"{prefix}_context_missing"] = True
            for key in ("5m", "15m", "30m", "1h", "1d", "7d", "14d", "30d"):
                row[f"{prefix}_ret_{key}"] = 0.0
            continue
        row[f"{prefix}_context_missing"] = False
        last_close = closes[context_index]
        for minutes, key in [(5, "5m"), (15, "15m"), (30, "30m"), (60, "1h"), (1440, "1d"), (10080, "7d"), (20160, "14d"), (43200, "30d")]:
            start_index = max(0, context_index - minutes + 1)
            first_close = closes[start_index]
            row[f"{prefix}_ret_{key}"] = (last_close / first_close - 1.0) if first_close else 0.0


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def _update_feature_download_status(root: Path, final_report: dict, context_report: dict) -> None:
    status_path = root / "reports" / "data_quality" / "download_status.json"
    status = read_download_status(status_path)
    if not status:
        return
    reports = {
        "derived_timeframes": final_report,
        "market_context_features": context_report,
    }
    items = []
    seen = set()
    for item in status.get("items", []):
        data_type = item.get("data_type")
        report = reports.get(data_type)
        if report:
            item = _feature_status_item(item, report)
            seen.add(data_type)
        items.append(item)
    for data_type, report in reports.items():
        if data_type not in seen:
            items.append(_feature_status_item({"data_type": data_type}, report))
    status["items"] = items
    status["last_update_at"] = datetime.now(UTC).isoformat()
    status["completed_items"] = sum(1 for item in items if item.get("included_in_backtest") and item.get("status") in {"current", "completed", "present"})
    status["overall_progress_pct"] = int(sum(int(item.get("progress_pct") or 0) for item in items) / max(len(items), 1))
    write_download_status(status_path, status)


def _feature_status_item(existing: dict, report: dict) -> dict:
    data_type = report["data_type"]
    required_days = int(existing.get("required_min_days") or 1095)
    available_days = int(report.get("available_days") or 0)
    included = bool(report.get("included_in_backtest")) and available_days >= required_days
    return {
        **existing,
        "data_name": existing.get("data_name") or data_type,
        "symbol": report.get("symbol") or existing.get("symbol") or "ETHUSDC",
        "market_symbol": existing.get("market_symbol") or "ETHUSDC",
        "data_type": data_type,
        "role": "derived_features",
        "required": False,
        "status": "current" if included else "optional_missing",
        "storage_path": str(Path(str(report["artifact_path"])).parent),
        "last_download_at": report.get("generated_at"),
        "data_start": report.get("data_start"),
        "data_end": report.get("data_end"),
        "data_age_days": 0,
        "update_required": False,
        "progress_pct": 100 if included else 0,
        "available_days": available_days,
        "required_min_days": required_days,
        "included_in_backtest": included,
        "live_collected": False,
        "error": None if included else "feature_artifact_not_generated_or_no_context",
        "feature_rows": report.get("rows"),
        "feature_count": report.get("feature_count"),
        "artifact_path": report.get("artifact_path"),
        "artifact_kind": report.get("artifact_kind"),
        "lookahead_safe": report.get("lookahead_safe"),
    }

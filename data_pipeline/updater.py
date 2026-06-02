from __future__ import annotations

import threading
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from pathlib import Path

from data_pipeline.data_catalog import DOWNLOAD_DATA_TYPES
from data_pipeline.downloader import (
    DownloadRequest,
    download_binance_agg_trades,
    download_binance_book_ticker,
    download_binance_exchange_info,
    download_binance_klines,
    download_binance_orderbook_snapshot,
    download_binance_recent_trades,
    read_download_status,
    write_fee_reference,
    write_download_status,
)
from data_pipeline.validator import validate_kline_csv


def update_required(last_download: datetime | None, max_age_days: int = 7) -> bool:
    if last_download is None:
        return True
    age = datetime.now(UTC) - last_download.astimezone(UTC)
    return age >= timedelta(days=max_age_days)


def update_and_validate(request: DownloadRequest, report_path) -> dict:
    csv_path = download_binance_klines(request)
    return validate_kline_csv(csv_path, report_path)


def refresh_backtest_data(root: Path, config: dict, max_age_days: int = 7, refresh_optional_live: bool = True) -> dict:
    now = datetime.now(UTC)
    status_path = root / "reports" / "data_quality" / "download_status.json"
    quality_path = root / "reports" / "data_quality" / f"{config['symbol']}_data_quality.json"
    current_status = read_download_status(status_path)
    existing_items = {item.get("data_type"): item for item in current_status.get("items", [])}
    total_types = len(DOWNLOAD_DATA_TYPES)
    state_lock = threading.RLock()
    state_items: dict[str, dict] = {}
    changed = False
    kline_quality = None
    completed_items = 0
    current_signal = {"active_type": None, "stage_status": "download_running"}
    stop_heartbeat = threading.Event()

    for spec in DOWNLOAD_DATA_TYPES:
        previous_item = existing_items.get(spec["data_type"])
        seeded = _seed_state_item(root, spec, previous_item)
        state_items[spec["data_type"]] = seeded

    def publish(active_type: str | None, stage_status: str) -> None:
        with state_lock:
            payload_items = [dict(item) for item in state_items.values()]
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "last_update_at": datetime.now(UTC).isoformat(),
                    "symbol": config["symbol"],
                    "overall_status": stage_status,
                    "blocking_backtest": _blocking_backtest(payload_items),
                    "items": payload_items,
                    "active_data_type": active_type,
                    "overall_progress_pct": _overall_progress_pct(payload_items),
                    "completed_items": _ready_items_count(payload_items),
                    "total_items": total_types,
                },
            )

    def update_item(data_type: str, **updates) -> None:
        with state_lock:
            state_items[data_type].update(updates)
            current_signal["active_type"] = data_type
            current_signal["stage_status"] = updates.get("status", state_items[data_type]["status"])
        publish(data_type, updates.get("status", state_items[data_type]["status"]))

    def mark_completed(data_type: str, item: dict, did_change: bool = True) -> None:
        nonlocal completed_items, changed
        with state_lock:
            state_items[data_type] = item
            completed_items += 1
            current_signal["active_type"] = data_type
            current_signal["stage_status"] = "validation_running"
        if did_change:
            changed = True
        publish(data_type, "validation_running")

    def mark_skipped(data_type: str) -> None:
        nonlocal completed_items
        with state_lock:
            completed_items += 1
            current_signal["active_type"] = data_type
            current_signal["stage_status"] = "current"
        publish(data_type, "current")

    def heartbeat() -> None:
        while not stop_heartbeat.wait(1):
            with state_lock:
                payload_items = [dict(item) for item in state_items.values()]
                active_type = current_signal["active_type"]
                stage_status = current_signal["stage_status"]
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "last_update_at": datetime.now(UTC).isoformat(),
                    "symbol": config["symbol"],
                    "overall_status": stage_status,
                    "blocking_backtest": _blocking_backtest(payload_items),
                    "items": payload_items,
                    "active_data_type": active_type,
                    "overall_progress_pct": _overall_progress_pct(payload_items),
                    "completed_items": _ready_items_count(payload_items),
                    "total_items": total_types,
                },
            )

    heartbeat_thread = threading.Thread(target=heartbeat, daemon=True)
    heartbeat_thread.start()

    try:
        download_specs = [
            spec
            for spec in DOWNLOAD_DATA_TYPES
            if _needs_refresh(state_items[spec["data_type"]], max_age_days)
            and (refresh_optional_live or spec["required"] or spec["historical"])
        ]

        for spec in download_specs:
            update_item(spec["data_type"], status="download_running", progress_pct=1, update_required=True, error=None)
        for spec in DOWNLOAD_DATA_TYPES:
            if spec not in download_specs:
                mark_skipped(spec["data_type"])

        with ThreadPoolExecutor(max_workers=max(1, len(download_specs))) as executor:
            futures = {}
            for spec in download_specs:
                data_type = spec["data_type"]
                previous_item = existing_items.get(data_type)
                if spec.get("kind") == "klines":
                    futures[executor.submit(
                        _refresh_klines_parallel,
                        root,
                        config,
                        spec,
                        status_path,
                        previous_item,
                        max_age_days,
                        lambda pct, rows, path, dt=data_type: update_item(dt, status="download_running", progress_pct=pct, rows=rows, storage_path=str(path)),
                    )] = data_type
                elif data_type == "exchange_info":
                    futures[executor.submit(_refresh_exchange_info, root, config, previous_item, max_age_days)] = data_type
                elif data_type == "agg_trades":
                    futures[executor.submit(
                        _refresh_agg_trades,
                        root,
                        config,
                        previous_item,
                        max_age_days,
                        lambda pct, rows, path, dt=data_type: update_item(dt, status="download_running", progress_pct=pct, rows=rows, storage_path=str(path)),
                    )] = data_type
                elif data_type == "trades":
                    futures[executor.submit(_refresh_recent_snapshot, root, config, previous_item, max_age_days, spec, "trades", "trades")] = data_type
                elif data_type == "book_ticker":
                    futures[executor.submit(_refresh_recent_snapshot, root, config, previous_item, max_age_days, spec, "book_ticker", "book_ticker")] = data_type
                elif data_type == "orderbook_snapshots":
                    futures[executor.submit(_refresh_recent_snapshot, root, config, previous_item, max_age_days, spec, "orderbook_snapshots", "orderbook_snapshot")] = data_type
                elif data_type == "fee_reference":
                    futures[executor.submit(_refresh_fee_reference, root, config, previous_item, max_age_days, spec)] = data_type
                else:
                    futures[executor.submit(_refresh_passive_item, root, spec, previous_item, max_age_days)] = data_type
            for future in as_completed(futures):
                data_type = futures[future]
                item, quality = future.result()
                if data_type == "klines_1m":
                    kline_quality = quality
                    item = {**item, "progress_pct": 100, "status": "current", "update_required": False}
                state_items[data_type] = item
                mark_completed(data_type, item, did_change=bool(quality))

        if any(
            item.get("required")
            and (item.get("status") != "current" or int(item.get("progress_pct") or 0) < 100)
            for item in state_items.values()
        ):
            publish(None, "failed")
            raise ValueError("Nicht alle Kern-Pflichtdaten sind bei 100 Prozent; Backtest startet nicht")
        if _blocking_backtest([dict(item) for item in state_items.values()]):
            publish(None, "failed")
            raise ValueError("Nicht alle Kern-Pflichtdaten haben ihren Sollzustand erreicht; normaler Backtest startet nicht")

        with state_lock:
            payload_items = [dict(item) for item in state_items.values()]
        write_download_status(
            status_path,
            {
                "generated_at": now.isoformat(),
                "last_update_at": datetime.now(UTC).isoformat(),
                "symbol": config["symbol"],
                "overall_status": "current",
                "blocking_backtest": False,
                "items": payload_items,
                "active_data_type": None,
                "overall_progress_pct": _overall_progress_pct(payload_items),
                "completed_items": _ready_items_count(payload_items),
                "total_items": total_types,
            },
        )

        result = {
            "refreshed": changed,
            "csv_path": str(_kline_csv_path(root, config)),
            "quality_path": str(quality_path),
            "status_path": str(status_path),
            "items": payload_items,
            "reason": "refreshed" if changed else "fresh_enough",
        }
        if kline_quality is not None:
            result["quality"] = kline_quality
        return result
    finally:
        stop_heartbeat.set()
        heartbeat_thread.join(timeout=1)


def _needs_refresh(item: dict, max_age_days: int) -> bool:
    if not item:
        return True
    last_download_at = _parse_datetime(item.get("last_download_at"))
    if (
        not item.get("required")
        and item.get("status") != "failed"
        and not str(item.get("data_type") or "").endswith("_klines_1m")
        and int(item.get("available_days") or 0) > 0
        and last_download_at is not None
        and not update_required(last_download_at, max_age_days=max_age_days)
    ):
        if item.get("included_in_backtest") and item.get("status") not in {"current", "completed", "present"}:
            return True
        return False
    if not item.get("required") and item.get("live_collected"):
        if last_download_at is not None:
            return update_required(last_download_at, max_age_days=max_age_days)
    if item.get("status") not in {"current", "completed", "present"}:
        return True
    return update_required(last_download_at, max_age_days=max_age_days)


def _seed_state_item(root: Path, spec: dict, previous_item: dict | None) -> dict:
    item = _normalized_item(previous_item, root, spec["data_type"], spec["required"], spec["required_min_days"], spec["historical"])
    if previous_item:
        item.update(previous_item)
    item["symbol"] = "ETHUSDC"
    item["market_symbol"] = spec.get("market_symbol", "ETHUSDC")
    item["data_name"] = spec["data_name"]
    item["data_type"] = spec["data_type"]
    item["role"] = spec.get("role", "trade_market")
    item["required"] = spec["required"]
    item["required_min_days"] = spec["required_min_days"]
    item["live_collected"] = not spec["historical"]
    if spec["data_type"] == "klines_1m":
        complete_days = _kline_complete_days(root, item["symbol"])
        if complete_days is not None:
            item["available_days"] = complete_days
    elif spec.get("kind") == "klines":
        complete_days = _kline_complete_days(root, spec.get("market_symbol", "ETHUSDC"))
        if complete_days is not None:
            item["available_days"] = complete_days
    _apply_readiness(item)
    return item


def _write_stage_status(
    status_path: Path,
    symbol: str,
    items_by_type: dict[str, dict],
    active_type: str | None,
    stage_status: str,
    progress_pct: int,
    completed_items: int,
    total_items: int,
) -> None:
    staged_items = []
    for data_type, item in items_by_type.items():
        staged = dict(item)
        if active_type and data_type == active_type:
            staged["status"] = stage_status
            staged["progress_pct"] = progress_pct
            staged["update_required"] = True
        staged_items.append(staged)
    overall_progress_pct = int((completed_items / max(total_items, 1)) * 100)
    write_download_status(
        status_path,
        {
            "generated_at": datetime.now(UTC).isoformat(),
            "symbol": symbol,
            "overall_status": stage_status,
            "blocking_backtest": True,
            "items": staged_items,
            "active_data_type": active_type,
            "overall_progress_pct": overall_progress_pct,
            "completed_items": completed_items,
            "total_items": total_items,
        },
    )


def _refresh_klines_parallel(
    root: Path,
    config: dict,
    spec: dict,
    status_path: Path,
    previous_item: dict | None,
    max_age_days: int,
    on_progress=None,
) -> tuple[dict, dict | None]:
    market_symbol = spec.get("market_symbol", config["symbol"])
    data_type = spec["data_type"]
    csv_path = _kline_csv_path(root, {"symbol": market_symbol, "timeframe": config["timeframe"]})
    quality_path = root / "reports" / "data_quality" / f"{market_symbol}_{data_type}_quality.json"
    required_days = int(spec.get("required_min_days") or (config.get("backtest") or {}).get("window_days") or 1095)
    download_days = required_days + 3 if data_type != "klines_1m" else required_days
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    complete_days = _kline_complete_days(root, market_symbol)
    should_refresh = (
        not csv_path.exists()
        or complete_days is None
        or complete_days < required_days
        or update_required(last_download_at, max_age_days=max_age_days)
        or not previous_item
        or previous_item.get("status") not in {"current", "completed", "present"}
    )
    if not should_refresh:
        item = _normalized_item(previous_item, root, data_type, required=bool(spec["required"]), required_min_days=required_days)
        item["data_name"] = spec["data_name"]
        item["market_symbol"] = market_symbol
        item["role"] = spec.get("role", "trade_market")
        item["available_days"] = complete_days
        item["included_in_backtest"] = True
        item["status"] = "current"
        item["update_required"] = False
        return item, None

    request = DownloadRequest(
        symbol=market_symbol,
        timeframe=config["timeframe"],
        target_path=csv_path.parent,
        days=download_days,
        status_path=status_path,
        write_status=False,
    )
    written_path = download_binance_klines(request, on_progress=on_progress)
    quality = validate_kline_csv(written_path, quality_path, symbol=market_symbol, data_type=data_type, required_min_days=required_days)
    item = {
        "data_name": spec["data_name"],
        "symbol": config["symbol"],
        "market_symbol": market_symbol,
        "data_type": data_type,
        "role": spec.get("role", "trade_market"),
        "required": bool(spec["required"]),
        "status": "current",
        "storage_path": str(csv_path.parent),
        "last_download_at": datetime.now(UTC).isoformat(),
        "data_start": quality.get("data_start"),
        "data_end": quality.get("data_end"),
        "data_age_days": 0,
        "update_required": False,
        "progress_pct": 100,
        "available_days": int(quality.get("available_days") or 0),
        "required_min_days": required_days,
        "included_in_backtest": True,
        "live_collected": False,
        "error": None,
    }
    _apply_readiness(item)
    return item, quality


def _refresh_exchange_info(root: Path, config: dict, previous_item: dict | None, max_age_days: int) -> tuple[dict, bool]:
    target_dir = root / "data" / "raw" / "binance" / config["symbol"] / "exchange_info"
    target_file = target_dir / f"{config['symbol']}_exchange_info.json"
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    should_refresh = (
        not target_file.exists()
        or update_required(last_download_at, max_age_days=max_age_days)
        or not previous_item
        or previous_item.get("status") not in {"current", "completed", "present"}
    )
    if should_refresh:
        download_binance_exchange_info(config["symbol"], target_dir)
        last_download_at = datetime.now(UTC)
    stat = target_file.stat()
    item = {
        "data_name": "exchange_info",
        "symbol": config["symbol"],
        "market_symbol": config["symbol"],
        "data_type": "exchange_info",
        "role": "execution_rules",
        "required": True,
        "status": "current",
        "storage_path": str(target_dir),
        "last_download_at": last_download_at.isoformat() if last_download_at else datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
        "data_start": None,
        "data_end": None,
        "data_age_days": _age_days(last_download_at or datetime.fromtimestamp(stat.st_mtime, tz=UTC)),
        "update_required": False,
        "progress_pct": 100,
        "available_days": 1,
        "required_min_days": 1,
        "included_in_backtest": True,
        "live_collected": False,
        "error": None,
    }
    return item, should_refresh


def _refresh_agg_trades(root: Path, config: dict, previous_item: dict | None, max_age_days: int, on_progress=None) -> tuple[dict, bool]:
    target_dir = root / "data" / "raw" / "binance" / config["symbol"] / "agg_trades"
    csv_file = target_dir / f"{config['symbol']}_agg_trades.csv"
    latest_file = csv_file if csv_file.exists() else None
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    available_days = _csv_available_days(latest_file, "T") if latest_file else 0
    should_refresh = (
        latest_file is None
        or available_days < 7
        or update_required(last_download_at or datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC), max_age_days=max_age_days)
        or not previous_item
    )
    if should_refresh:
        download_binance_agg_trades(config["symbol"], target_dir, days=min(7, max_age_days), on_progress=on_progress)
        last_download_at = datetime.now(UTC)
        latest_file = csv_file if csv_file.exists() else None
        available_days = _csv_available_days(latest_file, "T") if latest_file else 0
    item = _snapshot_item(
        config["symbol"],
        "agg_trades",
        root,
        target_dir,
        previous_item,
        latest_file,
        required=True,
        required_min_days=7,
        live_collected=False,
        include_in_backtest=True,
    )
    item["status"] = "current" if latest_file else "missing"
    item["update_required"] = False
    item["last_download_at"] = last_download_at.isoformat() if last_download_at else item.get("last_download_at")
    item["error"] = None
    item["progress_pct"] = 100 if latest_file else 0
    item["available_days"] = available_days if latest_file else 0
    _apply_readiness(item)
    return item, should_refresh


def _refresh_fee_reference(root: Path, config: dict, previous_item: dict | None, max_age_days: int, spec: dict) -> tuple[dict, bool]:
    target_dir = root / "data" / "raw" / "binance" / config["symbol"] / spec["folder"]
    latest_file = _latest_file(target_dir)
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    should_refresh = (
        latest_file is None
        or update_required(last_download_at or datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC), max_age_days=max_age_days)
        or not previous_item
        or previous_item.get("status") not in {"current", "completed", "present"}
    )
    if should_refresh:
        write_fee_reference(
            config["symbol"],
            target_dir,
            fee_rate=float(config.get("fee_rate") or 0.001),
            slippage_bps=float(config.get("slippage_bps") or 5.0),
        )
        latest_file = _latest_file(target_dir)
        last_download_at = datetime.now(UTC)
    item = _snapshot_item(
        config["symbol"],
        spec["data_type"],
        root,
        target_dir,
        previous_item,
        latest_file,
        required=spec["required"],
        required_min_days=spec["required_min_days"],
        live_collected=False,
        include_in_backtest=True,
    )
    item["data_name"] = spec["data_name"]
    item["market_symbol"] = spec.get("market_symbol", config["symbol"])
    item["role"] = spec.get("role", "execution_rules")
    item["status"] = "current" if latest_file else ("missing" if spec["required"] else "optional_missing")
    item["last_download_at"] = last_download_at.isoformat() if last_download_at else item.get("last_download_at")
    item["available_days"] = 1 if latest_file else 0
    _apply_readiness(item)
    return item, should_refresh


def _refresh_recent_snapshot(
    root: Path,
    config: dict,
    previous_item: dict | None,
    max_age_days: int,
    spec: dict,
    downloader_kind: str,
    file_stub: str,
) -> tuple[dict, bool]:
    target_dir = root / "data" / "raw" / "binance" / config["symbol"] / spec["folder"]
    latest_file = _latest_file(target_dir)
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    should_refresh = (
        latest_file is None
        or update_required(last_download_at or datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC), max_age_days=max_age_days)
        or not previous_item
        or previous_item.get("status") not in {"current", "completed", "present"}
    )
    if should_refresh:
        if downloader_kind == "trades":
            download_binance_recent_trades(config["symbol"], target_dir)
        elif downloader_kind == "book_ticker":
            download_binance_book_ticker(config["symbol"], target_dir)
        elif downloader_kind == "orderbook_snapshots":
            download_binance_orderbook_snapshot(config["symbol"], target_dir)
        last_download_at = datetime.now(UTC)
        latest_file = _latest_file(target_dir)
    item = _snapshot_item(
        config["symbol"],
        spec["data_type"],
        root,
        target_dir,
        previous_item,
        latest_file,
        required=spec["required"],
        required_min_days=spec["required_min_days"],
        live_collected=not spec["historical"],
        include_in_backtest=True,
    )
    item["data_name"] = spec["data_name"]
    item["market_symbol"] = spec.get("market_symbol", config["symbol"])
    item["role"] = spec.get("role", "microstructure")
    item["status"] = "current" if latest_file else ("missing" if spec["required"] else "optional_missing")
    item["update_required"] = False
    item["last_download_at"] = last_download_at.isoformat() if last_download_at else item.get("last_download_at")
    item["error"] = None if latest_file else ("wird gesammelt" if not spec["historical"] else None)
    item["progress_pct"] = 100 if latest_file else 0
    item["available_days"] = _snapshot_available_days(target_dir) if latest_file else 0
    _apply_readiness(item)
    return item, should_refresh


def _refresh_passive_item(root: Path, spec: dict, previous_item: dict | None, max_age_days: int) -> tuple[dict, bool]:
    storage_path = _spec_storage_path(root, spec)
    latest_file = _latest_file(storage_path)
    last_download_at = _parse_datetime(previous_item.get("last_download_at")) if previous_item else None
    if latest_file is not None:
        file_time = datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC)
        last_download_at = last_download_at or file_time
        data_age_days = _age_days(file_time)
        update_needed = update_required(file_time, max_age_days=max_age_days)
        status = "current" if not update_needed else "outdated"
        error = None if spec["historical"] else ("wird gesammelt" if status != "current" else None)
        item = {
            "data_name": spec["data_name"],
            "symbol": "ETHUSDC",
            "market_symbol": spec.get("market_symbol", "ETHUSDC"),
            "data_type": spec["data_type"],
            "role": spec.get("role", "derived_features"),
            "required": spec["required"],
            "status": status,
            "storage_path": str(storage_path),
            "last_download_at": last_download_at.isoformat() if last_download_at else None,
            "data_start": None,
            "data_end": None,
            "data_age_days": data_age_days,
            "update_required": update_needed,
            "progress_pct": 100 if not update_needed else 50,
            "available_days": int(previous_item.get("available_days") or 0) if previous_item else 0,
            "required_min_days": spec["required_min_days"],
            "included_in_backtest": bool(previous_item.get("included_in_backtest")) if previous_item else False,
            "live_collected": not spec["historical"],
            "error": error,
        }
        _apply_readiness(item)
        return item, False

    item = _normalized_item(previous_item, root, spec["data_type"], spec["required"], spec["required_min_days"], spec["historical"])
    item["data_name"] = spec["data_name"]
    item["market_symbol"] = spec.get("market_symbol", "ETHUSDC")
    item["role"] = spec.get("role", "derived_features")
    item["storage_path"] = str(storage_path)
    item["status"] = "missing" if spec["required"] else "optional_missing"
    item["update_required"] = spec["required"]
    item["progress_pct"] = 0
    item["available_days"] = 0
    item["included_in_backtest"] = False
    item["error"] = "wird gesammelt" if not spec["historical"] else None
    return item, False


def _overall_status(items: list[dict]) -> str:
    if any(item.get("status") == "failed" for item in items):
        return "failed"
    if any(item.get("status") in {"download_running", "validation_running"} for item in items):
        return "download_running"
    if any(item.get("update_required") and item.get("required") for item in items):
        return "outdated"
    if any(item.get("status") in {"missing", "optional_missing"} and item.get("required") for item in items):
        return "missing"
    return "current"


def _blocking_backtest(items: list[dict]) -> bool:
    for item in items:
        if not item.get("required"):
            continue
        if item.get("status") not in {"current", "completed", "present"}:
            return True
        if int(item.get("progress_pct") or 0) < 100:
            return True
        if int(item.get("available_days") or 0) < int(item.get("required_min_days") or 0):
            return True
        if not item.get("included_in_backtest"):
            return True
        if item.get("update_required"):
            return True
    return False


def _overall_progress_pct(items: list[dict]) -> int:
    if not items:
        return 0
    return int(sum(int(item.get("progress_pct") or 0) for item in items) / len(items))


def _ready_items_count(items: list[dict]) -> int:
    return sum(
        1
        for item in items
        if item.get("status") in {"current", "completed", "present"}
        and int(item.get("progress_pct") or 0) >= 100
        and int(item.get("available_days") or 0) >= int(item.get("required_min_days") or 0)
        and item.get("included_in_backtest")
        and not item.get("update_required")
    )


def _normalized_item(
    previous_item: dict | None,
    root: Path,
    data_type: str,
    required: bool,
    required_min_days: int,
    historical: bool = True,
) -> dict:
    base = {
        "data_name": data_type,
        "symbol": "ETHUSDC",
        "market_symbol": previous_item.get("market_symbol") if previous_item else "ETHUSDC",
        "data_type": data_type,
        "role": previous_item.get("role") if previous_item else "trade_market",
        "required": required,
        "status": "missing" if required else "optional_missing",
        "storage_path": str(root / "data" / "raw" / "binance" / "ETHUSDC" / data_type),
        "last_download_at": None,
        "data_start": None,
        "data_end": None,
        "data_age_days": None,
        "update_required": required,
        "progress_pct": 0,
        "available_days": 0,
        "required_min_days": required_min_days,
        "included_in_backtest": False,
        "live_collected": not historical,
        "error": "wird gesammelt" if not historical else None,
    }
    if previous_item:
        base.update(previous_item)
    base["required"] = required
    base["required_min_days"] = required_min_days
    base["live_collected"] = not historical
    return base


def _snapshot_item(
    symbol: str,
    data_type: str,
    root: Path,
    storage_path: Path,
    previous_item: dict | None,
    latest_file: Path | None,
    required: bool,
    required_min_days: int,
    live_collected: bool,
    include_in_backtest: bool,
) -> dict:
    item = _normalized_item(previous_item, root, data_type, required, required_min_days, not live_collected)
    item["symbol"] = symbol
    item["storage_path"] = str(storage_path)
    item["status"] = "current" if latest_file else ("missing" if required else "optional_missing")
    item["progress_pct"] = 100 if latest_file else 0
    item["available_days"] = _snapshot_available_days(storage_path) if latest_file else 0
    item["included_in_backtest"] = include_in_backtest and bool(latest_file)
    item["live_collected"] = live_collected
    item["data_age_days"] = _age_days(datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC)) if latest_file else item.get("data_age_days")
    item["last_download_at"] = datetime.fromtimestamp(latest_file.stat().st_mtime, tz=UTC).isoformat() if latest_file else item.get("last_download_at")
    _apply_readiness(item)
    return item


def _apply_readiness(item: dict) -> None:
    required_days = int(item.get("required_min_days") or 0)
    available_days = int(item.get("available_days") or 0)
    has_minimum_days = available_days >= required_days
    if not has_minimum_days:
        item["progress_pct"] = int((available_days / max(required_days, 1)) * 100)
        item["status"] = "missing" if item.get("required") else "optional_missing"
        item["included_in_backtest"] = False
        if item.get("live_collected"):
            item["error"] = "wird gesammelt"
        else:
            item["error"] = "Mindesthistorie nicht erreicht"
        return
    item["progress_pct"] = 100
    item["status"] = "current"
    item["included_in_backtest"] = True
    item["update_required"] = False
    item["error"] = None


def _kline_csv_path(root: Path, config: dict) -> Path:
    return root / "data" / "raw" / "binance" / config["symbol"] / f"klines_{config['timeframe']}" / f"{config['symbol']}_{config['timeframe']}.csv"


def _spec_storage_path(root: Path, spec: dict) -> Path:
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


def _latest_file(storage_path: Path) -> Path | None:
    if not storage_path.exists():
        return None
    files = [path for path in storage_path.rglob("*") if path.is_file()]
    if not files:
        return None
    return max(files, key=lambda path: path.stat().st_mtime)


def _age_days(value: datetime) -> int:
    return max(0, (datetime.now(UTC) - value.astimezone(UTC)).days)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _csv_available_days(path: Path, timestamp_field: str) -> int:
    if not path.exists() or path.stat().st_size == 0:
        return 0
    dates = set()
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            value = row.get(timestamp_field)
            if value in (None, ""):
                continue
            try:
                dates.add(datetime.fromtimestamp(int(float(value)) / 1000, tz=UTC).date())
            except (TypeError, ValueError, OSError):
                continue
    return len(dates)


def _kline_complete_days(root: Path, symbol: str) -> int | None:
    path = root / "data" / "raw" / "binance" / symbol / "klines_1m" / f"{symbol}_1m.csv"
    if not path.exists() or path.stat().st_size == 0:
        return None
    counts = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            value = row.get("open_time")
            if value in (None, ""):
                continue
            try:
                day = datetime.fromtimestamp(int(float(value)) / 1000, tz=UTC).date()
            except (TypeError, ValueError, OSError):
                continue
            counts[day] = counts.get(day, 0) + 1
    return sum(1 for count in counts.values() if count >= 1440)


def _snapshot_available_days(storage_path: Path) -> int:
    if not storage_path.exists():
        return 0
    dates = set()
    for path in storage_path.glob("*.json"):
        if path.name.endswith("_latest.json"):
            continue
        dates.add(datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).date())
    return len(dates)

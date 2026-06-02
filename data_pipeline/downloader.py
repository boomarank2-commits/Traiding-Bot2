import csv
import json
import os
import socket
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import sleep


KLINE_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_asset_volume",
    "number_of_trades",
    "taker_buy_base_volume",
    "taker_buy_quote_volume",
    "ignore",
]


@dataclass(frozen=True)
class DownloadRequest:
    symbol: str
    timeframe: str
    target_path: Path
    days: int = 1095
    datatype: str = "klines"
    status_path: Path = Path("reports/data_quality/download_status.json")
    write_status: bool = True


def _request_json(url: str, timeout: int = 30, retries: int = 3, delay_seconds: float = 3.0) -> object:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (TimeoutError, socket.timeout, urllib.error.URLError, OSError) as exc:
            last_error = exc
            if attempt + 1 < retries:
                sleep(delay_seconds * (attempt + 1))
                continue
            raise
    if last_error is not None:
        raise last_error


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_download_status(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    try:
        os.replace(tmp_path, path)
    except OSError:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
        try:
            os.replace(tmp_path, path)
        except OSError:
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            try:
                tmp_path.unlink()
            except OSError:
                pass


def read_download_status(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def download_binance_klines(request: DownloadRequest, on_progress=None) -> Path:
    request.target_path.mkdir(parents=True, exist_ok=True)
    output_path = request.target_path / f"{request.symbol}_{request.timeframe}.csv"
    end = datetime.now(timezone.utc)
    requested_start_ms = int((end - timedelta(days=request.days)).timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    existing_rows = _read_csv_rows(output_path)
    existing_first_open_ms = _row_int(existing_rows[0], "open_time") if existing_rows else None
    existing_last_close_ms = _row_int(existing_rows[-1], "close_time") if existing_rows else None
    rows_written = 0
    downloaded_rows: list[dict] = []

    ranges: list[tuple[int, int]] = []
    if existing_first_open_ms is not None and requested_start_ms < existing_first_open_ms:
        ranges.append((requested_start_ms, existing_first_open_ms - 1))
    append_start_ms = max(requested_start_ms, existing_last_close_ms + 1) if existing_last_close_ms is not None else requested_start_ms
    if append_start_ms < end_ms:
        ranges.append((append_start_ms, end_ms))

    total_ms = max(sum(max(range_end - range_start, 1) for range_start, range_end in ranges), 1)
    completed_ms = 0

    for range_start_ms, range_end_ms in ranges:
        current_ms = range_start_ms
        while current_ms < range_end_ms:
            params = urllib.parse.urlencode(
                {
                    "symbol": request.symbol,
                    "interval": request.timeframe,
                    "startTime": current_ms,
                    "endTime": range_end_ms,
                    "limit": 1000,
                }
            )
            url = f"https://api.binance.com/api/v3/klines?{params}"
            batch = _request_json(url, timeout=30, retries=3, delay_seconds=3.0)
            if not batch:
                break
            for row in batch:
                downloaded_rows.append(dict(zip(KLINE_COLUMNS, row, strict=False)))
            rows_written += len(batch)
            current_ms = int(batch[-1][6]) + 1
            progress_pct = min(99, int((completed_ms + current_ms - range_start_ms) / total_ms * 100))
            if on_progress is not None:
                on_progress(progress_pct, rows_written, output_path)
            if request.write_status:
                write_download_status(
                    request.status_path,
                    _download_payload(request, output_path, "download_running", progress_pct, rows_written),
                )
        completed_ms += max(range_end_ms - range_start_ms, 1)

    if downloaded_rows or not output_path.exists():
        rows_by_open_time = {}
        for row in existing_rows + downloaded_rows:
            open_time = row.get("open_time")
            if open_time not in (None, ""):
                rows_by_open_time[int(float(open_time))] = row
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=KLINE_COLUMNS)
            writer.writeheader()
            for _open_time, row in sorted(rows_by_open_time.items()):
                writer.writerow(row)

    if on_progress is not None:
        on_progress(100, rows_written, output_path)
    if request.write_status:
        write_download_status(request.status_path, _download_payload(request, output_path, "completed", 100, rows_written))
    return output_path


def download_binance_exchange_info(symbol: str, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode({"symbol": symbol})
    url = f"https://api.binance.com/api/v3/exchangeInfo?{params}"
    payload = _request_json(url)
    output_path = target_dir / f"{symbol}_exchange_info.json"
    _write_json(output_path, payload)
    return output_path


def download_binance_agg_trades(symbol: str, target_dir: Path, days: int = 7, on_progress=None) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    output_path = target_dir / f"{symbol}_agg_trades.csv"
    end = datetime.now(timezone.utc)
    existing_last_trade_ms = _last_csv_int(output_path, "T")
    requested_start_ms = int((end - timedelta(days=days)).timestamp() * 1000)
    start_ms = max(requested_start_ms, existing_last_trade_ms + 1) if existing_last_trade_ms is not None else requested_start_ms
    end_ms = int(end.timestamp() * 1000)
    current_ms = start_ms
    total_ms = max(end_ms - start_ms, 1)
    rows_written = 0
    mode = "a" if output_path.exists() and output_path.stat().st_size > 0 else "w"
    with output_path.open(mode, newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["a", "p", "q", "f", "l", "T", "m", "M"],
        )
        if mode == "w":
            writer.writeheader()
        while current_ms < end_ms:
            params = urllib.parse.urlencode(
                {
                    "symbol": symbol,
                    "startTime": current_ms,
                    "endTime": end_ms,
                    "limit": 1000,
                }
            )
            url = f"https://api.binance.com/api/v3/aggTrades?{params}"
            batch = _request_json(url)
            if not batch:
                break
            for row in batch:
                writer.writerow(row)
            rows_written += len(batch)
            current_ms = int(batch[-1]["T"]) + 1
            progress_pct = min(99, int((current_ms - start_ms) / total_ms * 100))
            if on_progress is not None:
                on_progress(progress_pct, rows_written, output_path)
            if len(batch) < 1000:
                break
    if on_progress is not None:
        on_progress(100, rows_written, output_path)
    _write_json(
        target_dir / "download_manifest.json",
        {
            "symbol": symbol,
            "data_type": "agg_trades",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "rows": rows_written,
            "source": "api/v3/aggTrades",
        },
    )
    return output_path


def download_binance_recent_trades(symbol: str, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode({"symbol": symbol, "limit": 1000})
    url = f"https://api.binance.com/api/v3/trades?{params}"
    payload = _request_json(url)
    output_path = _timestamped_json_path(target_dir, symbol, "trades")
    _write_json(output_path, payload)
    _write_json(target_dir / f"{symbol}_trades_latest.json", payload)
    return output_path


def download_binance_book_ticker(symbol: str, target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode({"symbol": symbol})
    url = f"https://api.binance.com/api/v3/ticker/bookTicker?{params}"
    payload = _request_json(url)
    output_path = _timestamped_json_path(target_dir, symbol, "book_ticker")
    _write_json(output_path, payload)
    _write_json(target_dir / f"{symbol}_book_ticker_latest.json", payload)
    return output_path


def download_binance_orderbook_snapshot(symbol: str, target_dir: Path, limit: int = 1000) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    params = urllib.parse.urlencode({"symbol": symbol, "limit": limit})
    url = f"https://api.binance.com/api/v3/depth?{params}"
    payload = _request_json(url)
    output_path = _timestamped_json_path(target_dir, symbol, "orderbook_snapshot")
    _write_json(output_path, payload)
    _write_json(target_dir / f"{symbol}_orderbook_snapshot_latest.json", payload)
    return output_path


def write_fee_reference(symbol: str, target_dir: Path, fee_rate: float = 0.001, slippage_bps: float = 5.0) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "symbol": symbol,
        "data_type": "fee_reference",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fee_model": "static_spot_taker_default",
        "fee_rate": fee_rate,
        "slippage_bps": slippage_bps,
        "source": "local_config_default",
        "notes": [
            "Replace with account-specific Binance fee tier when API credentials are available.",
            "This file is a validated fallback so fee assumptions are explicit in reports.",
        ],
    }
    output_path = target_dir / f"{symbol}_fee_reference.json"
    _write_json(output_path, payload)
    return output_path


def _last_csv_int(path: Path, fieldname: str) -> int | None:
    if not path.exists() or path.stat().st_size == 0:
        return None
    last_value = None
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            value = row.get(fieldname)
            if value not in (None, ""):
                last_value = int(float(value))
    return last_value


def _read_csv_rows(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _row_int(row: dict | None, fieldname: str) -> int | None:
    if not row:
        return None
    value = row.get(fieldname)
    if value in (None, ""):
        return None
    return int(float(value))


def _timestamped_json_path(target_dir: Path, symbol: str, data_type: str) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    return target_dir / f"{symbol}_{data_type}_{timestamp}.json"


def _download_payload(request: DownloadRequest, output_path: Path, status: str, progress_pct: int, rows: int) -> dict:
    item_status = "current" if status == "completed" else status
    now = datetime.now(timezone.utc).isoformat()
    klines_item = {
        "data_name": "klines_1m",
        "symbol": request.symbol,
        "data_type": "klines_1m",
        "required": True,
        "status": item_status,
        "storage_path": str(output_path),
        "last_download_at": now if status == "completed" else None,
        "data_start": None,
        "data_end": None,
        "data_age_days": 0 if status == "completed" else None,
        "update_required": status != "completed",
        "progress_pct": progress_pct,
        "available_days": request.days if status == "completed" else 0,
        "required_min_days": request.days,
        "included_in_backtest": status == "completed",
        "error": None,
        "rows": rows,
    }
    return {
        "generated_at": now,
        "symbol": request.symbol,
        "overall_status": item_status,
        "blocking_backtest": status not in {"completed"},
        "items": [
            klines_item,
            _static_item(request, "agg_trades", False, request.days, True),
            _static_item(request, "trades", False, request.days, True),
            _static_item(request, "book_ticker", False, 30, False),
            _static_item(request, "orderbook_snapshots", False, 30, False),
            _static_item(request, "exchange_info", True, 1, True),
        ],
    }


def _static_item(request: DownloadRequest, data_type: str, required: bool, required_min_days: int, historical: bool) -> dict:
    return {
        "data_name": data_type,
        "symbol": request.symbol,
        "data_type": data_type,
        "required": required,
        "status": "missing" if required else "optional_missing",
        "storage_path": str(request.target_path.parent / data_type),
        "last_download_at": None,
        "data_start": None,
        "data_end": None,
        "data_age_days": None,
        "update_required": required,
        "progress_pct": 0,
        "available_days": 0,
        "required_min_days": required_min_days,
        "included_in_backtest": False,
        "error": None if historical else "wird gesammelt",
    }

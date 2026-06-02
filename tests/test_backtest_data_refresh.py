from __future__ import annotations

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
import unittest
from unittest.mock import patch

from data_pipeline.downloader import read_download_status, write_download_status
from data_pipeline.updater import _needs_refresh, _refresh_agg_trades, _refresh_passive_item, refresh_backtest_data, update_required


class BacktestDataRefreshTest(unittest.TestCase):
    def test_update_required_uses_seven_day_threshold(self) -> None:
        self.assertTrue(update_required(datetime.now(UTC) - timedelta(days=8)))
        self.assertFalse(update_required(datetime.now(UTC) - timedelta(days=6, hours=23)))

    def test_refresh_backtest_data_downloads_when_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = {"symbol": "ETHUSDC", "timeframe": "1m"}
            stale_time = (datetime.now(UTC) - timedelta(days=8)).isoformat()
            status_path = root / "reports" / "data_quality" / "download_status.json"
            status_path.parent.mkdir(parents=True, exist_ok=True)
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "symbol": "ETHUSDC",
                    "overall_status": "outdated",
                    "blocking_backtest": True,
                    "items": [
                        _status_item(root, "klines_1m", True, 1095, stale_time, False, "outdated"),
                        _status_item(root, "agg_trades", True, 7, stale_time, False, "outdated"),
                        _status_item(root, "trades", True, 1, stale_time, False, "outdated"),
                        _status_item(root, "book_ticker", False, 30, stale_time, True, "outdated"),
                        _status_item(root, "orderbook_snapshots", False, 30, stale_time, True, "outdated"),
                        _status_item(root, "exchange_info", True, 1, stale_time, False, "outdated"),
                        _status_item(root, "fee_reference", False, 1, stale_time, False, "outdated"),
                        _status_item(root, "btc_usdc_klines_1m", False, 1095, stale_time, False, "outdated", "BTCUSDC"),
                        _status_item(root, "ethbtc_klines_1m", False, 1095, stale_time, False, "outdated", "ETHBTC"),
                    ],
                },
            )

            csv_path = root / "data" / "raw" / "binance" / "ETHUSDC" / "klines_1m" / "ETHUSDC_1m.csv"
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            csv_path.write_text(
                "open_time,open,high,low,close,volume,close_time,quote_asset_volume,number_of_trades,taker_buy_base_volume,taker_buy_quote_volume,ignore\n"
                "1,1,1,1,1,1,1,1,1,1,1,0\n",
                encoding="utf-8",
            )

            def _write_csv(path: Path, filename: str) -> Path:
                path.mkdir(parents=True, exist_ok=True)
                target = path / filename
                target.write_text("{}", encoding="utf-8")
                return target

            with patch("data_pipeline.updater.download_binance_klines", return_value=csv_path) as kline_mock, patch(
                "data_pipeline.updater.validate_kline_csv",
                return_value={"valid": True, "data_start": "2025-01-01", "data_end": "2025-01-02", "available_days": 1095},
            ) as validate_mock, patch(
                "data_pipeline.updater.download_binance_agg_trades",
                side_effect=lambda symbol, target_dir, days=7, on_progress=None: _write_csv(target_dir, f"{symbol}_agg_trades.csv"),
            ) as agg_mock, patch(
                "data_pipeline.updater.download_binance_recent_trades",
                side_effect=lambda symbol, target_dir: _write_csv(target_dir, f"{symbol}_trades.json"),
            ) as trades_mock, patch(
                "data_pipeline.updater.download_binance_book_ticker",
                side_effect=lambda symbol, target_dir: _write_csv(target_dir, f"{symbol}_book_ticker.json"),
            ) as book_mock, patch(
                "data_pipeline.updater.download_binance_orderbook_snapshot",
                side_effect=lambda symbol, target_dir: _write_csv(target_dir, f"{symbol}_orderbook_snapshot.json"),
            ) as orderbook_mock, patch(
                "data_pipeline.updater.download_binance_exchange_info",
                side_effect=lambda symbol, target_dir: _write_csv(target_dir, f"{symbol}_exchange_info.json"),
            ) as exchange_mock, patch(
                "data_pipeline.updater.write_fee_reference",
                side_effect=lambda symbol, target_dir, fee_rate=0.001, slippage_bps=5.0: _write_csv(target_dir, f"{symbol}_fee_reference.json"),
            ) as fee_mock:
                with self.assertRaises(ValueError):
                    refresh_backtest_data(root, config, max_age_days=7)

            self.assertEqual(kline_mock.call_count, 3)
            self.assertEqual(validate_mock.call_count, 3)
            agg_mock.assert_called_once()
            trades_mock.assert_called_once()
            book_mock.assert_called_once()
            orderbook_mock.assert_called_once()
            exchange_mock.assert_called_once()
            fee_mock.assert_called_once()

    def test_refresh_backtest_data_skips_when_fresh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = {"symbol": "ETHUSDC", "timeframe": "1m"}
            fresh_time = datetime.now(UTC).isoformat()
            status_path = root / "reports" / "data_quality" / "download_status.json"
            status_path.parent.mkdir(parents=True, exist_ok=True)
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "symbol": "ETHUSDC",
                    "overall_status": "current",
                    "blocking_backtest": False,
                    "items": [
                        _status_item(root, "klines_1m", True, 1095, fresh_time, False, "current"),
                        _status_item(root, "agg_trades", True, 7, fresh_time, False, "current"),
                        _status_item(root, "trades", True, 1, fresh_time, False, "current"),
                        _status_item(root, "book_ticker", False, 30, fresh_time, True, "current"),
                        _status_item(root, "orderbook_snapshots", False, 30, fresh_time, True, "current"),
                        _status_item(root, "exchange_info", True, 1, fresh_time, False, "current"),
                        _status_item(root, "fee_reference", False, 1, fresh_time, False, "current"),
                        _status_item(root, "btc_usdc_klines_1m", False, 1095, fresh_time, False, "current", "BTCUSDC"),
                        _status_item(root, "ethbtc_klines_1m", False, 1095, fresh_time, False, "current", "ETHBTC"),
                    ],
                },
            )

            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "klines_1m" / "ETHUSDC_1m.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "agg_trades" / "ETHUSDC_agg_trades.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "trades" / "ETHUSDC_trades.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "book_ticker" / "ETHUSDC_book_ticker.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "orderbook_snapshots" / "ETHUSDC_orderbook_snapshot.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "exchange_info" / "ETHUSDC_exchange_info.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "fee_reference" / "ETHUSDC_fee_reference.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "BTCUSDC" / "klines_1m" / "BTCUSDC_1m.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHBTC" / "klines_1m" / "ETHBTC_1m.csv", fresh_time)

            with patch("data_pipeline.updater._kline_complete_days", return_value=1095), patch(
                "data_pipeline.updater.download_binance_klines"
            ) as kline_mock, patch(
                "data_pipeline.updater.validate_kline_csv"
            ) as validate_mock, patch("data_pipeline.updater.download_binance_agg_trades") as agg_mock, patch(
                "data_pipeline.updater.download_binance_recent_trades"
            ) as trades_mock, patch(
                "data_pipeline.updater.download_binance_book_ticker"
            ) as book_mock, patch(
                "data_pipeline.updater.download_binance_orderbook_snapshot"
            ) as orderbook_mock, patch(
                "data_pipeline.updater.download_binance_exchange_info"
            ) as exchange_mock:
                result = refresh_backtest_data(root, config, max_age_days=7)

            self.assertFalse(result["refreshed"])
            kline_mock.assert_not_called()
            validate_mock.assert_not_called()
            agg_mock.assert_not_called()
            trades_mock.assert_not_called()
            book_mock.assert_not_called()
            orderbook_mock.assert_not_called()
            exchange_mock.assert_not_called()

    def test_refresh_backtest_data_backfills_fresh_optional_partial_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = {"symbol": "ETHUSDC", "timeframe": "1m"}
            fresh_time = datetime.now(UTC).isoformat()
            status_path = root / "reports" / "data_quality" / "download_status.json"
            status_path.parent.mkdir(parents=True, exist_ok=True)
            btc_item = _status_item(root, "btc_usdc_klines_1m", False, 1095, fresh_time, False, "download_running", "BTCUSDC")
            btc_item["available_days"] = 1094
            btc_item["progress_pct"] = 99
            btc_item["included_in_backtest"] = False
            btc_item["update_required"] = False
            ethbtc_item = _status_item(root, "ethbtc_klines_1m", False, 1095, fresh_time, False, "optional_missing", "ETHBTC")
            ethbtc_item["available_days"] = 1094
            ethbtc_item["progress_pct"] = 99
            ethbtc_item["included_in_backtest"] = False
            ethbtc_item["update_required"] = False
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "symbol": "ETHUSDC",
                    "overall_status": "current",
                    "blocking_backtest": False,
                    "items": [
                        _status_item(root, "klines_1m", True, 1095, fresh_time, False, "current"),
                        _status_item(root, "agg_trades", True, 7, fresh_time, False, "current"),
                        _status_item(root, "trades", True, 1, fresh_time, False, "current"),
                        _status_item(root, "book_ticker", False, 30, fresh_time, True, "current"),
                        _status_item(root, "orderbook_snapshots", False, 30, fresh_time, True, "current"),
                        _status_item(root, "exchange_info", True, 1, fresh_time, False, "current"),
                        _status_item(root, "fee_reference", False, 1, fresh_time, False, "current"),
                        btc_item,
                        ethbtc_item,
                    ],
                },
            )

            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "klines_1m" / "ETHUSDC_1m.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "agg_trades" / "ETHUSDC_agg_trades.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "trades" / "ETHUSDC_trades.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "book_ticker" / "ETHUSDC_book_ticker.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "orderbook_snapshots" / "ETHUSDC_orderbook_snapshot.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "exchange_info" / "ETHUSDC_exchange_info.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "fee_reference" / "ETHUSDC_fee_reference.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "BTCUSDC" / "klines_1m" / "BTCUSDC_1m.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHBTC" / "klines_1m" / "ETHBTC_1m.csv", fresh_time)

            def _context_csv(request, on_progress=None) -> Path:
                target = request.target_path / f"{request.symbol}_{request.timeframe}.csv"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    "open_time,open,high,low,close,volume,close_time,quote_asset_volume,number_of_trades,taker_buy_base_volume,taker_buy_quote_volume,ignore\n"
                    "1,1,1,1,1,1,1,1,1,1,1,0\n",
                    encoding="utf-8",
                )
                return target

            with patch("data_pipeline.updater._kline_complete_days", side_effect=lambda root_arg, symbol: 1094 if symbol in {"BTCUSDC", "ETHBTC"} else 1095), patch(
                "data_pipeline.updater.download_binance_klines",
                side_effect=_context_csv,
            ) as kline_mock, patch(
                "data_pipeline.updater.validate_kline_csv",
                return_value={"valid": True, "data_start": "2023-05-23", "data_end": "2026-05-25", "available_days": 1095},
            ) as validate_mock:
                result = refresh_backtest_data(root, config, max_age_days=7)

            self.assertTrue(result["refreshed"])
            self.assertEqual(kline_mock.call_count, 2)
            self.assertEqual(validate_mock.call_count, 2)

    def test_backtest_start_can_skip_optional_live_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = {"symbol": "ETHUSDC", "timeframe": "1m"}
            fresh_time = datetime.now(UTC).isoformat()
            stale_time = (datetime.now(UTC) - timedelta(days=8)).isoformat()
            status_path = root / "reports" / "data_quality" / "download_status.json"
            status_path.parent.mkdir(parents=True, exist_ok=True)
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "symbol": "ETHUSDC",
                    "overall_status": "current",
                    "blocking_backtest": False,
                    "items": [
                        _status_item(root, "klines_1m", True, 1095, fresh_time, False, "current"),
                        _status_item(root, "agg_trades", True, 7, fresh_time, False, "current"),
                        _status_item(root, "trades", True, 1, fresh_time, False, "current"),
                        _status_item(root, "book_ticker", False, 30, stale_time, True, "optional_missing"),
                        _status_item(root, "orderbook_snapshots", False, 30, stale_time, True, "optional_missing"),
                        _status_item(root, "exchange_info", True, 1, fresh_time, False, "current"),
                        _status_item(root, "fee_reference", False, 1, fresh_time, False, "current"),
                        _status_item(root, "btc_usdc_klines_1m", False, 1095, fresh_time, False, "current", "BTCUSDC"),
                        _status_item(root, "ethbtc_klines_1m", False, 1095, fresh_time, False, "current", "ETHBTC"),
                    ],
                },
            )

            for market in ["ETHUSDC", "BTCUSDC", "ETHBTC"]:
                _touch(root / "data" / "raw" / "binance" / market / "klines_1m" / f"{market}_1m.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "agg_trades" / "ETHUSDC_agg_trades.csv", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "trades" / "ETHUSDC_trades.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "exchange_info" / "ETHUSDC_exchange_info.json", fresh_time)
            _touch(root / "data" / "raw" / "binance" / "ETHUSDC" / "fee_reference" / "ETHUSDC_fee_reference.json", fresh_time)

            with patch("data_pipeline.updater._kline_complete_days", return_value=1095), patch(
                "data_pipeline.updater.download_binance_book_ticker"
            ) as book_mock, patch(
                "data_pipeline.updater.download_binance_orderbook_snapshot"
            ) as orderbook_mock:
                result = refresh_backtest_data(root, config, max_age_days=7, refresh_optional_live=False)

            self.assertFalse(result["refreshed"])
            book_mock.assert_not_called()
            orderbook_mock.assert_not_called()
            status = read_download_status(status_path)
            self.assertFalse(status["blocking_backtest"])

    def test_agg_trades_readiness_uses_csv_not_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = {"symbol": "ETHUSDC", "timeframe": "1m"}
            target_dir = root / "data" / "raw" / "binance" / "ETHUSDC" / "agg_trades"
            target_dir.mkdir(parents=True, exist_ok=True)
            csv_path = target_dir / "ETHUSDC_agg_trades.csv"
            start = datetime(2026, 5, 1, tzinfo=UTC)
            rows = ["a,p,q,f,l,T,m,M"]
            for index in range(8):
                ts_ms = int((start + timedelta(days=index)).timestamp() * 1000)
                rows.append(f"{index},2000,0.1,{index},{index},{ts_ms},False,True")
            csv_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            manifest = target_dir / "download_manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            fresh_time = datetime.now(UTC).isoformat()
            with patch("data_pipeline.updater.download_binance_agg_trades") as agg_mock:
                item, changed = _refresh_agg_trades(
                    root,
                    config,
                    _status_item(root, "agg_trades", True, 7, fresh_time, False, "missing"),
                    max_age_days=7,
                )

            agg_mock.assert_not_called()
            self.assertFalse(changed)
            self.assertEqual(item["status"], "current")
            self.assertEqual(item["available_days"], 8)
            self.assertTrue(item["included_in_backtest"])

    def test_passive_derived_feature_readiness_repairs_inconsistent_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fresh_time = datetime.now(UTC).isoformat()
            feature_path = root / "data" / "features" / "ETHUSDC" / "final_feature_matrix" / "ETHUSDC_features.csv"
            _touch(feature_path, fresh_time)
            previous = {
                "data_name": "derived_timeframes",
                "symbol": "ETHUSDC",
                "market_symbol": "ETHUSDC",
                "data_type": "derived_timeframes",
                "role": "derived_features",
                "required": False,
                "status": "optional_missing",
                "storage_path": str(feature_path.parent),
                "last_download_at": fresh_time,
                "data_age_days": 0,
                "update_required": False,
                "progress_pct": 0,
                "available_days": 1095,
                "required_min_days": 1095,
                "included_in_backtest": True,
                "live_collected": False,
                "error": None,
            }
            spec = {
                "data_name": "derived_timeframes",
                "data_type": "derived_timeframes",
                "market_symbol": "ETHUSDC",
                "role": "derived_features",
                "folder": "final_feature_matrix",
                "required": False,
                "required_min_days": 1095,
                "historical": True,
            }

            self.assertTrue(_needs_refresh(previous, max_age_days=7))
            item, changed = _refresh_passive_item(root, spec, previous, max_age_days=7)

            self.assertFalse(changed)
            self.assertEqual(item["status"], "current")
            self.assertEqual(item["progress_pct"], 100)
            self.assertTrue(item["included_in_backtest"])
            self.assertIsNone(item["error"])

    def test_missing_passive_derived_feature_does_not_inherit_included_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fresh_time = datetime.now(UTC).isoformat()
            previous = {
                "data_name": "derived_timeframes",
                "symbol": "ETHUSDC",
                "market_symbol": "ETHUSDC",
                "data_type": "derived_timeframes",
                "role": "derived_features",
                "required": False,
                "status": "optional_missing",
                "storage_path": str(root / "data" / "features" / "ETHUSDC" / "final_feature_matrix"),
                "last_download_at": fresh_time,
                "data_age_days": 0,
                "update_required": False,
                "progress_pct": 0,
                "available_days": 1095,
                "required_min_days": 1095,
                "included_in_backtest": True,
                "live_collected": False,
                "error": None,
            }
            spec = {
                "data_name": "derived_timeframes",
                "data_type": "derived_timeframes",
                "market_symbol": "ETHUSDC",
                "role": "derived_features",
                "folder": "final_feature_matrix",
                "required": False,
                "required_min_days": 1095,
                "historical": True,
            }

            item, changed = _refresh_passive_item(root, spec, previous, max_age_days=7)

            self.assertFalse(changed)
            self.assertEqual(item["status"], "optional_missing")
            self.assertEqual(item["available_days"], 0)
            self.assertFalse(item["included_in_backtest"])


def _status_item(root: Path, data_type: str, required: bool, required_min_days: int, last_download_at: str, live_collected: bool, status: str, market_symbol: str = "ETHUSDC") -> dict:
    folder_map = {
        "klines_1m": "klines_1m",
        "agg_trades": "agg_trades",
        "trades": "trades",
        "book_ticker": "book_ticker",
        "orderbook_snapshots": "orderbook_snapshots",
        "exchange_info": "exchange_info",
        "fee_reference": "fee_reference",
        "btc_usdc_klines_1m": "klines_1m",
        "ethbtc_klines_1m": "klines_1m",
    }
    return {
        "data_name": data_type,
        "symbol": "ETHUSDC",
        "market_symbol": market_symbol,
        "data_type": data_type,
        "role": "market_context" if market_symbol != "ETHUSDC" else ("execution_rules" if data_type in {"exchange_info", "fee_reference"} else "microstructure"),
        "required": required,
        "status": status,
        "storage_path": str(root / "data" / "raw" / "binance" / market_symbol / folder_map[data_type]),
        "last_download_at": last_download_at,
        "data_start": None,
        "data_end": None,
        "data_age_days": 8 if status == "outdated" else 1,
        "update_required": status != "current",
        "progress_pct": 100,
        "available_days": required_min_days,
        "required_min_days": required_min_days,
        "included_in_backtest": not live_collected and status == "current",
        "error": None,
    }


def _touch(path: Path, timestamp: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}", encoding="utf-8")
    ts = datetime.fromisoformat(timestamp).timestamp()
    path.touch()
    import os

    os.utime(path, (ts, ts))

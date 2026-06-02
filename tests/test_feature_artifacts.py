from datetime import UTC, datetime, timedelta
from pathlib import Path
import tempfile
import unittest

from backtest.runner import _with_feature_artifact_inputs
from data_pipeline.downloader import read_download_status, write_download_status
from data_pipeline.feature_builder import build_features, write_feature_artifacts


class FeatureArtifactTest(unittest.TestCase):
    def test_generated_feature_artifacts_update_download_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status_path = root / "reports" / "data_quality" / "download_status.json"
            write_download_status(
                status_path,
                {
                    "generated_at": datetime.now(UTC).isoformat(),
                    "symbol": "ETHUSDC",
                    "overall_status": "current",
                    "blocking_backtest": False,
                    "items": [
                        _status_item("derived_timeframes", 1),
                        _status_item("market_context_features", 1),
                    ],
                },
            )
            rows = _rows(days=2)
            context = {"BTCUSDC": _rows(days=2), "ETHBTC": _rows(days=2)}
            features = build_features(rows, context)

            report = write_feature_artifacts(root, "ETHUSDC", features, context)

            self.assertTrue(Path(report["derived_timeframes"]["artifact_path"]).exists())
            self.assertTrue(Path(report["market_context_features"]["artifact_path"]).exists())
            status = read_download_status(status_path)
            items = {item["data_type"]: item for item in status["items"]}
            self.assertEqual(items["derived_timeframes"]["status"], "current")
            self.assertTrue(items["derived_timeframes"]["included_in_backtest"])
            self.assertEqual(items["market_context_features"]["status"], "current")
            self.assertTrue(items["market_context_features"]["included_in_backtest"])

    def test_feature_artifact_inputs_are_marked_used_when_artifact_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact_path = root / "data" / "features" / "ETHUSDC" / "final_feature_matrix" / "manifest.json"
            artifact_path.parent.mkdir(parents=True)
            artifact_path.write_text("{}", encoding="utf-8")
            result = _with_feature_artifact_inputs(
                [{"data_type": "derived_timeframes", "role": "derived_features", "included_in_backtest": False}],
                {
                    "derived_timeframes": {
                        "data_type": "derived_timeframes",
                        "artifact_path": str(artifact_path),
                        "included_in_backtest": True,
                        "rows": 1,
                        "available_days": 1,
                        "artifact_kind": "feature_quality_manifest",
                        "lookahead_safe": True,
                    }
                },
            )

            self.assertTrue(result[0]["included_in_backtest"])
            self.assertTrue(result[0]["exists"])
            self.assertEqual(result[0]["used_for"], "generated_feature_quality")


def _rows(days: int) -> list[dict]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = []
    for index in range(days * 1440):
        ts = start + timedelta(minutes=index)
        price = 2000.0 + index * 0.01
        rows.append(
            {
                "timestamp": ts,
                "symbol": "ETHUSDC",
                "open": price,
                "high": price + 1,
                "low": price - 1,
                "close": price,
                "volume": 10.0,
            }
        )
    return rows


def _status_item(data_type: str, required_days: int) -> dict:
    return {
        "data_name": data_type,
        "symbol": "ETHUSDC",
        "market_symbol": "ETHUSDC",
        "data_type": data_type,
        "role": "derived_features",
        "required": False,
        "status": "optional_missing",
        "storage_path": "",
        "last_download_at": None,
        "data_start": None,
        "data_end": None,
        "data_age_days": None,
        "update_required": False,
        "progress_pct": 0,
        "available_days": 0,
        "required_min_days": required_days,
        "included_in_backtest": False,
        "live_collected": False,
        "error": None,
    }


if __name__ == "__main__":
    unittest.main()

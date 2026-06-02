from pathlib import Path
import tempfile
import unittest

from backtest.runner import _agg_trades_csv_path, _latest_matching_file


class DataInputPathTest(unittest.TestCase):
    def test_agg_trades_report_path_prefers_csv_over_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "data" / "raw" / "binance" / "ETHUSDC" / "agg_trades"
            folder.mkdir(parents=True)
            (folder / "download_manifest.json").write_text("{}", encoding="utf-8")
            csv_path = folder / "ETHUSDC_agg_trades.csv"
            csv_path.write_text("T,p,q\n", encoding="utf-8")

            self.assertEqual(_agg_trades_csv_path(root, "ETHUSDC"), csv_path)

    def test_latest_matching_file_ignores_unrelated_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "download_manifest.json").write_text("{}", encoding="utf-8")
            trade_path = folder / "ETHUSDC_trades_latest.json"
            trade_path.write_text("[]", encoding="utf-8")

            self.assertEqual(_latest_matching_file(folder, "ETHUSDC_trades*.json"), trade_path)


if __name__ == "__main__":
    unittest.main()

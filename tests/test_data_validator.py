import unittest

from data_pipeline.validator import validate_candles


class DataValidatorTest(unittest.TestCase):
    def test_validator_blocks_duplicate_candles(self) -> None:
        rows = [
            {"timestamp": 1, "open": 1, "high": 1, "low": 1, "close": 1, "volume": 0},
            {"timestamp": 1, "open": 1, "high": 1, "low": 1, "close": 1, "volume": 0},
        ]

        result = validate_candles(rows)

        self.assertEqual(result["status"], "blocking_backtest")
        self.assertIn("duplicate_candles", result["errors"])

    def test_validator_accepts_ordered_valid_candles(self) -> None:
        rows = [
            {"timestamp": 1, "open": 1, "high": 2, "low": 1, "close": 2, "volume": 0},
            {"timestamp": 2, "open": 2, "high": 3, "low": 2, "close": 3, "volume": 1},
        ]

        result = validate_candles(rows)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["errors"], [])

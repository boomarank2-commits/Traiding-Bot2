import ast
from pathlib import Path
import unittest


class NoBacktestTradingLogicTest(unittest.TestCase):
    def test_optimizer_does_not_import_execution_for_own_fill_logic(self) -> None:
        tree = ast.parse(Path("backtest/optimizer.py").read_text(encoding="utf-8"))
        imports = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        }

        self.assertNotIn("core.execution", imports)

    def test_runner_does_not_create_sell_signal_itself(self) -> None:
        text = Path("backtest/runner.py").read_text(encoding="utf-8")

        self.assertNotIn("SignalType.SELL", text)

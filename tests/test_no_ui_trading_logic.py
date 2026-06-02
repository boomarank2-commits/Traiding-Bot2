import ast
from pathlib import Path
import unittest


FORBIDDEN_UI_APP_IMPORTS = {"core.engine", "live.binance_client", "strategies"}


class NoUiTradingLogicTest(unittest.TestCase):
    def test_ui_app_has_no_forbidden_direct_imports(self) -> None:
        tree = ast.parse(Path("ui/app.py").read_text(encoding="utf-8"))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)

        self.assertTrue(imports.isdisjoint(FORBIDDEN_UI_APP_IMPORTS))

from pathlib import Path
import sys

from ui.api import TradingBotApi


def main() -> None:
    api = TradingBotApi(Path.cwd())
    start_capital = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "None" else None
    time_budget = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "None" else None
    risk_profile = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "None" else None
    api._backtest_worker(start_capital_usdc=start_capital, time_budget_minutes=time_budget, risk_profile=risk_profile)


if __name__ == "__main__":
    main()

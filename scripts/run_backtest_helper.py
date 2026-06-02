from __future__ import annotations

import json
import time
from pathlib import Path

from ui.api import TradingBotApi


def main() -> None:
    api = TradingBotApi(Path("."))
    api.start_backtest(100, 60)
    while True:
        status = api.status()
        payload = {
            "status": status.get("status"),
            "status_message": status.get("status_message"),
            "progress_pct": status.get("progress_pct"),
            "download_active_data_type": status.get("download_active_data_type"),
            "download_active_progress_pct": status.get("download_active_progress_pct"),
            "download_overall_progress_pct": status.get("download_overall_progress_pct"),
            "usdc_per_day": status.get("usdc_per_day"),
            "trades_per_day": status.get("trades_per_day"),
            "drawdown_usdc": status.get("drawdown_usdc"),
            "last_error": status.get("last_error"),
        }
        print(json.dumps(payload, ensure_ascii=False), flush=True)
        status_name = str(status.get("status") or "")
        if status_name.startswith("completed") or status_name in {"failed", "aborted"}:
            break
        time.sleep(5)


if __name__ == "__main__":
    main()

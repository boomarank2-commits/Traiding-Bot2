import json
from pathlib import Path


BLOCKING_RUNTIME_MODES = {
    "backtest",
    "downloading_data",
    "validating_data",
    "preparing_data",
    "optimizing",
    "running",
}


def trading_runtime_guard(root: Path) -> dict:
    active = _read_json(root / "configs" / "active_config.json")
    if not active or not active.get("active_run_id"):
        return {"allowed": False, "reason": "active_config_missing"}

    runtime = _read_json(root / "configs" / "runtime_config.json")
    if runtime.get("runtime_consistency_status") == "inconsistent_runtime_state":
        return {"allowed": False, "reason": "inconsistent_runtime_state"}
    if runtime.get("runtime_consistency_errors"):
        return {"allowed": False, "reason": "runtime_consistency_errors_present"}
    if str(runtime.get("mode") or runtime.get("status") or "") in BLOCKING_RUNTIME_MODES:
        return {"allowed": False, "reason": "backtest_or_data_process_active"}

    return {
        "allowed": True,
        "reason": "active_config_ready",
        "active_run_id": active.get("active_run_id"),
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}

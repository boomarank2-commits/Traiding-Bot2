import json
import os
import time
from datetime import datetime
from pathlib import Path


PROGRESS_FIELDS = {
    "run_id",
    "status",
    "phase",
    "current_step",
    "processed_rows",
    "processed_feature_group",
    "current_phase_discovery_step",
    "processed_vectors",
    "total_vectors",
    "current_cluster_count",
    "tested_cluster_count",
    "current_feature_group",
    "progress_pct",
    "selected_time_budget_minutes",
    "selected_risk_profile",
    "time_budget_classification",
    "run_classification",
    "optimizer_depth_level",
    "technical_smoke_completed",
    "diagnostic_short_run_completed",
    "real_training_backtest_completed",
    "readme_compliant_backtest",
    "readme_compliant_backtest_completed",
    "reason_not_readme_compliant",
    "phase_discovery_done",
    "situation_clustering_done",
    "per_cluster_optimization_done",
    "router_artifact_written",
    "frozen_router_blindtest_done",
    "actual_runtime_seconds",
    "data_prep_seconds",
    "feature_build_seconds",
    "optimizer_seconds",
    "time_budget_reached",
    "stop_requested_reason",
    "finalization_status",
    "current_strategy",
    "current_market_phase",
    "current_candidate",
    "best_candidate_so_far",
    "checked_candidates",
    "valid_candidates_found",
    "total_candidates_estimated",
    "current_usdc_per_day",
    "current_trades_per_day",
    "current_drawdown_usdc",
    "diagnostic_best_candidate",
    "recommendation",
    "last_error",
    "updated_at",
}


def write_progress(run_dir: Path, payload: dict) -> Path:
    payload = {**{field: None for field in PROGRESS_FIELDS}, **payload}
    payload["updated_at"] = payload["updated_at"] or datetime.utcnow().isoformat()
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "progress.json"
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp_path, path)
            break
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1 * (attempt + 1))
    _sync_runtime_progress(run_dir, payload)
    return path


def _sync_runtime_progress(run_dir: Path, payload: dict) -> None:
    if len(run_dir.parents) < 3:
        return
    root = run_dir.parents[2]
    runtime_path = root / "configs" / "runtime_config.json"
    if not runtime_path.exists():
        return
    try:
        runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    run_id = payload.get("run_id")
    if not run_id or runtime.get("active_run_id") != run_id:
        return
    phase = payload.get("phase")
    status = payload.get("status")
    runtime.update(
        {
            "status": status,
            "progress_pct": payload.get("progress_pct"),
            "current_strategy": payload.get("current_strategy"),
            "checked_candidates": payload.get("checked_candidates"),
            "usdc_per_day": payload.get("current_usdc_per_day"),
            "trades_per_day": payload.get("current_trades_per_day"),
            "drawdown_usdc": payload.get("current_drawdown_usdc"),
            "current_step": payload.get("current_step"),
            "processed_rows": payload.get("processed_rows"),
            "processed_feature_group": payload.get("processed_feature_group"),
            "current_phase_discovery_step": payload.get("current_phase_discovery_step"),
            "processed_vectors": payload.get("processed_vectors"),
            "total_vectors": payload.get("total_vectors"),
            "current_cluster_count": payload.get("current_cluster_count"),
            "tested_cluster_count": payload.get("tested_cluster_count"),
            "current_feature_group": payload.get("current_feature_group"),
            "active_process": _phase_message(phase, status),
            "status_message": _phase_message(phase, status),
            "updated_at": datetime.utcnow().isoformat(),
        }
    )
    tmp_path = runtime_path.with_name(f"{runtime_path.name}.tmp")
    tmp_path.write_text(json.dumps(runtime, indent=2), encoding="utf-8")
    try:
        os.replace(tmp_path, runtime_path)
    except PermissionError:
        return


def _phase_message(phase: str | None, status: str | None) -> str:
    labels = {
        "data_check": "Backtest: Datenstatus wird geprueft",
        "loading_klines": "Backtest: ETHUSDC 1m-Klines werden geladen",
        "selecting_windows": "Backtest: Trainings- und Blindtestfenster werden geprueft",
        "loading_context": "Backtest: Kontextdaten werden geladen",
        "feature_build": "Backtest: Features werden aufgebaut",
        "phase_discovery": "Backtest: Marktphasen und Situationen werden entdeckt",
        "training_optimization": "Backtest: Situation-Setups werden trainiert und optimiert",
        "blindtest": "Backtest: eingefrorener Router laeuft im Blindtest",
        "finalizing": "Backtest: Reports und Kandidatenstatus werden geschrieben",
    }
    if phase in labels:
        return labels[phase]
    if status:
        return f"Backtest: {status}"
    return "Backtest laeuft"

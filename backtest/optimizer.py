import json
from pathlib import Path

from backtest.candidate_builder import build_candidates
from backtest.runner import BacktestRunner


def select_best_candidate(candidates: list[dict], metric: str = "usdt_per_day") -> dict | None:
    if not candidates:
        return None
    return max(candidates, key=lambda candidate: float(candidate.get(metric, 0)))


def write_candidate_config(root: Path, candidate: dict) -> Path:
    path = root / "configs" / "candidate_config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(candidate, indent=2), encoding="utf-8")
    return path


def optimize_smoke(root: Path, base_config: dict, rules) -> dict | None:
    candidates = build_candidates(base_config, [base_config["stake"]])
    results = []
    for candidate in candidates:
        result = BacktestRunner(root, candidate, rules).run()
        summary = result["summary"]
        results.append(
            {
                **candidate,
                "usdt_per_day": summary["usdt_per_day"],
                "adoption_allowed": bool(summary.get("candidate_eligible_for_adoption")),
            }
        )
    best = select_best_candidate(results)
    if best and best.get("adoption_allowed"):
        write_candidate_config(root, best)
    return best

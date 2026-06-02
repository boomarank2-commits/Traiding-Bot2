def build_candidates(base_config: dict, stake_values: list[float]) -> list[dict]:
    candidates = []
    for stake in stake_values:
        candidate = dict(base_config)
        candidate["stake"] = stake
        candidates.append(candidate)
    return candidates

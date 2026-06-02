import csv
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KLINES = ROOT / "data" / "raw" / "binance" / "ETHUSDC" / "klines_1m" / "ETHUSDC_1m.csv"
FEE_RATE = 0.001
SLIPPAGE_BPS = 5
START_CAPITAL = 100.0
STAKE = 99.75


def load_rows() -> list[dict]:
    rows = []
    with KLINES.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            open_time = int(raw["open_time"])
            rows.append(
                {
                    "ts": datetime.fromtimestamp(open_time / 1000, tz=UTC),
                    "open": float(raw["open"]),
                    "high": float(raw["high"]),
                    "low": float(raw["low"]),
                    "close": float(raw["close"]),
                    "volume": float(raw["volume"]),
                    "trades": int(raw["number_of_trades"]),
                    "taker_buy_base": float(raw["taker_buy_base_volume"]),
                }
            )
    return rows


def select_window(rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    by_date = defaultdict(list)
    for row in rows:
        by_date[row["ts"].date()].append(row)
    complete_dates = sorted(date for date, items in by_date.items() if len(items) >= 1440)
    selected = complete_dates[-1095:]
    train_dates = set(selected[:730])
    blind_dates = set(selected[730:])
    selected_dates = set(selected)
    window = [row for row in rows if row["ts"].date() in selected_dates]
    train = [row for row in window if row["ts"].date() in train_dates]
    blind = [row for row in window if row["ts"].date() in blind_dates]
    return window, train, blind


def add_features(rows: list[dict]) -> list[dict]:
    closes = deque(maxlen=61)
    highs20 = deque(maxlen=20)
    lows20 = deque(maxlen=20)
    vols5 = deque(maxlen=5)
    vols60 = deque(maxlen=60)
    featured = []
    for row in rows:
        close = row["close"]
        closes.append(close)
        highs20.append(row["high"])
        lows20.append(row["low"])
        vols5.append(row["volume"])
        vols60.append(row["volume"])
        item = dict(row)
        for n in (5, 15, 30, 60):
            if len(closes) > n and list(closes)[-n - 1] > 0:
                item[f"ret{n}"] = close / list(closes)[-n - 1] - 1
            else:
                item[f"ret{n}"] = 0.0
        item["sma10"] = sum(list(closes)[-10:]) / min(len(closes), 10)
        item["sma60"] = sum(closes) / len(closes)
        item["high20"] = max(highs20)
        item["low20"] = min(lows20)
        item["range20"] = (max(highs20) - min(lows20)) / close if close else 0.0
        vol5 = sum(vols5)
        avg5 = sum(vols60) / max(1, len(vols60) / 5)
        item["vol_ratio"] = vol5 / avg5 if avg5 else 1.0
        item["taker_pressure"] = row["taker_buy_base"] / row["volume"] if row["volume"] else 0.5
        featured.append(item)
    return featured


def signal(strategy: str, row: dict) -> bool:
    hour = row["ts"].hour
    if strategy == "trend_follow":
        return row["ret15"] > 0.003 and row["ret60"] > 0.004 and row["close"] > row["sma10"] and row["vol_ratio"] >= 0.9
    if strategy == "momentum_breakout":
        return row["close"] >= row["high20"] * 0.9995 and row["ret5"] > 0.0012 and row["vol_ratio"] >= 1.2 and row["taker_pressure"] >= 0.52
    if strategy == "panic_bounce":
        return row["ret15"] < -0.004 and row["close"] > row["open"] and row["taker_pressure"] >= 0.48
    if strategy == "range_reversion":
        return abs(row["ret60"]) < 0.0025 and row["range20"] < 0.005 and row["close"] < row["sma10"] * 0.9995 and row["close"] > row["open"]
    if strategy == "session_momentum":
        return hour in {7, 8, 9, 13, 14, 15, 16, 17, 18, 19, 20} and row["ret15"] > 0.0015 and row["vol_ratio"] >= 1.0 and row["close"] > row["sma10"]
    return False


def build_signal_indexes(rows: list[dict]) -> dict[str, list[int]]:
    result = {}
    for strategy in ["trend_follow", "momentum_breakout", "panic_bounce", "range_reversion", "session_momentum"]:
        result[strategy] = [i for i in range(60, len(rows) - 1) if signal(strategy, rows[i])]
    return result


def simulate(rows: list[dict], signal_indexes: dict[str, list[int]], strategy: str, tp: float, sl: float, hold: int, cooldown: int) -> dict:
    cash = START_CAPITAL
    trades = []
    last_exit = -100000
    for i in signal_indexes.get(strategy, []):
        row = rows[i]
        if i - last_exit < cooldown:
            continue
        entry = row["close"] * (1 + SLIPPAGE_BPS / 10000)
        qty = STAKE / entry
        buy_fee = STAKE * FEE_RATE
        exit_i = min(i + hold, len(rows) - 1)
        reason = "time"
        exit_mid = rows[exit_i]["close"]
        for j in range(i + 1, exit_i + 1):
            if rows[j]["high"] >= entry * (1 + tp):
                exit_i = j
                exit_mid = entry * (1 + tp)
                reason = "tp"
                break
            if rows[j]["low"] <= entry * (1 - sl):
                exit_i = j
                exit_mid = entry * (1 - sl)
                reason = "sl"
                break
        exit_price = exit_mid * (1 - SLIPPAGE_BPS / 10000)
        proceeds = qty * exit_price
        sell_fee = proceeds * FEE_RATE
        net = proceeds - STAKE - buy_fee - sell_fee
        cash += net
        trades.append({"net": net, "reason": reason, "date": row["ts"].date()})
        last_exit = exit_i
    wins = sum(1 for t in trades if t["net"] > 0)
    losses = sum(1 for t in trades if t["net"] < 0)
    gross_wins = sum(t["net"] for t in trades if t["net"] > 0)
    gross_losses = abs(sum(t["net"] for t in trades if t["net"] < 0))
    active_days = len({t["date"] for t in trades})
    return {
        "strategy": strategy,
        "tp": tp,
        "sl": sl,
        "hold": hold,
        "cooldown": cooldown,
        "trades": len(trades),
        "active_days": active_days,
        "net": cash - START_CAPITAL,
        "end": cash,
        "win_rate": wins / len(trades) * 100 if trades else 0.0,
        "pf": gross_wins / gross_losses if gross_losses else (gross_wins if gross_wins > 0 else 0.0),
        "avg": (cash - START_CAPITAL) / len(trades) if trades else 0.0,
        "tp_exits": sum(1 for t in trades if t["reason"] == "tp"),
        "sl_exits": sum(1 for t in trades if t["reason"] == "sl"),
    }


def main() -> None:
    rows = load_rows()
    window, train_raw, blind_raw = select_window(rows)
    train = add_features(train_raw)
    blind = add_features(blind_raw)
    train_signals = build_signal_indexes(train)
    blind_signals = build_signal_indexes(blind)
    grid = []
    for strategy in ["trend_follow", "momentum_breakout", "panic_bounce", "range_reversion", "session_momentum"]:
        for tp in [0.003, 0.005, 0.008, 0.012, 0.018]:
            for sl in [0.002, 0.0035, 0.005, 0.008]:
                for hold in [15, 45, 120, 240, 480]:
                    for cooldown in [5, 15, 45, 120]:
                        grid.append((strategy, tp, sl, hold, cooldown))
    train_results = [simulate(train, train_signals, *params) for params in grid]
    ranked = sorted(
        train_results,
        key=lambda r: (r["net"], r["pf"], r["trades"]),
        reverse=True,
    )
    print(f"window_days={len({r['ts'].date() for r in window})} train_days={len({r['ts'].date() for r in train})} blind_days={len({r['ts'].date() for r in blind})}")
    print("SIGNAL_COUNTS train=" + ", ".join(f"{k}:{len(v)}" for k, v in train_signals.items()))
    print("SIGNAL_COUNTS blind=" + ", ".join(f"{k}:{len(v)}" for k, v in blind_signals.items()))
    print("TOP_TRAIN_AND_BLIND")
    for result in ranked[:20]:
        blind_result = simulate(blind, blind_signals, result["strategy"], result["tp"], result["sl"], result["hold"], result["cooldown"])
        print(
            f"{result['strategy']} tp={result['tp']:.4f} sl={result['sl']:.4f} hold={result['hold']} cd={result['cooldown']} "
            f"| train net={result['net']:.2f} end={result['end']:.2f} trades={result['trades']} days={result['active_days']} win={result['win_rate']:.1f}% pf={result['pf']:.2f} "
            f"| blind net={blind_result['net']:.2f} end={blind_result['end']:.2f} trades={blind_result['trades']} days={blind_result['active_days']} win={blind_result['win_rate']:.1f}% pf={blind_result['pf']:.2f}"
        )


if __name__ == "__main__":
    main()

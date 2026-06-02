import csv
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KLINES = ROOT / "data" / "raw" / "binance" / "ETHUSDC" / "klines_1m" / "ETHUSDC_1m.csv"
FEE = 0.001
SLIP = 0.0005
START = 100.0
STAKE = 99.75


def load_daily() -> list[dict]:
    days = defaultdict(list)
    with KLINES.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            ts = datetime.fromtimestamp(int(raw["open_time"]) / 1000, tz=UTC)
            days[ts.date()].append(
                {
                    "ts": ts,
                    "open": float(raw["open"]),
                    "high": float(raw["high"]),
                    "low": float(raw["low"]),
                    "close": float(raw["close"]),
                    "volume": float(raw["volume"]),
                    "taker": float(raw["taker_buy_base_volume"]),
                }
            )
    rows = []
    for date in sorted(days):
        items = days[date]
        if len(items) < 1440:
            continue
        close = items[-1]["close"]
        volume = sum(x["volume"] for x in items)
        rows.append(
            {
                "date": date,
                "open": items[0]["open"],
                "high": max(x["high"] for x in items),
                "low": min(x["low"] for x in items),
                "close": close,
                "volume": volume,
                "taker_pressure": sum(x["taker"] for x in items) / volume if volume else 0.5,
            }
        )
    return rows[-1095:]


def add_daily_features(rows: list[dict]) -> list[dict]:
    out = []
    for i, row in enumerate(rows):
        item = dict(row)
        for n in (3, 7, 14, 30):
            if i >= n and rows[i - n]["close"]:
                item[f"ret{n}d"] = row["close"] / rows[i - n]["close"] - 1
            else:
                item[f"ret{n}d"] = 0.0
        for n in (7, 30, 90):
            start = max(0, i - n + 1)
            item[f"sma{n}"] = sum(x["close"] for x in rows[start : i + 1]) / (i - start + 1)
        item["range"] = (row["high"] - row["low"]) / row["close"] if row["close"] else 0
        prev_vol = rows[max(0, i - 30) : i]
        avg_vol = sum(x["volume"] for x in prev_vol) / len(prev_vol) if prev_vol else row["volume"]
        item["vol_ratio"] = row["volume"] / avg_vol if avg_vol else 1.0
        out.append(item)
    return out


def enter(rule: str, row: dict) -> bool:
    if rule == "daily_trend":
        return row["close"] > row["sma30"] and row["sma7"] > row["sma30"] and row["ret7d"] > 0.015
    if rule == "strong_breakout":
        return row["ret3d"] > 0.025 and row["vol_ratio"] > 1.1 and row["taker_pressure"] > 0.50
    if rule == "panic_rebound":
        return row["ret7d"] < -0.06 and row["close"] > row["open"] and row["taker_pressure"] > 0.48
    if rule == "weekly_momentum":
        return row["close"] > row["sma90"] and row["ret14d"] > 0.03 and row["ret30d"] > 0.02
    return False


def simulate(rows: list[dict], rule: str, tp: float, sl: float, hold_days: int, cooldown: int) -> dict:
    cash = START
    trades = []
    last_exit = -10000
    for i in range(90, len(rows) - 1):
        if i - last_exit < cooldown or not enter(rule, rows[i]):
            continue
        entry = rows[i]["close"] * (1 + SLIP)
        qty = STAKE / entry
        buy_fee = STAKE * FEE
        exit_i = min(i + hold_days, len(rows) - 1)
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
        exit_price = exit_mid * (1 - SLIP)
        proceeds = qty * exit_price
        sell_fee = proceeds * FEE
        net = proceeds - STAKE - buy_fee - sell_fee
        cash += net
        trades.append({"net": net, "reason": reason, "date": rows[i]["date"]})
        last_exit = exit_i
    wins = sum(1 for t in trades if t["net"] > 0)
    losses = abs(sum(t["net"] for t in trades if t["net"] < 0))
    gains = sum(t["net"] for t in trades if t["net"] > 0)
    return {
        "rule": rule,
        "tp": tp,
        "sl": sl,
        "hold": hold_days,
        "cooldown": cooldown,
        "net": cash - START,
        "end": cash,
        "trades": len(trades),
        "active_days": len({t["date"] for t in trades}),
        "win": wins / len(trades) * 100 if trades else 0,
        "pf": gains / losses if losses else (gains if gains > 0 else 0),
        "tp_exits": sum(1 for t in trades if t["reason"] == "tp"),
        "sl_exits": sum(1 for t in trades if t["reason"] == "sl"),
    }


def buy_hold(rows: list[dict]) -> float:
    entry = rows[0]["open"] * (1 + SLIP)
    qty = STAKE / entry
    buy_fee = STAKE * FEE
    exit_price = rows[-1]["close"] * (1 - SLIP)
    proceeds = qty * exit_price
    sell_fee = proceeds * FEE
    return START + proceeds - STAKE - buy_fee - sell_fee


def main() -> None:
    rows = add_daily_features(load_daily())
    train = rows[:730]
    blind = rows[730:]
    print(f"train {train[0]['date']}..{train[-1]['date']} blind {blind[0]['date']}..{blind[-1]['date']}")
    print(f"buy_hold train_end={buy_hold(train):.2f} blind_end={buy_hold(blind):.2f}")
    grid = []
    for rule in ["daily_trend", "strong_breakout", "panic_rebound", "weekly_momentum"]:
        for tp in [0.025, 0.04, 0.06, 0.10, 0.16]:
            for sl in [0.015, 0.025, 0.04, 0.07]:
                for hold in [2, 5, 10, 20, 45]:
                    for cooldown in [1, 3, 7, 14]:
                        grid.append((rule, tp, sl, hold, cooldown))
    train_results = sorted([simulate(train, *g) for g in grid], key=lambda r: (r["net"], r["pf"], r["trades"]), reverse=True)
    for r in train_results[:20]:
        b = simulate(blind, r["rule"], r["tp"], r["sl"], r["hold"], r["cooldown"])
        print(
            f"{r['rule']} tp={r['tp']:.3f} sl={r['sl']:.3f} hold={r['hold']} cd={r['cooldown']} "
            f"| train net={r['net']:.2f} end={r['end']:.2f} trades={r['trades']} win={r['win']:.1f}% pf={r['pf']:.2f} "
            f"| blind net={b['net']:.2f} end={b['end']:.2f} trades={b['trades']} win={b['win']:.1f}% pf={b['pf']:.2f}"
        )
    print("TOP_BLIND_HINDSIGHT")
    blind_results = sorted([simulate(blind, *g) for g in grid], key=lambda r: (r["net"], r["pf"], r["trades"]), reverse=True)
    for r in blind_results[:15]:
        print(
            f"{r['rule']} tp={r['tp']:.3f} sl={r['sl']:.3f} hold={r['hold']} cd={r['cooldown']} "
            f"| blind net={r['net']:.2f} end={r['end']:.2f} trades={r['trades']} win={r['win']:.1f}% pf={r['pf']:.2f}"
        )


if __name__ == "__main__":
    main()

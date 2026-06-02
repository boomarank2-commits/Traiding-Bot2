from collections.abc import Iterable, Mapping


def summarize_daily_results(rows: Iterable[Mapping]) -> dict:
    daily = list(rows)
    positive = sum(1 for row in daily if row.get("classification") == "positive")
    negative = sum(1 for row in daily if row.get("classification") == "negative")
    neutral = sum(1 for row in daily if row.get("classification") == "neutral")
    no_trade = sum(1 for row in daily if row.get("classification") == "no_trade")
    total_profit = sum(float(row.get("net_profit", 0)) for row in daily)
    return {
        "total_profit": total_profit,
        "positive_days": positive,
        "negative_days": negative,
        "neutral_days": neutral,
        "no_trade_days": no_trade,
        "days_sum_check": positive + negative + neutral + no_trade,
    }


def classify_day(net_profit: float, trades: int) -> str:
    if trades == 0:
        return "no_trade"
    if net_profit > 0:
        return "positive"
    if net_profit < 0:
        return "negative"
    return "neutral"

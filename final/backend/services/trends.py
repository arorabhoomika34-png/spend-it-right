"""Trend Scout: short linear forecast of a topic's share of posts."""
import numpy as np


def forecast(store, topic: str):
    rows = store.trend[store.trend.token == topic].set_index("month").topic_posts
    months = store.month_totals
    counts = rows.reindex(months.month, fill_value=0).to_numpy()
    mentions = int(counts.sum())
    if mentions < 15:
        return None
    share = counts / months.total_posts.to_numpy()
    window = store.trend_config["regression_window_months"]
    slope, intercept = np.polyfit(np.arange(window), share[-window:], 1)
    current, predicted = share[-1], max(slope * window + intercept, 0)
    change = (predicted - current) * 100
    error = store.trend_config["evaluation_mae_pp"]
    return {
        "topic": topic,
        "direction": "Growing" if change > 0.2 else "Declining" if change < -0.2 else "Stable",
        "confidence": "Clear" if abs(change) > error else "Weak",
        # 0..1: how large the move is compared with the forecaster's usual error
        "strength": round(min(abs(change) / error, 1.0), 2),
        "mentions": mentions,
        "current_share": round(float(current) * 100, 2),
        "forecast_share": round(float(predicted) * 100, 2),
        "change_pp": round(float(change), 2),
        "history": [round(float(s) * 100, 2) for s in share],
    }


def run_trend_scout(store, intent: dict) -> dict:
    product = list(intent["product"])
    topics = product + [a for a in intent["audience"] if a not in product]
    signals = [s for s in (forecast(store, t) for t in topics) if s]
    for s in signals:
        s["role"] = "product" if s["topic"] in intent["product"] else "audience"
    signals.sort(key=lambda s: (s["role"] == "product", s["strength"] * min(s["mentions"] / 100, 1)),
                 reverse=True)
    return {"topics_checked": topics, "signals": signals[:4]}

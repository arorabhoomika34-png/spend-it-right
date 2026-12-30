"""Trend Scout: topic share forecasting from historical content."""

import re

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.linear_model import LinearRegression

from services.store import Store

CUSTOM_NOISE = {
    "launch",
    "campaign",
    "product",
    "brand",
    "target",
    "audience",
    "people",
    "students",
    "players",
    "young",
    "new",
    "best",
    "for",
}

STOP_WORDS = set(ENGLISH_STOP_WORDS).union(CUSTOM_NOISE)


def extract_campaign_topics(goal: str, max_topics: int = 5):
    words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9]+\b", goal.lower())

    topics = []
    for word in words:
        if word not in STOP_WORDS and len(word) >= 3 and word not in topics:
            topics.append(word)

    return topics[:max_topics]


def forecast_single_topic(store: Store, topic: str):
    history = store.trend_history

    has_topic = (
        history["content_text"]
        .str.contains(topic, case=False, regex=False)
        .astype(int)
    )

    monthly = (
        history[["month"]]
        .assign(has_topic=has_topic)
        .groupby("month")
        .agg(total_posts=("has_topic", "size"), topic_posts=("has_topic", "sum"))
        .reset_index()
        .sort_values("month")
    )
    monthly["topic_share"] = monthly["topic_posts"] / monthly["total_posts"]

    total_mentions = int(monthly["topic_posts"].sum())

    # Not enough evidence
    if total_mentions < 10:
        return {
            "topic": topic,
            "direction": "Insufficient data",
            "mentions": total_mentions,
            "current_share": None,
            "forecast_share": None,
            "change_pp": None,
        }

    recent_6 = monthly.tail(6).copy()

    X = np.arange(len(recent_6)).reshape(-1, 1)
    y = recent_6["topic_share"].to_numpy()

    model = LinearRegression()
    model.fit(X, y)

    forecast_share = max(float(model.predict([[len(recent_6)]])[0]), 0)
    current_share = float(recent_6["topic_share"].iloc[-1])
    change_pp = (forecast_share - current_share) * 100

    if change_pp > 0.20:
        direction = "Growing"
    elif change_pp < -0.20:
        direction = "Declining"
    else:
        direction = "Stable"

    return {
        "topic": topic,
        "direction": direction,
        "mentions": total_mentions,
        "current_share": round(current_share * 100, 2),
        "forecast_share": round(forecast_share * 100, 2),
        "change_pp": round(change_pp, 2),
    }


def run_trend_scout(store: Store, goal: str):
    topics = extract_campaign_topics(goal)
    results = [forecast_single_topic(store, topic) for topic in topics]

    # Prefer topics for which there is evidence
    valid = [r for r in results if r["direction"] != "Insufficient data"]
    valid.sort(
        key=lambda item: (
            item["direction"] == "Growing",
            item["change_pp"],
            item["mentions"],
        ),
        reverse=True,
    )

    return {"topics_checked": topics, "signals": valid[:3]}

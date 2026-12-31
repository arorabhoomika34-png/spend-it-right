"""Loads the anonymised data once."""
import json
from dataclasses import dataclass
from functools import lru_cache

import joblib
import pandas as pd

from config import DATA_DIR, MODEL_DIR
from services.influencer import apply_live_predictions


@dataclass(frozen=True)
class Store:
    config: dict
    trend_config: dict
    candidates: pd.DataFrame
    topics: dict            # candidate_key -> {topic word: weight}
    vocabulary: frozenset
    trend: pd.DataFrame     # month, token, topic_posts
    month_totals: pd.DataFrame
    prediction_source: str


def alias(candidate_key: str) -> str:
    """Stable public name: the same candidate keeps it across every replan."""
    return f"Creator {int(candidate_key.rsplit('_', 1)[1]):03d}"


def _csv(name, required):
    frame = pd.read_csv(DATA_DIR / name)
    missing = [c for c in required if c not in frame.columns]
    if missing:
        raise RuntimeError(f"{name} is missing columns: {', '.join(missing)}")
    return frame


@lru_cache(maxsize=1)
def get_store() -> Store:
    config = joblib.load(MODEL_DIR / "influencer_intel_v2_config.pkl")
    candidates = _csv("campaign_candidates.csv", [
        "candidate_key", "category", "expected_views", "views_low_80", "views_high_80",
        "simulated_cpm", "simulated_price", "review_risk"])
    candidates, source = apply_live_predictions(candidates, config)
    topics = json.loads((DATA_DIR / "creator_topics.json").read_text())
    trend_config = json.loads((DATA_DIR / "trend_config.json").read_text())
    return Store(
        config=config, trend_config=trend_config, candidates=candidates.reset_index(drop=True),
        topics=topics, vocabulary=frozenset(w for p in topics.values() for w in p),
        trend=_csv("trend_token_monthly.csv", ["month", "token", "topic_posts"]),
        month_totals=_csv("trend_month_totals.csv", ["month", "total_posts"]).sort_values("month"),
        prediction_source=source)

"""Loads model artifacts and data files once, and checks the expected columns."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import joblib
import pandas as pd

from config import DATA_DIR, MODEL_DIR


@dataclass(frozen=True)
class Store:
    influencer_model: Any
    influencer_config: dict
    brand_vectorizer: Any
    candidate_table: pd.DataFrame
    creator_content: pd.DataFrame
    creator_vectors: Any
    trend_history: pd.DataFrame


def _read_csv(filename: str, required: list) -> pd.DataFrame:
    frame = pd.read_csv(DATA_DIR / filename)
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise RuntimeError(f"{filename} is missing columns: {', '.join(missing)}")
    return frame


@lru_cache(maxsize=1)
def get_store() -> Store:
    # Team-trained Influencer Intel model and its configuration
    influencer_model = joblib.load(MODEL_DIR / "influencer_intel_v2_model.pkl")
    influencer_config = joblib.load(MODEL_DIR / "influencer_intel_v2_config.pkl")

    # Campaign Auditor TF-IDF vectorizer
    brand_vectorizer = joblib.load(MODEL_DIR / "campaign_auditor_vectorizer.pkl")

    # ML predictions, simulated prices and audit-pattern information
    candidate_table = _read_csv(
        "campaign_candidates.csv",
        [
            "channel_id",
            "category",
            "expected_views",
            "views_low_80",
            "views_high_80",
            "simulated_price",
            "review_risk",
        ],
    )

    # Historical creator content used for dynamic campaign fit
    creator_content = _read_csv(
        "creator_content_profiles.csv", ["channel_id", "creator_text"]
    )
    creator_metadata = _read_csv(
        "creator_metadata.csv", ["channel_id", "creator_name"]
    )

    trend_history = _read_csv(
        "trend_scout_history.csv", ["month", "upload_date", "content_text"]
    )
    trend_history["upload_date"] = pd.to_datetime(trend_history["upload_date"])
    trend_history["content_text"] = (
        trend_history["content_text"].fillna("").astype(str).str.lower()
    )

    candidate_table = candidate_table.merge(
        creator_metadata[["channel_id", "creator_name"]],
        on="channel_id",
        how="left",
    )
    candidate_table["creator_name"] = candidate_table["creator_name"].fillna(
        candidate_table["channel_id"]
    )

    creator_content["creator_text"] = (
        creator_content["creator_text"].fillna("").astype(str)
    )
    creator_vectors = brand_vectorizer.transform(creator_content["creator_text"])

    return Store(
        influencer_model=influencer_model,
        influencer_config=influencer_config,
        brand_vectorizer=brand_vectorizer,
        candidate_table=candidate_table,
        creator_content=creator_content,
        creator_vectors=creator_vectors,
        trend_history=trend_history,
    )

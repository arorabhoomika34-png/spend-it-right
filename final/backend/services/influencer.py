"""Influencer Intel: information about the trained model.

Creator predictions are read from campaign_candidates.csv.
"""

from services.store import Store


def model_info(store: Store) -> dict:
    config = store.influencer_config
    return {
        "model": "Influencer Intel V2",
        "model_type": "Log-target Random Forest",
        "mae": float(config["mae"]),
        "r2": float(config["r2"]),
        "coverage_80": float(config["coverage_80"]),
        "features": len(config["features_v2"]),
    }


def health(store: Store) -> dict:
    return {
        "status": "healthy",
        "model_loaded": store.influencer_model is not None,
        "creators_loaded": len(store.candidate_table),
        "creator_profiles_loaded": len(store.creator_content),
    }

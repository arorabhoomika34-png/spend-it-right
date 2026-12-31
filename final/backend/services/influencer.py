"""Influencer Intel: the trained model and its recorded validation.

If backend/data/candidate_features.csv exists (candidate_key plus the model's
feature columns), predictions are computed live. Otherwise the batch predictions
stored in campaign_candidates.csv are used, and the API says so.
"""
import joblib
import numpy as np
import pandas as pd

from config import DATA_DIR, MODEL_DIR


def apply_live_predictions(candidates: pd.DataFrame, config: dict):
    path = DATA_DIR / "candidate_features.csv"
    if not path.exists():
        return candidates, "batch"
    features = pd.read_csv(path).set_index("candidate_key")
    columns = config["features_v2"]
    missing = [c for c in columns if c not in features.columns]
    absent = set(candidates.candidate_key) - set(features.index)
    if missing or absent:
        raise RuntimeError(f"candidate_features.csv: missing columns {missing}, missing candidates {len(absent)}")
    model = joblib.load(MODEL_DIR / "influencer_intel_v2_model.pkl")
    log_views = model.predict(features.loc[candidates.candidate_key, columns])
    q = float(config["q80"])
    out = candidates.copy()
    out["expected_views"] = np.expm1(log_views)          # the model is trained on log1p(views)
    out["views_low_80"] = np.expm1(log_views - q).clip(0)
    out["views_high_80"] = np.expm1(log_views + q)
    if "median_views_last5" in features.columns:
        out["usual_views"] = features.loc[candidates.candidate_key, "median_views_last5"].to_numpy()
    return out, "live"


def model_info(store) -> dict:
    c = store.config
    ratio = float(np.exp(c["q80"]))
    return {
        "model": "Influencer Intel V2",
        "model_type": "Random Forest on log views",
        "mae": float(c["mae"]),
        "baseline_mae": float(c["baseline_mae"]),
        "improvement_pct": round((1 - float(c["mae"]) / float(c["baseline_mae"])) * 100, 1),
        "r2": float(c["r2"]),
        "coverage_80": float(c["coverage_80"]),
        "features": len(c["features_v2"]),
        "range_low_factor": round(1 / ratio, 2),
        "range_high_factor": round(ratio, 1),
        "prediction_source": store.prediction_source,
        "trend_error_pp": round(float(store.trend_config["evaluation_mae_pp"]), 2),
        "data_as_of": store.trend_config["simulated_today"],
    }

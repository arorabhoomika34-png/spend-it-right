"""Strip anything that could identify a creator from the text-derived artifacts.

Usage (from the project root):
    python tools/sanitize_artifacts.py PATH_TO_ORIGINAL_BACKEND

Reads the original TF-IDF vectorizer, creator vectors and monthly token counts,
keeps only the generic words in tools/topic_words.txt, and writes
backend/data/creator_topics.json and backend/data/trend_token_monthly.csv.
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
MIN_PROFILES = 8  # a word must appear in at least this many profiles


def main(source: Path) -> None:
    words = set()
    for line in (ROOT / "tools" / "topic_words.txt").read_text().splitlines():
        if not line.startswith("#"):
            words.update(line.split())

    vectorizer = joblib.load(source / "models" / "campaign_auditor_vectorizer.pkl")
    matrix = joblib.load(source / "models" / "campaign_auditor_creator_vectors.pkl").tocsc()
    ids = pd.read_csv(source / "data" / "creator_vector_ids.csv")["candidate_key"]
    terms = vectorizer.get_feature_names_out()
    profile_count = np.diff(matrix.indptr)
    keep = [i for i, t in enumerate(terms) if t in words and profile_count[i] >= MIN_PROFILES]

    reduced = matrix[:, keep].tocsr()
    norms = np.sqrt(np.asarray(reduced.multiply(reduced).sum(axis=1)).ravel())
    profiles = {}
    for row, key in enumerate(ids):
        start, end = reduced.indptr[row], reduced.indptr[row + 1]
        # Two decimals is enough for ranking and removes the exact original values.
        weights = {
            str(terms[keep[j]]): round(float(v / norms[row]), 2)
            for j, v in zip(reduced.indices[start:end], reduced.data[start:end])
        }
        profiles[key] = {k: v for k, v in weights.items() if v >= 0.05}
    out = ROOT / "backend" / "data"
    (out / "creator_topics.json").write_text(json.dumps(profiles, separators=(",", ":")))

    trend = pd.read_csv(source / "data" / "trend_token_monthly.csv")
    months = trend[["month", "total_posts"]].drop_duplicates()
    months.to_csv(out / "trend_month_totals.csv", index=False)
    trend[trend["token"].isin(words)][["month", "token", "topic_posts"]].to_csv(
        out / "trend_token_monthly.csv", index=False
    )
    print(f"kept {len(keep)} of {len(terms)} vocabulary terms; "
          f"{sum(bool(p) for p in profiles.values())}/{len(profiles)} profiles have topic evidence")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

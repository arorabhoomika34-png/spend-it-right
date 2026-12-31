"""Evaluation helper for stored prediction outputs.

Important: reported project validation is retrospective. YouNiverse engagement counts are later snapshot
measurements, so chronological ordering by upload date does not make this a strict point-in-time backtest.
"""

"""The four checks from the problem statement, run on your later (test) posts.

    python evaluation/evaluate.py test_posts.csv [--budget 1000000]

test_posts.csv: one row per test post, with columns
  creator_id, post_date, actual_views, predicted_views, low_80, high_80,
  recent_mean_views, recent_median_views
  optional: llm_guess (a language model's estimate from the same inputs),
            followers (say in your report if it was recorded after the post)
Keep this file out of the repository if it can identify creators.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from services.planner import optimise  # noqa: E402

CPM = 250          # assumed fee per 1,000 recent median views (simulated)
MIN_FEE = 10000
MAX_CREATORS = 8


def plan_test(frame, budget):
    """Same budget and fees: our picks against the most-followed creators."""
    latest = frame.sort_values("post_date").groupby("creator_id").tail(1).reset_index(drop=True)
    fees = np.maximum(MIN_FEE, latest.recent_median_views.to_numpy() * CPM / 1000)
    ours = optimise(fees, latest.predicted_views.to_numpy(), budget, MAX_CREATORS)
    popular, spent = [], 0
    for i in latest.followers.sort_values(ascending=False).index:
        if len(popular) < MAX_CREATORS and spent + fees[i] <= budget:
            popular.append(i)
            spent += fees[i]
    return {name: (len(picks), fees[picks].sum(), latest.actual_views.to_numpy()[picks].sum())
            for name, picks in (("our picks", ours), ("most followed", popular))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--budget", type=float, default=1_000_000)
    args = parser.parse_args()
    f = pd.read_csv(args.csv)
    print(f"{len(f)} test posts, {f.creator_id.nunique()} creators, {f.post_date.min()} to {f.post_date.max()}\n")
    print("Error in views (lower is better)")
    for column in ("predicted_views", "recent_mean_views", "recent_median_views", "llm_guess"):
        if column in f:
            error = (f.actual_views - f[column]).abs()
            print(f"  {column:22s} mean {error.mean():>12,.0f}   median {error.median():>10,.0f}   rows {error.count()}")
        else:
            print(f"  {column:22s} not provided")
    inside = f.actual_views.between(f.low_80, f.high_80).mean()
    print(f"\n80% range coverage: {inside:.1%}")
    if "followers" in f:
        print(f"\nPlan test with budget {args.budget:,.0f}")
        for name, (count, spend, actual) in plan_test(f, args.budget).items():
            print(f"  {name:14s} creators {count}  spend {spend:>10,.0f}  actual views {actual:>12,.0f}")
    else:
        print("\nPlan test skipped: no followers column")


if __name__ == "__main__":
    main()

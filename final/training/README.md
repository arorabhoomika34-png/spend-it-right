# Training and reproducibility note

Influencer Intel was trained by the team in Google Colab using the YouNiverse-derived creator history described
in the root README. The deployed repository includes the trained model artifact and the anonymised derived outputs
used by the planner, but the original exploratory training notebook is not included in this package.

## Recorded evaluation from the team run

- Recent-average baseline MAE: 155,490 views
- Influencer Intel V2 MAE: 107,501 views
- Improvement over recent-average baseline: about 30.9%
- R²: 0.156
- Calibrated nominal 80% interval coverage: 81.4%

These values come from a chronological split by upload date. They are **not** a strict point-in-time backtest:
YouNiverse view and like counts were collected as later snapshots in October-November 2019, so historical
engagement features can include information accumulated after the simulated 1 July 2019 planning date.

## What is reproducible in this repository

- Loading and serving the trained model artifact.
- Campaign planning from the anonymised derived candidate snapshot.
- Trend Scout, Campaign Auditor and Copilot behavior.
- Backend API tests.
- Evaluation of a supplied prediction file with `evaluation/evaluate.py`.

## What is not claimed

This package does not claim end-to-end retraining reproducibility from raw YouNiverse data because the original
exploratory Colab notebook is not included. Do not describe the stored candidate predictions as fresh model
inference on arbitrary new creators. They are model-derived predictions for the fixed historical candidate snapshot.

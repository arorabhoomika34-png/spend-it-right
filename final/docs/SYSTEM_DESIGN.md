# System design

```
React (Vercel)  ── brief / message + plan state ──▶  FastAPI (Render)
                                                      │
   nlu.py ─▶ auditor.py ─▶ trends.py ─▶ planner.py ──▶ plan
   copilot.py: message ─▶ deterministic action ─▶ planner.py
   llm.py (optional): unrecognised wording ─▶ one of a fixed list of commands
```

The server is stateless. The client sends the plan state (goal, budget, preference, creator limit, exclusions,
pins) and, for "what changed", the previous state. The same state always gives the same plan.

## Scoring
`value = expected views × match weight × risk weight × (1 + trend effect)`

- Match weight: High 1.0, Medium 0.7, Low 0.4, none 0.2; ×1.15 if the category fits. Square root for
  reach-first, cubed for content-match-first.
- Risk weight: Low 1.0, Medium 0.7, High 0.
- Trend effect: at most ±0.10, scaled by the forecast move relative to the forecaster's typical error.
- Eligibility: content evidence (High or Medium), or a fitting category with at least some evidence.

The optimiser maximises total value within the budget, creator limit and per-creator cap, on a budget grid of
500 steps. Fees are rounded up to the grid, so it never overspends.

## Fee sensitivity
For each pick, fees are redrawn 20 times and the optimiser rerun. The plan reports how often the pick survives.

## Files
| Path | Role |
|---|---|
| `backend/data/campaign_candidates.csv` | Anonymous candidates: predictions, range, simulated fee, review risk |
| `backend/data/creator_topics.json` | Generic topic weights per candidate |
| `backend/data/trend_*.csv` | Monthly topic counts and totals |
| `backend/models/` | Trained model and recorded validation figures |

## Not in this repository
The deployed repository contains the trained model artifact, anonymised derived planning artifacts, evaluation
utility and backend tests. The original exploratory Colab training notebook is not included in this package.
Accordingly, the repository does not claim end-to-end retraining reproducibility from raw YouNiverse data. The
reported validation figures are the recorded outputs of the team training run and should be interpreted with the
snapshot-timing limitation documented in the README.

# Spend It Right

Say what you're launching and your budget. Get a creator spending plan you can question, change and approve.

## The problem
Brands pay creators before knowing whether the content will work. Follower counts, stale trends and unusual
histories make that guess risky.

## What the manager does
1. Writes one sentence. The Copilot asks only if the budget or product is missing.
2. Reads the plan: spend, expected views with a range, trend signals, disagreements between agents, what was
   given up, and what could prove the plan wrong.
3. Pushes back: "why not Creator 112?", "cut the budget to ₹6 lakh", "replace creator 457 with a safer one",
   "no gaming creators", "what changed?"
4. Approves and exports the plan (anonymous aliases only). Nothing is sent to anyone.

## The agents
| Agent | Does | How it shapes the plan |
|---|---|---|
| Influencer Intel | Team-trained Random Forest predicting views on a creator's next post, with an 80% range | Expected views are what the optimiser maximises |
| Trend Scout | Linear forecast of each topic's share of monthly posts | Moves a creator's value by at most ±10%, less when the signal is weak |
| Campaign Auditor | Content evidence, category prior, unusual-history review risk | Weights content match; discounts Medium risk by 30%; never auto-selects High risk |

The decision engine is an exact budget optimiser (knapsack) with a creator limit and a per-creator spending
cap (balanced 35%, safer 25%, reach 50%, content match 35%). See [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md).

## Model validation
Influencer Intel was evaluated with a **chronological split by upload date**: later-uploaded posts were held out
from model fitting. This is a **retrospective chronological evaluation, not a strict point-in-time backtest**,
because YouNiverse engagement counts are later snapshot measurements (see Data timing below).

| Measure | Value |
|---|---|
| Recent-average baseline MAE | 155,490 views |
| Model MAE | 107,501 views (30.9% lower on this retrospective evaluation) |
| Calibrated 80% range coverage | 81.4% |
| R² | 0.156 |

**Read this honestly.** R² is low: most post-to-post variation, especially viral outcomes, is not explained.
The prediction range is wide and has the same calibrated shape for every creator. These results show improvement
over the recent-average baseline on this historical snapshot; they do **not** prove prospective live performance.
The model predicts views, not sales, causal lift or return on spend.

## Data
**Source:** YouNiverse, released by Manoel Horta Ribeiro and Robert West (EPFL) for the ICWSM 2021 work,
with the original release available via Zenodo DOI `10.5281/zenodo.4650046`. The original release is distributed
under **CC BY 4.0**; users should preserve the source attribution and verify the licence on the source record/card
when redistributing derived artifacts. This project uses anonymised, derived artifacts rather than creator identities
or raw post text.

**Timing limitation:** YouNiverse video view/like counts are snapshot measurements collected in
October-November 2019. Although creator histories and train/calibration/test partitions are ordered by upload date,
engagement features for earlier posts can include engagement accumulated after the simulated campaign date of
**1 July 2019**. The forecasting experiment is therefore retrospective and must not be described as using only
information that would have been available at prediction time.

Trend Scout uses the historical July 2018-June 2019 upload window for the simulated 1 July 2019 planning date.
Creator fees, brands and campaign briefs are simulated for the prototype.

## Privacy
Creators appear only as stable aliases (`Creator 042`). The repository holds no names, channel IDs or post text.
Each creator's content is reduced to weights over a fixed list of generic topic words
(`tools/topic_words.txt`); `tools/sanitize_artifacts.py` produces those files.

## Language model (optional)
Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` on the backend to use any OpenAI-compatible service for
wording the rules don't recognise. It only maps a message to a known command, or a product to topic words. It
never writes replies or numbers. Without it, or if it fails, the app runs on rules.

## Limitations
- Creator predictions ship as batch outputs. Add `backend/data/candidate_features.csv` (`candidate_key` plus the
  model's feature columns) to score them live at startup.
- Content matching is word-based and covers a fixed set of products. Unknown products are flagged in the plan.
- Review risk is a prompt to check, not an accusation.
- Trend forecasts are typically off by about 1 percentage point, more than most topic moves.
- Plan state lives in the browser; approval is not stored on a server.

## Run it
Backend (Python 3.12):
```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
python -m unittest discover -s tests
```
Frontend (Node 20.19+ or 22.12+):
```bash
cd frontend
npm ci
npm run dev
```
Evaluation on your test posts: `python evaluation/evaluate.py test_posts.csv`

## Deploy
- **Render:** root directory `backend`, build `pip install -r requirements.txt`, start
  `uvicorn main:app --host 0.0.0.0 --port $PORT`. Set `ALLOWED_ORIGINS` to the Vercel URL.
- **Vercel:** root directory `frontend`. Set `VITE_API_URL` to the Render URL.

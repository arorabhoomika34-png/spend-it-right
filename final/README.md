# Spend It Right

AI-native creator campaign planning prototype for marketing managers.

## What it does
- **Trend Scout** forecasts campaign-relevant topic momentum from historical content.
- **Influencer Intel** uses a team-trained Random Forest to estimate future creator views with calibrated creator-level 80% prediction intervals.
- **Campaign Auditor** recalculates campaign/content fit and flags unusual historical patterns for review.
- **Decision Engine** builds a budget-aware creator portfolio using a transparent greedy value-per-rupee heuristic.
- **Campaign Copilot** accepts free-text follow-ups grounded in the current campaign: budget changes, safer/reach/fit-first replans, creator explanations, trend questions, value questions, and uncertainty explanations.

> Creator campaign fees are simulated for the prototype. Historical data, model predictions, fit calculations, trend calculations and review signals are model/data-derived.

## Local setup

### Backend
Requires Python 3.12. The persisted scikit-learn model was saved with scikit-learn 1.6.1, so keep that version pinned.

```bash
cd backend
python -m venv venv
# Windows: venv\\Scripts\\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Backend: `http://127.0.0.1:8000`  
Swagger: `http://127.0.0.1:8000/docs`

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend: `http://localhost:5173`

## Copilot examples
- `Cut my budget to 6 lakh`
- `Give me a safer plan`
- `Prioritize strong brand fit`
- `Maximize reach`
- `Why did you select Kenny Sebastian?`
- `Why not PBS Eons?`
- `Which creator gives the best value for money?`
- `Explain the strongest trend signal`
- `What does the 80% prediction range mean?`

The Copilot is intentionally grounded in deterministic backend functions, so the demo does not require an external LLM API key and numerical claims come from campaign data. An LLM intent layer can be added later without replacing the trained performance model.

## Model validation
Technical validation metrics are available through `/model-info` and the UI's **Model validation** panel rather than dominating the manager-facing decision surface.

## Important methodology note
Prediction intervals are calibrated at the creator level. The product does **not** sum individual upper bounds and label that sum as a calibrated portfolio-level interval.

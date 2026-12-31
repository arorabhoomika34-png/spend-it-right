"""Spend It Right API."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import ALLOWED_ORIGINS, DEFAULT_MAX_CREATORS
from schemas import BriefRequest, CopilotRequest, PlanState
from services import copilot, influencer, llm
from services.auditor import understand
from services.nlu import parse_brief
from services.planner import build_plan
from services.store import get_store

store = get_store()
app = FastAPI(title="Spend It Right API", version="3.0")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]})


@app.get("/")
def home():
    return {"status": "Spend It Right backend running", "version": "3.0"}


@app.get("/health")
def health():
    return {"status": "healthy", "creators_loaded": len(store.candidates),
            "prediction_source": store.prediction_source, "language_model": llm.enabled()}


@app.get("/model-info")
def model_info():
    return influencer.model_info(store)


@app.post("/campaign/from-brief")
def from_brief(request: BriefRequest):
    """Plan from a sentence. Asks only when the answer would change the plan."""
    parsed = parse_brief(request.brief)
    intent = understand(parsed["goal"], store.vocabulary)
    extra = [] if intent["concepts"] else llm.product_terms(parsed["goal"], store.vocabulary)
    if not intent["product"] and not extra:
        return {"status": "needs_info", "question": "What product or category is this campaign for?",
                "options": ["Sunscreen", "Mobile game", "Laptop", "Running shoes"], "append": " Product: "}
    if not parsed["budget"]:
        return {"status": "needs_info", "question": "What budget should I plan within?",
                "options": ["₹6 lakh", "₹10 lakh", "₹25 lakh"], "append": " Budget "}
    state = PlanState(goal=parsed["goal"], budget=parsed["budget"], preference=parsed["preference"],
                      max_creators=parsed["max_creators"] or DEFAULT_MAX_CREATORS,
                      extra_terms=extra).model_dump()
    return {"status": "ok", "plan": build_plan(store, state)}


@app.post("/campaign/plan")
def plan(state: PlanState):
    return build_plan(store, state.model_dump())


@app.post("/copilot")
def ask(request: CopilotRequest):
    previous = request.previous.model_dump() if request.previous else None
    return copilot.answer(store, request.message, request.state.model_dump(), previous)

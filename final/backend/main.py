"""Spend It Right API."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from config import ALLOWED_ORIGINS, MAX_CREATORS_LIMIT, MAX_GOAL_LENGTH
from schemas import CampaignPlan, CampaignRequest, CopilotRequest, CopilotResponse, Health, ModelInfo
from services import influencer
from services.copilot import answer as copilot_answer
from services.planner import build_plan
from services.store import get_store
store=get_store()
app=FastAPI(title="Spend It Right API",description="AI-native creator campaign planning backend",version="2.0")
app.add_middleware(CORSMiddleware,allow_origins=ALLOWED_ORIGINS,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
@app.exception_handler(RequestValidationError)
async def validation_error(request:Request,exc:RequestValidationError):
    detail=[{"loc":list(e["loc"]),"msg":e["msg"],"type":e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422,content={"detail":detail})
@app.get("/")
def home(): return {"status":"Spend It Right backend running","version":"2.0"}
@app.get("/health",response_model=Health)
def health(): return influencer.health(store)
@app.get("/model-info",response_model=ModelInfo)
def model_info(): return influencer.model_info(store)
def _reject(m): raise HTTPException(status_code=400,detail=m)
def _validate(goal,budget,max_creators):
    if not goal.strip(): _reject("Campaign goal cannot be empty.")
    if len(goal)>MAX_GOAL_LENGTH:_reject(f"Campaign goal must be {MAX_GOAL_LENGTH} characters or fewer.")
    if budget<=0 or not math.isfinite(float(budget)):_reject("Budget must be a positive finite number.")
    if max_creators<=0 or max_creators>MAX_CREATORS_LIMIT:_reject(f"max_creators must be between 1 and {MAX_CREATORS_LIMIT}.")
@app.post("/campaign/plan",response_model=CampaignPlan)
def create_campaign_plan(request:CampaignRequest):
    _validate(request.goal,request.budget,request.max_creators)
    return build_plan(store,request.goal.strip(),float(request.budget),int(request.max_creators),request.preference)
@app.post("/copilot",response_model=CopilotResponse)
def copilot(request:CopilotRequest):
    _validate(request.goal,request.budget,request.max_creators)
    return copilot_answer(store,request.message,request.goal.strip(),float(request.budget),int(request.max_creators),request.preference)

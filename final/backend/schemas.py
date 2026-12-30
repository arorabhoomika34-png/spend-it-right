"""API request and response schemas."""
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

Preference = Literal["balanced", "safer", "reach", "fit"]

class CampaignRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=2000)
    budget: float = Field(gt=0)
    max_creators: int = Field(default=8, ge=1, le=50)
    preference: Preference = "balanced"

class Creator(BaseModel):
    channel_id: str
    creator_name: str
    category: str
    simulated_price: int
    expected_views: int
    views_low_80: int
    views_high_80: int
    brand_fit: str
    fit_percentile: float
    review_risk: str
    auditor_decision: str
    value_per_rupee: float

class ExcludedCreator(BaseModel):
    channel_id: str
    creator_name: str
    category: str
    simulated_price: int
    expected_views: int
    brand_fit: str
    review_risk: str
    reason: str

class TrendSignal(BaseModel):
    topic: str
    direction: str
    mentions: int
    current_share: Optional[float]
    forecast_share: Optional[float]
    change_pp: Optional[float]

class TrendResult(BaseModel):
    topics_checked: List[str]
    signals: List[TrendSignal]

class Methodology(BaseModel):
    performance_model: str
    prediction_target: str
    prediction_interval: str
    brand_fit: str
    review_risk: str
    allocation: str
    creator_prices: str

class CampaignPlan(BaseModel):
    campaign_goal: str
    preference: Preference = "balanced"
    budget: int
    total_spend: int
    budget_remaining: int
    creators_selected: int
    expected_total_views: int
    creators: List[Creator]
    excluded_creators: List[ExcludedCreator]
    trend_scout: TrendResult
    methodology: Methodology

class CopilotRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    goal: str = Field(min_length=1, max_length=2000)
    budget: float = Field(gt=0)
    max_creators: int = Field(default=8, ge=1, le=50)
    preference: Preference = "balanced"

class CopilotResponse(BaseModel):
    reply: str
    action: str = "answer"
    updated_plan: Optional[CampaignPlan] = None
    preference: Preference = "balanced"
    budget: Optional[int] = None

class ModelInfo(BaseModel):
    model: str
    model_type: str
    mae: float
    r2: float
    coverage_80: float
    features: int

class Health(BaseModel):
    status: str
    model_loaded: bool
    creators_loaded: int
    creator_profiles_loaded: int

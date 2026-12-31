"""Request schemas. The client holds the plan state and sends it back each turn."""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator
from config import DEFAULT_MAX_CREATORS, MAX_CREATORS_LIMIT, MAX_TEXT

Preference = Literal["balanced", "safer", "reach", "fit"]


class PlanState(BaseModel):
    goal: str = Field(min_length=1, max_length=MAX_TEXT)
    budget: float = Field(gt=0, le=1e10, allow_inf_nan=False)
    preference: Preference = "balanced"
    max_creators: int = Field(default=DEFAULT_MAX_CREATORS, ge=1, le=MAX_CREATORS_LIMIT)
    excluded: List[str] = Field(default_factory=list, max_length=500)
    excluded_categories: List[str] = Field(default_factory=list, max_length=30)
    pinned: List[str] = Field(default_factory=list, max_length=MAX_CREATORS_LIMIT)
    extra_terms: List[str] = Field(default_factory=list, max_length=6)

    @field_validator("goal")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("Campaign goal cannot be empty.")
        return value.strip()


class BriefRequest(BaseModel):
    brief: str = Field(min_length=1, max_length=MAX_TEXT)


class CopilotRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_TEXT)
    state: PlanState
    previous: Optional[PlanState] = None

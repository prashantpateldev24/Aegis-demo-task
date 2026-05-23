"""Policy recommendation schema."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PolicyRecommendation(BaseModel):
    policy: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    rationale: str = ""

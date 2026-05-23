"""Risk finding schema."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RiskTier(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class RiskSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class RiskFinding(BaseModel):
    rule_id: str
    title: str
    severity: RiskSeverity
    description: str
    evidence: list[str] = Field(default_factory=list)

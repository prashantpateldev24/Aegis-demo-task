"""Agent record and graph schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from src.schemas.policy import PolicyRecommendation
from src.schemas.risk import RiskFinding, RiskTier


class AgentRecord(BaseModel):
    agent_id: str
    nhi_id: str | None = None
    host_id: str | None = None
    pid: int | None = None
    workload_id: str | None = None
    repos: list[str] = Field(default_factory=list)

    framework: str | None = None
    provider: str | None = None
    model: str | None = None
    data_classes: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    destinations: list[str] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)

    event_ids: list[str] = Field(default_factory=list)
    first_seen: datetime | None = None
    last_seen: datetime | None = None

    correlation_confidence: float = 0.0
    correlation_notes: list[str] = Field(default_factory=list)

    risk_score: int = 0
    risk_tier: RiskTier = RiskTier.LOW
    risk_findings: list[RiskFinding] = Field(default_factory=list)
    recommended_policy: PolicyRecommendation | None = None

    uses_aegislib: bool = False
    baseline_tools: set[str] = Field(default_factory=set)

    def to_summary(self) -> dict:
        policy_name = (
            self.recommended_policy.policy
            if self.recommended_policy
            else None
        )
        return {
            "agent_id": self.agent_id,
            "nhi_id": self.nhi_id,
            "workload_id": self.workload_id,
            "framework": self.framework,
            "provider": self.provider,
            "data_classes": sorted(self.data_classes),
            "tools": sorted(self.tools),
            "risk_score": self.risk_score,
            "risk_tier": self.risk_tier.value,
            "recommended_policy": policy_name,
            "correlation_confidence": round(self.correlation_confidence, 3),
        }


class GraphNode(BaseModel):
    id: str
    label: str
    type: str


class GraphEdge(BaseModel):
    source: str
    target: str
    label: str | None = None


class AgentGraph(BaseModel):
    agent_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]

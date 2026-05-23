"""Composite risk scorer — scope, sensitivity, autonomy, drift."""

from __future__ import annotations

from src.schemas.agent import AgentRecord
from src.schemas.risk import RiskFinding, RiskSeverity, RiskTier

SENSITIVE_CLASSES = {
    "PHI",
    "PII",
    "PCI",
    "SSN",
    "CLAIMS_DATA",
    "HIPAA",
    "FINANCIAL",
}


class RiskScorer:
    def score(self, agent: AgentRecord, findings: list[RiskFinding]) -> AgentRecord:
        scope = self._scope_score(agent)
        sensitivity = self._sensitivity_score(agent)
        autonomy = self._autonomy_score(agent)
        drift = self._drift_score(agent)

        rule_boost = 0
        for f in findings:
            if f.severity == RiskSeverity.HIGH:
                rule_boost += 18
            elif f.severity == RiskSeverity.MEDIUM:
                rule_boost += 10
            else:
                rule_boost += 4

        composite = min(
            100,
            int(scope * 0.25 + sensitivity * 0.30 + autonomy * 0.20 + drift * 0.25 + rule_boost),
        )
        agent.risk_score = composite
        agent.risk_tier = self._tier(composite)
        agent.risk_findings = findings
        return agent

    def _scope_score(self, agent: AgentRecord) -> int:
        tool_count = len(agent.tools) + len(agent.permissions)
        if tool_count >= 6:
            return 90
        if tool_count >= 4:
            return 70
        if tool_count >= 2:
            return 50
        return 25

    def _sensitivity_score(self, agent: AgentRecord) -> int:
        classes = {dc.upper().replace(" ", "_") for dc in agent.data_classes}
        if classes & SENSITIVE_CLASSES or any("phi" in c.lower() for c in agent.data_classes):
            return 95
        if classes:
            return 60
        return 20

    def _autonomy_score(self, agent: AgentRecord) -> int:
        autonomous_markers = (
            "external_llm_call",
            "auto_execute",
            "unsupervised",
            "agent_loop",
        )
        tools_joined = " ".join(agent.tools).lower()
        if any(m in tools_joined for m in autonomous_markers):
            return 85
        if agent.framework in ("langchain", "crewai", "mcp_enabled", "direct_sdk_or_agentic_llm"):
            return 65
        return 30

    def _drift_score(self, agent: AgentRecord) -> int:
        if not agent.baseline_tools:
            return 15
        unexpected = [t for t in agent.tools if t not in agent.baseline_tools]
        if not unexpected:
            return 10
        ratio = len(unexpected) / max(len(agent.tools), 1)
        return min(100, int(40 + ratio * 60))

    @staticmethod
    def _tier(score: int) -> RiskTier:
        if score >= 70:
            return RiskTier.HIGH
        if score >= 40:
            return RiskTier.MEDIUM
        return RiskTier.LOW

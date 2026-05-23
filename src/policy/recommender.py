"""Policy recommender with evidence chain."""

from __future__ import annotations

from src.schemas.agent import AgentRecord
from src.schemas.policy import PolicyRecommendation
from src.schemas.risk import RiskFinding, RiskSeverity
from src.risk.detector import EXTERNAL_LLM_PROVIDERS, RiskDetector

POLICY_PHI = "phi-handling-v3"
POLICY_EGRESS = "external-egress-redact"
POLICY_AUDIT = "audit-all-llm-calls"


class PolicyRecommender:
    def recommend(
        self, agent: AgentRecord, findings: list[RiskFinding] | None = None
    ) -> PolicyRecommendation:
        findings = findings or []
        evidence: list[str] = []
        confidence = 0.5

        has_phi = any(
            "phi" in dc.lower() or dc.upper() in ("PHI", "HIPAA")
            for dc in agent.data_classes
        )
        external = RiskDetector()._uses_external_llm(agent)
        uses_llm = external or agent.provider or any(
            "llm" in d.lower() for d in agent.destinations
        )

        if has_phi:
            evidence.append("Agent accessed PHI")
        if external:
            evidence.append("Agent called external LLM provider")
        if not agent.uses_aegislib and not any("aegislib" in i for i in agent.imports):
            evidence.append("Agent does not use aegislib")
        if agent.tools:
            evidence.append(f"Tools in use: {', '.join(sorted(agent.tools)[:5])}")

        if has_phi and external:
            policy = POLICY_PHI
            confidence = 0.91
            if not evidence:
                evidence = ["PHI + external LLM detected"]
        elif external:
            policy = POLICY_EGRESS
            confidence = 0.82
        elif uses_llm:
            policy = POLICY_AUDIT
            confidence = 0.74
        else:
            policy = POLICY_AUDIT
            confidence = 0.55
            evidence.append("Default audit policy for agentic workload")

        high_rules = [f for f in findings if f.severity == RiskSeverity.HIGH]
        if high_rules:
            confidence = min(0.99, confidence + 0.05 * len(high_rules))

        rec = PolicyRecommendation(
            policy=policy,
            confidence=round(confidence, 2),
            evidence=evidence,
            rationale=self._rationale(policy, has_phi, external, uses_llm),
        )
        agent.recommended_policy = rec
        return rec

    @staticmethod
    def _rationale(policy: str, phi: bool, external: bool, llm: bool) -> str:
        if policy == POLICY_PHI:
            return "PHI exposure to external LLM requires strict PHI handling controls."
        if policy == POLICY_EGRESS:
            return "External LLM egress detected; apply redaction on outbound prompts/responses."
        if llm:
            return "LLM usage detected; enforce comprehensive audit logging."
        return "Baseline audit policy for monitored agent workloads."

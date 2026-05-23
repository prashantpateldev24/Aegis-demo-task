"""Risk detection — three required rules plus supporting checks."""

from __future__ import annotations

from src.schemas.agent import AgentRecord
from src.schemas.risk import RiskFinding, RiskSeverity

EXTERNAL_LLM_PROVIDERS = {
    "anthropic",
    "openai",
    "google",
    "cohere",
    "together",
    "external_llm",
    "azure_openai",
    "bedrock",
}

EXTERNAL_DESTINATION_MARKERS = (
    "api.anthropic.com",
    "api.openai.com",
    "external_llm",
    "generativelanguage.googleapis.com",
)

AGENT_FRAMEWORK_IMPORTS = ("langchain", "crewai", "autogen", "langgraph")


class RiskDetector:
    def detect(self, agent: AgentRecord) -> list[RiskFinding]:
        findings: list[RiskFinding] = []
        findings.extend(self._rule_phi_external_llm(agent))
        findings.extend(self._rule_no_aegis_sdk(agent))
        findings.extend(self._rule_unexpected_tool(agent))
        return findings

    def _rule_phi_external_llm(self, agent: AgentRecord) -> list[RiskFinding]:
        has_phi = any(
            dc.upper() in ("PHI", "HIPAA", "HEALTH_RECORDS") or "phi" in dc.lower()
            for dc in agent.data_classes
        )
        external = self._uses_external_llm(agent)
        if has_phi and external:
            return [
                RiskFinding(
                    rule_id="R1_PHI_EXTERNAL_LLM",
                    title="PHI sent to external LLM",
                    severity=RiskSeverity.HIGH,
                    description=(
                        "Agent processes PHI-class data and communicates with "
                        "an external LLM provider."
                    ),
                    evidence=[
                        f"data_classes includes PHI: {agent.data_classes}",
                        f"external destination/provider: {agent.destinations or agent.provider}",
                    ],
                )
            ]
        return []

    def _rule_no_aegis_sdk(self, agent: AgentRecord) -> list[RiskFinding]:
        imports_lower = [i.lower() for i in agent.imports]
        has_framework = any(fw in " ".join(imports_lower) for fw in AGENT_FRAMEWORK_IMPORTS)
        has_framework = has_framework or agent.framework in (
            "langchain",
            "crewai",
            "autogen",
            "direct_sdk_or_agentic_llm",
            "mcp_enabled",
        )
        uses_aegis = agent.uses_aegislib or any("aegislib" in i for i in imports_lower)

        if has_framework and not uses_aegis:
            severity = (
                RiskSeverity.HIGH
                if agent.framework in ("langchain", "crewai", "direct_sdk_or_agentic_llm")
                else RiskSeverity.MEDIUM
            )
            return [
                RiskFinding(
                    rule_id="R2_NO_AEGIS_SDK",
                    title="Agent framework without Aegis SDK",
                    severity=severity,
                    description=(
                        "Repository or runtime signals show an agent framework "
                        "without aegislib instrumentation."
                    ),
                    evidence=[
                        f"framework detected: {agent.framework}",
                        f"imports: {agent.imports or 'none'}",
                        "aegislib not present",
                    ],
                )
            ]
        return []

    def _rule_unexpected_tool(self, agent: AgentRecord) -> list[RiskFinding]:
        if not agent.baseline_tools:
            return []
        unexpected = [t for t in agent.tools if t not in agent.baseline_tools]
        if unexpected:
            return [
                RiskFinding(
                    rule_id="R3_UNEXPECTED_TOOL",
                    title="Unexpected tool or permission use",
                    severity=RiskSeverity.HIGH,
                    description=(
                        "Agent invoked tools outside its established baseline set."
                    ),
                    evidence=[
                        f"baseline tools: {sorted(agent.baseline_tools)}",
                        f"unexpected tools: {unexpected}",
                    ],
                )
            ]
        return []

    def _uses_external_llm(self, agent: AgentRecord) -> bool:
        if agent.provider and agent.provider.lower() in EXTERNAL_LLM_PROVIDERS:
            return True
        for dest in agent.destinations:
            lower = dest.lower()
            if any(marker in lower for marker in EXTERNAL_DESTINATION_MARKERS):
                return True
            if "external" in lower and "llm" in lower:
                return True
        return False

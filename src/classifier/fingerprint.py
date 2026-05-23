"""Deterministic fingerprint classifier — framework and agent pattern detection."""

from __future__ import annotations

from src.schemas.agent import AgentRecord
from src.schemas.canonical import CanonicalEvent

EXTERNAL_LLM_HOSTS = {
    "api.anthropic.com",
    "api.openai.com",
    "generativelanguage.googleapis.com",
    "api.cohere.com",
    "api.together.xyz",
}

EXTERNAL_LLM_PROVIDERS = {
    "anthropic",
    "openai",
    "google",
    "cohere",
    "together",
    "external_llm",
}


class FingerprintClassifier:
    """Rule-based classifier; production would train on labeled manifests + runtime traces."""

    def classify_agent(self, agent: AgentRecord) -> str:
        framework = self._from_imports(agent.imports)
        if framework:
            agent.framework = framework
            return framework

        if agent.framework:
            return agent.framework

        for dest in agent.destinations:
            host = dest.replace("https://", "").split("/")[0]
            if host in EXTERNAL_LLM_HOSTS or "anthropic" in dest or "openai" in dest:
                agent.framework = "direct_sdk_or_agentic_llm"
                return agent.framework

        if agent.provider and agent.provider.lower() in EXTERNAL_LLM_PROVIDERS:
            agent.framework = "direct_sdk_or_agentic_llm"
            return agent.framework

        return agent.framework or "unknown"

    def classify_from_events(
        self, agent: AgentRecord, events: list[CanonicalEvent]
    ) -> str:
        for event in events:
            self._classify_event(agent, event)
        return self.classify_agent(agent)

    def _classify_event(self, agent: AgentRecord, event: CanonicalEvent) -> None:
        fw = self._from_imports(event.imports)
        if fw:
            agent.framework = self._pick(agent.framework, fw)

        for cfg in event.config_hints:
            lower = cfg.lower()
            if "mcp.json" in lower or ".cursor/" in lower or "mcp_config" in lower:
                agent.framework = self._pick(agent.framework, "mcp_enabled")

        dest = (event.destination or "").lower()
        for host in EXTERNAL_LLM_HOSTS:
            if host in dest:
                agent.framework = self._pick(agent.framework, "direct_sdk_or_agentic_llm")
                if not agent.provider and "anthropic" in host:
                    agent.provider = "anthropic"
                if not agent.provider and "openai" in host:
                    agent.provider = "openai"

        if event.framework_hint:
            agent.framework = self._pick(agent.framework, event.framework_hint)

    @staticmethod
    def _from_imports(imports: list[str]) -> str | None:
        joined = " ".join(imports).lower()
        if "langchain" in joined:
            return "langchain"
        if "crewai" in joined:
            return "crewai"
        if "autogen" in joined:
            return "autogen"
        if "aegislib" in joined:
            return None
        return None

    @staticmethod
    def _pick(current: str | None, new: str) -> str:
        if not current or current == "unknown":
            return new
        if current == new:
            return current
        order = ["unknown", "mcp_enabled", "direct_sdk_or_agentic_llm", "autogen", "crewai", "langchain"]
        try:
            return new if order.index(new) > order.index(current) else current
        except ValueError:
            return new

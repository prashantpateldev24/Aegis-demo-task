"""End-to-end discovery pipeline orchestration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.classifier.fingerprint import FingerprintClassifier
from src.correlator.correlator import IdentityCorrelator
from src.graph.builder import build_agent_graph
from src.ingestion.processor import EventProcessor
from src.normalizer.normalizer import EventNormalizer
from src.policy.recommender import PolicyRecommender
from src.risk.detector import RiskDetector
from src.risk.scorer import RiskScorer
from src.schemas.agent import AgentRecord
from src.schemas.canonical import CanonicalEvent


class DiscoveryPipeline:
    def __init__(self) -> None:
        self.processor = EventProcessor()
        self.normalizer = EventNormalizer()
        self.correlator = IdentityCorrelator()
        self.classifier = FingerprintClassifier()
        self.risk_detector = RiskDetector()
        self.risk_scorer = RiskScorer()
        self.policy_recommender = PolicyRecommender()
        self._event_index: dict[str, list[CanonicalEvent]] = {}

    @property
    def agents(self) -> dict[str, AgentRecord]:
        return self.correlator.agents

    def run_raw_events(self, raw_events: list[dict[str, Any]]) -> list[AgentRecord]:
        canonical: list[CanonicalEvent] = []
        for raw in raw_events:
            event_type, payload = self.processor.parse_payload(raw)
            self.processor.validate(payload)
            event = self.normalizer.normalize(event_type, payload)
            canonical.append(event)

        self.correlator.ingest_events(canonical)

        for agent in self.correlator.agents.values():
            agent_events = [
                e
                for e in canonical
                if e.event_id in agent.event_ids
            ]
            self._event_index[agent.agent_id] = agent_events
            self._establish_baseline(agent, agent_events)
            self.classifier.classify_from_events(agent, agent_events)
            self.classifier.classify_agent(agent)
            findings = self.risk_detector.detect(agent)
            self.risk_scorer.score(agent, findings)
            self.policy_recommender.recommend(agent, findings)

        return list(self.correlator.agents.values())

    def run_file(self, path: str | Path) -> list[AgentRecord]:
        events = self.processor.load_file(path)
        return self.run_raw_events(events)

    def run_directory(self, directory: str | Path) -> list[AgentRecord]:
        events = self.processor.load_directory(directory)
        return self.run_raw_events(events)

    def _establish_baseline(
        self, agent: AgentRecord, events: list[CanonicalEvent]
    ) -> None:
        """First-wave tools from early events form baseline; later drift triggers R3."""
        if agent.baseline_tools:
            return
        sorted_events = sorted(events, key=lambda e: e.timestamp)
        if len(sorted_events) <= 1:
            agent.baseline_tools = set(agent.tools)
            return
        cutoff = max(1, len(sorted_events) // 2)
        baseline: set[str] = set()
        for event in sorted_events[:cutoff]:
            baseline.update(event.tools_called)
        agent.baseline_tools = baseline

    def export_results(self) -> dict[str, Any]:
        agents_out = []
        for agent in self.correlator.agents.values():
            summary = agent.to_summary()
            if agent.recommended_policy:
                summary["policy_recommendation"] = agent.recommended_policy.model_dump()
            summary["risk_findings"] = [f.model_dump() for f in agent.risk_findings]
            summary["graph"] = build_agent_graph(agent).model_dump()
            agents_out.append(summary)
        return {"agents": agents_out, "count": len(agents_out)}

    def save_output(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.export_results(), indent=2, default=str), encoding="utf-8")

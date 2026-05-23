"""Identity correlator — merges canonical events into agent records."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from src.schemas.agent import AgentRecord
from src.schemas.canonical import CanonicalEvent

TIME_WINDOW = timedelta(minutes=5)


class IdentityCorrelator:
    def __init__(self, time_window: timedelta = TIME_WINDOW) -> None:
        self.time_window = time_window
        self._agents: dict[str, AgentRecord] = {}
        self._fingerprint_to_agent: dict[str, str] = {}
        self._counter = 0

    @property
    def agents(self) -> dict[str, AgentRecord]:
        return self._agents

    def ingest_events(
        self,
        events: list[CanonicalEvent],
        on_event: Callable[[CanonicalEvent, AgentRecord], None] | None = None,
    ) -> list[AgentRecord]:
        ordered = sorted(events, key=lambda e: e.timestamp)
        for event in ordered:
            agent = self.correlate(event)
            if on_event:
                on_event(event, agent)
        return list(self._agents.values())

    def correlate(self, event: CanonicalEvent) -> AgentRecord:
        fp = event.fingerprint()
        if fp in self._fingerprint_to_agent:
            return self._agents[self._fingerprint_to_agent[fp]]

        candidates = self._score_candidates(event)
        if candidates:
            best_id, score, notes = candidates[0]
            agent = self._agents[best_id]
            self._merge_event(agent, event, score, notes)
            self._register_fingerprint(fp, agent.agent_id)
            return agent

        agent = self._create_agent(event)
        self._agents[agent.agent_id] = agent
        self._register_fingerprint(fp, agent.agent_id)
        return agent

    def _register_fingerprint(self, fp: str, agent_id: str) -> None:
        self._fingerprint_to_agent[fp] = agent_id

    def _score_candidates(
        self, event: CanonicalEvent
    ) -> list[tuple[str, float, list[str]]]:
        scored: list[tuple[str, float, list[str]]] = []
        for agent_id, agent in self._agents.items():
            score, notes = self._match_score(agent, event)
            if score > 0:
                scored.append((agent_id, score, notes))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def _match_score(self, agent: AgentRecord, event: CanonicalEvent) -> tuple[float, list[str]]:
        score = 0.0
        notes: list[str] = []

        if event.nhi_id and agent.nhi_id:
            if event.nhi_id == agent.nhi_id:
                score += 40
                notes.append("nhi_id match")
            else:
                return 0.0, ["conflicting nhi_id"]

        if event.host_id and agent.host_id and event.pid is not None and agent.pid is not None:
            if event.host_id == agent.host_id and event.pid == agent.pid:
                score += 35
                notes.append("host_id+pid match")
            elif event.host_id == agent.host_id and event.pid != agent.pid:
                return 0.0, ["different pid on same host — separate agent"]

        if event.workload_id and agent.workload_id:
            if event.workload_id == agent.workload_id:
                score += 30
                notes.append("workload_id match")
            else:
                return 0.0, ["conflicting workload_id"]

        if self._within_time_window(agent, event):
            score += 15
            notes.append("time-window match (±5m)")
        elif agent.last_seen and event.timestamp:
            delta = abs((event.timestamp - agent.last_seen).total_seconds())
            if delta > self.time_window.total_seconds() * 12:
                if score < 30:
                    return 0.0, ["outside correlation window with weak keys"]

        if score == 0:
            if event.workload_id and not agent.workload_id and event.nhi_id == agent.nhi_id:
                score = 25
                notes.append("partial: nhi_id only, workload pending")
            elif event.nhi_id and not agent.nhi_id and event.host_id == agent.host_id:
                score = 20
                notes.append("partial: host match, nhi pending")

        return score, notes

    def _within_time_window(self, agent: AgentRecord, event: CanonicalEvent) -> bool:
        if not agent.first_seen or not agent.last_seen:
            return True
        start = agent.first_seen - self.time_window
        end = agent.last_seen + self.time_window
        return start <= event.timestamp <= end

    def _create_agent(self, event: CanonicalEvent) -> AgentRecord:
        self._counter += 1
        agent_id = f"agent_{self._counter:03d}"
        agent = AgentRecord(
            agent_id=agent_id,
            nhi_id=event.nhi_id,
            host_id=event.host_id,
            pid=event.pid,
            workload_id=event.workload_id,
            first_seen=event.timestamp,
            last_seen=event.timestamp,
            event_ids=[event.event_id],
            correlation_confidence=0.55,
            correlation_notes=["new agent from first event"],
        )
        self._apply_event_fields(agent, event)
        return agent

    def _merge_event(
        self,
        agent: AgentRecord,
        event: CanonicalEvent,
        match_score: float,
        notes: list[str],
    ) -> None:
        if event.event_id not in agent.event_ids:
            agent.event_ids.append(event.event_id)
        if agent.first_seen is None or event.timestamp < agent.first_seen:
            agent.first_seen = event.timestamp
        if agent.last_seen is None or event.timestamp > agent.last_seen:
            agent.last_seen = event.timestamp

        agent.nhi_id = agent.nhi_id or event.nhi_id
        agent.host_id = agent.host_id or event.host_id
        agent.pid = agent.pid if agent.pid is not None else event.pid
        agent.workload_id = agent.workload_id or event.workload_id

        self._apply_event_fields(agent, event)
        agent.correlation_notes = list(dict.fromkeys(agent.correlation_notes + notes))
        agent.correlation_confidence = min(0.99, agent.correlation_confidence + match_score / 200)

    def _apply_event_fields(self, agent: AgentRecord, event: CanonicalEvent) -> None:
        if event.repo and event.repo not in agent.repos:
            agent.repos.append(event.repo)
        if event.provider:
            agent.provider = event.provider
        if event.model:
            agent.model = event.model
        if event.framework_hint:
            agent.framework = self._resolve_framework(agent.framework, event.framework_hint)
        if event.destination and event.destination not in agent.destinations:
            agent.destinations.append(event.destination)
        for dc in event.data_classes:
            if dc not in agent.data_classes:
                agent.data_classes.append(dc)
        for tool in event.tools_called:
            if tool not in agent.tools:
                agent.tools.append(tool)
        for imp in event.imports:
            if imp not in agent.imports:
                agent.imports.append(imp)
        for perm in event.permissions:
            if perm not in agent.permissions:
                agent.permissions.append(perm)
        if any("aegislib" in i for i in agent.imports):
            agent.uses_aegislib = True

    @staticmethod
    def _resolve_framework(current: str | None, new_hint: str) -> str:
        priority = {
            "langchain": 4,
            "crewai": 4,
            "direct_sdk_or_agentic_llm": 3,
            "mcp_enabled": 3,
            "autogen": 3,
            "unknown": 1,
        }
        if not current:
            return new_hint
        if current == new_hint:
            return current
        if priority.get(new_hint, 2) > priority.get(current, 2):
            return new_hint
        return current

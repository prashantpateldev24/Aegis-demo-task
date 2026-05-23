"""Unit tests for correlation edge cases."""

from datetime import datetime, timezone

import pytest

from src.correlator.correlator import IdentityCorrelator
from src.schemas.canonical import CanonicalEvent, RawEventType


def _event(
    event_id: str,
    ts: str,
    *,
    nhi_id: str | None = None,
    host_id: str | None = None,
    pid: int | None = None,
    workload_id: str | None = None,
    framework_hint: str | None = None,
    source_event_id: str | None = None,
) -> CanonicalEvent:
    return CanonicalEvent(
        event_id=event_id,
        source_type=RawEventType.RUNTIME,
        source_event_id=source_event_id or event_id,
        timestamp=datetime.fromisoformat(ts.replace("Z", "+00:00")),
        nhi_id=nhi_id,
        host_id=host_id,
        pid=pid,
        workload_id=workload_id,
        framework_hint=framework_hint,
    )


def test_partial_keys_merge_by_workload_then_nhi():
    correlator = IdentityCorrelator()
    e1 = _event("e1", "2026-05-22T10:00:00Z", host_id="h1", pid=100, workload_id="wl-a")
    e2 = _event("e2", "2026-05-22T10:03:00Z", nhi_id="nhi-a", workload_id="wl-a")
    correlator.ingest_events([e1, e2])
    assert len(correlator.agents) == 1
    agent = list(correlator.agents.values())[0]
    assert agent.workload_id == "wl-a"
    assert agent.nhi_id == "nhi-a"
    assert agent.host_id == "h1"


def test_same_host_different_pid_creates_two_agents():
    correlator = IdentityCorrelator()
    e1 = _event("e1", "2026-05-22T10:00:00Z", host_id="h1", pid=100)
    e2 = _event("e2", "2026-05-22T10:01:00Z", host_id="h1", pid=200)
    correlator.ingest_events([e1, e2])
    assert len(correlator.agents) == 2


def test_duplicate_event_not_double_counted():
    correlator = IdentityCorrelator()
    e1 = _event("e1", "2026-05-22T10:00:00Z", host_id="h1", pid=1, source_event_id="dup-1")
    e2 = _event("e1b", "2026-05-22T10:00:05Z", host_id="h1", pid=1, source_event_id="dup-1")
    correlator.ingest_events([e1, e2])
    agent = list(correlator.agents.values())[0]
    assert len(agent.event_ids) == 1


def test_conflicting_framework_hint_resolution():
    correlator = IdentityCorrelator()
    e1 = _event(
        "e1",
        "2026-05-22T10:00:00Z",
        workload_id="wl",
        framework_hint="autogen",
    )
    e2 = _event(
        "e2",
        "2026-05-22T10:01:00Z",
        workload_id="wl",
        framework_hint="langchain",
    )
    correlator.ingest_events([e1, e2])
    agent = list(correlator.agents.values())[0]
    assert agent.framework == "langchain"


def test_out_of_order_timestamps_still_correlate():
    correlator = IdentityCorrelator()
    later = _event("e2", "2026-05-22T10:05:00Z", nhi_id="nhi-x", workload_id="wl-x")
    earlier = _event("e1", "2026-05-22T10:00:00Z", host_id="h9", pid=9, workload_id="wl-x")
    correlator.ingest_events([later, earlier])
    assert len(correlator.agents) == 1
    agent = list(correlator.agents.values())[0]
    assert agent.nhi_id == "nhi-x"
    assert agent.first_seen <= agent.last_seen  # type: ignore[operator]


def test_time_window_links_weak_partial_match():
    correlator = IdentityCorrelator()
    e1 = _event("e1", "2026-05-22T10:00:00Z", nhi_id="only-nhi")
    e2 = _event("e2", "2026-05-22T10:04:00Z", nhi_id="only-nhi")
    correlator.ingest_events([e1, e2])
    assert len(correlator.agents) == 1
    assert list(correlator.agents.values())[0].correlation_confidence > 0.5

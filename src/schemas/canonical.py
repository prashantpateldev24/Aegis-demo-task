"""Canonical event schema — normalized representation of all raw signal types."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RawEventType(str, Enum):
    RUNTIME = "RuntimeEvent"
    NHI = "NHIManifest"
    CAPABILITY = "CapabilityHint"
    SAAS = "SaaSAuditEvent"


class CanonicalEvent(BaseModel):
    """Unified event after normalization; preserves provenance and partial identity keys."""

    event_id: str
    source_type: RawEventType
    source_event_id: str | None = None
    timestamp: datetime

    nhi_id: str | None = None
    host_id: str | None = None
    pid: int | None = None
    workload_id: str | None = None
    repo: str | None = None

    provider: str | None = None
    model: str | None = None
    framework_hint: str | None = None
    tools_called: list[str] = Field(default_factory=list)
    data_classes: list[str] = Field(default_factory=list)
    destination: str | None = None

    imports: list[str] = Field(default_factory=list)
    config_hints: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    raw_payload: dict[str, Any] = Field(default_factory=dict)

    def join_keys(self) -> dict[str, Any]:
        keys: dict[str, Any] = {}
        if self.nhi_id:
            keys["nhi_id"] = self.nhi_id
        if self.host_id and self.pid is not None:
            keys["host_pid"] = (self.host_id, self.pid)
        if self.workload_id:
            keys["workload_id"] = self.workload_id
        return keys

    def fingerprint(self) -> str:
        return f"{self.source_type.value}:{self.source_event_id or self.event_id}"

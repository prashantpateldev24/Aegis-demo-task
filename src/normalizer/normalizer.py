"""Normalizer — maps raw events into canonical schema."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

from src.schemas.canonical import CanonicalEvent, RawEventType


def _parse_timestamp(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    dt = date_parser.isoparse(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _as_list(value: list[str] | str | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return [str(v) for v in value]


class EventNormalizer:
    def normalize(self, event_type: RawEventType, raw: dict[str, Any]) -> CanonicalEvent:
        ts = _parse_timestamp(raw.get("timestamp") or raw.get("ts"))
        source_event_id = raw.get("event_id") or raw.get("id")
        event_id = source_event_id or str(uuid.uuid4())

        pid_raw = raw.get("pid")
        pid = int(pid_raw) if pid_raw is not None and str(pid_raw).isdigit() else None

        base = {
            "event_id": event_id,
            "source_type": event_type,
            "source_event_id": source_event_id,
            "timestamp": ts,
            "nhi_id": raw.get("nhi_id"),
            "host_id": raw.get("host_id"),
            "pid": pid,
            "workload_id": raw.get("workload_id"),
            "repo": raw.get("repo"),
            "provider": raw.get("provider"),
            "model": raw.get("model"),
            "framework_hint": raw.get("framework_hint"),
            "tools_called": _as_list(raw.get("tools_called")),
            "data_classes": _as_list(raw.get("data_classes")),
            "destination": raw.get("destination"),
            "imports": _as_list(raw.get("imports")),
            "permissions": _as_list(raw.get("permissions")),
            "config_hints": _as_list(raw.get("config_files")),
            "raw_payload": raw,
        }

        if event_type == RawEventType.RUNTIME:
            return self._normalize_runtime(base, raw)
        if event_type == RawEventType.NHI:
            return self._normalize_nhi(base, raw)
        if event_type == RawEventType.CAPABILITY:
            return self._normalize_capability(base, raw)
        return self._normalize_saas(base, raw)

    def _normalize_runtime(self, base: dict, raw: dict) -> CanonicalEvent:
        destinations = _as_list(raw.get("network_destinations"))
        if destinations and not base["destination"]:
            base["destination"] = destinations[0]
        if raw.get("tool"):
            base["tools_called"] = list(set(base["tools_called"] + [raw["tool"]]))
        return CanonicalEvent(**base)

    def _normalize_nhi(self, base: dict, raw: dict) -> CanonicalEvent:
        if raw.get("attached_workload"):
            base["workload_id"] = base["workload_id"] or raw["attached_workload"]
        return CanonicalEvent(**base)

    def _normalize_capability(self, base: dict, raw: dict) -> CanonicalEvent:
        if raw.get("detected_imports"):
            base["imports"] = _as_list(raw["detected_imports"])
        if raw.get("repo_path"):
            base["repo"] = base["repo"] or raw["repo_path"]
        return CanonicalEvent(**base)

    def _normalize_saas(self, base: dict, raw: dict) -> CanonicalEvent:
        action = raw.get("action") or ""
        resource = raw.get("resource") or ""
        if action and resource:
            base["tools_called"] = list(
                set(base["tools_called"] + [f"{action}:{resource}"])
            )
        if raw.get("tool"):
            base["tools_called"] = list(set(base["tools_called"] + [raw["tool"]]))
        return CanonicalEvent(**base)

    def stable_id(self, event: CanonicalEvent) -> str:
        material = (
            f"{event.source_type}|{event.source_event_id}|{event.timestamp.isoformat()}"
            f"|{event.nhi_id}|{event.host_id}|{event.pid}|{event.workload_id}"
        )
        return hashlib.sha256(material.encode()).hexdigest()[:16]

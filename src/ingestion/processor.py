"""Input event processor — accepts JSON files and validates raw event payloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from src.schemas.canonical import RawEventType


class RawEventPayload(BaseModel):
    """Loose schema for incoming raw events; all identity fields optional."""

    event_type: str | None = None
    type: str | None = None
    event_id: str | None = None
    id: str | None = None
    timestamp: str | None = None
    ts: str | None = None

    nhi_id: str | None = None
    host_id: str | None = None
    pid: int | str | None = None
    workload_id: str | None = None
    repo: str | None = None
    provider: str | None = None
    model: str | None = None
    framework_hint: str | None = None
    tools_called: list[str] | str | None = None
    data_classes: list[str] | str | None = None
    destination: str | None = None

    imports: list[str] | str | None = None
    permissions: list[str] | None = None
    config_files: list[str] | None = None
    network_destinations: list[str] | None = None
    action: str | None = None
    resource: str | None = None
    tool: str | None = None

    extra: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "allow"}


class EventProcessor:
    VALID_TYPES = {t.value for t in RawEventType}

    def parse_payload(self, data: dict[str, Any]) -> tuple[RawEventType, dict[str, Any]]:
        event_type = data.get("event_type") or data.get("type")
        if not event_type:
            raise ValueError("Missing event_type or type field")
        if event_type not in self.VALID_TYPES:
            raise ValueError(
                f"Unknown event type '{event_type}'. "
                f"Expected one of: {sorted(self.VALID_TYPES)}"
            )
        return RawEventType(event_type), data

    def load_file(self, path: str | Path) -> list[dict[str, Any]]:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(path)
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "events" in data:
            return data["events"]
        return [data]

    def load_directory(self, directory: str | Path) -> list[dict[str, Any]]:
        directory = Path(directory)
        events: list[dict[str, Any]] = []
        for path in sorted(directory.glob("*.json")):
            events.extend(self.load_file(path))
        return events

    def validate(self, data: dict[str, Any]) -> RawEventPayload:
        try:
            return RawEventPayload.model_validate(data)
        except ValidationError as exc:
            raise ValueError(f"Invalid event payload: {exc}") from exc

"""FastAPI service — ingestion, agents API, pipeline trigger."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.graph.builder import build_agent_graph
from src.pipeline import DiscoveryPipeline

app = FastAPI(
    title="Aegis Discovery MVP",
    description="Normalize, correlate, score risk, and recommend policy for AI agents.",
    version="1.0.0",
)

_pipeline = DiscoveryPipeline()


class IngestRequest(BaseModel):
    events: list[dict[str, Any]] = Field(default_factory=list)


class IngestFileRequest(BaseModel):
    path: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/events")
def ingest_events(body: IngestRequest) -> dict[str, Any]:
    try:
        agents = _pipeline.run_raw_events(body.events)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "ingested": len(body.events),
        "agents_updated": len(agents),
        "agents": [a.to_summary() for a in agents],
    }


@app.post("/events/file")
def ingest_file(body: IngestFileRequest) -> dict[str, Any]:
    path = Path(body.path)
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        agents = _pipeline.run_file(path)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "file": str(path),
        "agents_updated": len(agents),
        "agents": [a.to_summary() for a in agents],
    }


@app.post("/pipeline/run")
def run_pipeline(directory: str = "data/samples") -> dict[str, Any]:
    base = Path.cwd() / directory
    try:
        _pipeline.run_directory(base)
        return _pipeline.export_results()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/agents")
def list_agents() -> dict[str, Any]:
    return {
        "agents": [a.to_summary() for a in _pipeline.agents.values()],
        "count": len(_pipeline.agents),
    }


@app.get("/agents/{agent_id}")
def get_agent(agent_id: str) -> dict[str, Any]:
    agent = _pipeline.agents.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    out = agent.model_dump(mode="json")
    out["graph"] = build_agent_graph(agent).model_dump()
    return out


@app.get("/agents/{agent_id}/graph")
def get_agent_graph(agent_id: str) -> dict[str, Any]:
    agent = _pipeline.agents.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    return build_agent_graph(agent).model_dump()

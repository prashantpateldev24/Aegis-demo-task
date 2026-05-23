# Aegis Discovery — Technical Test Implementation

Python/FastAPI service that converts raw discovery signals from four sources into canonical AI agent records, detects risk, scores agents, and recommends policies with evidence.

## Requirements coverage

| Requirement | Implementation |
|-------------|----------------|
| 4 event types ingestion (JSON + API POST) | `EventProcessor`, `POST /events`, CLI |
| Normalizer + documented schemas | `CanonicalEvent`, `AgentRecord`, `RiskFinding`, `PolicyRecommendation` |
| Identity correlator (4 join keys) | `IdentityCorrelator` — nhi_id, host+pid, workload_id, ±5m window |
| Partial keys, multi-agent/host, duplicates, conflicting hints, out-of-order | Correlator + tests in `tests/test_correlator.py` |
| Fingerprint classifier (rules) | `FingerprintClassifier` |
| 3 risk rules | `RiskDetector` R1–R3 |
| Risk scorer 0–100 (4 factors) | `RiskScorer` |
| Policy recommender + evidence | `PolicyRecommender` |
| API `GET /agents`, `GET /agents/{id}` | `src/api.py` |
| Agent graph | `GET /agents/{id}/graph`, included in pipeline output |
| Correlation confidence | `correlation_confidence` on each agent |
| Sample inputs/outputs | `data/samples/`, `data/output/` |
| Docker | `Dockerfile`, `docker-compose.yml` |

## Setup

```bash
cd "/home/dev/Desktop/Task-prasant sir"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
```

## Run pipeline (CLI)

```bash
python cli.py run data/samples -o data/output/pipeline_result.json
```

## Run API

```bash
python cli.py serve
# or: uvicorn src.api:app --host 0.0.0.0 --port 8000
```

### Sample API commands

```bash
# Health
curl http://localhost:8000/health

# Run full sample directory through pipeline
curl -X POST "http://localhost:8000/pipeline/run?directory=data/samples"

# Ingest single event
curl -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -d '{"events":[{"event_type":"RuntimeEvent","event_id":"x1","timestamp":"2026-05-22T10:00:00Z","host_id":"h1","pid":1}]}'

# List agents
curl http://localhost:8000/agents

# Agent detail + graph
curl http://localhost:8000/agents/agent_001
curl http://localhost:8000/agents/agent_001/graph
```

## Docker

```bash
docker compose up --build
```

## Tests

```bash
pytest -q
```

## Schemas (summary)

### Canonical event (`CanonicalEvent`)

Normalized unit after ingestion: identity keys (`nhi_id`, `host_id`, `pid`, `workload_id`), capabilities (`tools_called`, `data_classes`, `destination`), framework hints, imports, timestamp.

### Agent (`AgentRecord`)

Merged correlated view: `agent_id`, identity, `framework`, `provider`, `data_classes`, `tools`, `risk_score`, `risk_tier`, `recommended_policy`, `correlation_confidence`.

### Risk finding (`RiskFinding`)

`rule_id`, `title`, `severity`, `description`, `evidence[]`.

### Policy (`PolicyRecommendation`)

`policy`, `confidence`, `evidence[]`, `rationale`.

## Fingerprint classifier → production ML

Current rules map imports/destinations/config to framework families. In production:

1. Collect labeled (repo manifest, runtime trace) → framework pairs.
2. Train gradient-boosted or transformer classifier on import graphs + network features.
3. Keep rules as override layer for compliance-critical patterns (PHI egress, MCP detection).

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for design decisions, trade-offs, limitations, and next steps.

## Known limitations

- In-memory store only (restarts clear state).
- Baseline tools inferred heuristically from early events.
- No real OPA enforcement or external connectors.
- Correlation confidence is heuristic, not calibrated.

## Sample output

After `python cli.py run data/samples`, see `data/output/pipeline_result.json` for full end-to-end JSON including graphs, risk findings, and policy evidence.

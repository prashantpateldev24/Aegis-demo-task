# Architecture Explanation

## Purpose

This service implements the core Aegis Discovery MVP path: **raw multi-source signals → canonical events → correlated agent records → risk findings → scored tier → policy recommendation with evidence**. The design mirrors how enterprise discovery products evolve: start with explainable rules and correlation keys, then harden with ML and policy engines later.

## Layered design

```
Ingestion → Normalization → Correlation → Classification → Risk → Policy → API/CLI
```

Each layer has a single responsibility:

1. **Ingestion** validates four event types (`RuntimeEvent`, `NHIManifest`, `CapabilityHint`, `SaaSAuditEvent`) from JSON files or HTTP POST. It does not interpret risk — only structure and type safety.

2. **Normalization** maps heterogeneous payloads into `CanonicalEvent`, preserving partial identity fields and provenance (`source_type`, `raw_payload`). Timestamps are normalized to UTC for time-window joins.

3. **Correlation** is the heart of the system. `IdentityCorrelator` scores candidate agents using four join dimensions: `nhi_id`, `host_id+pid`, `workload_id`, and ±5 minute time windows. Partial matches are allowed when scores exceed thresholds; conflicting `nhi_id` or `workload_id` blocks merges; same host with different `pid` always creates separate agents.

4. **Fingerprint classification** applies deterministic rules on imports, destinations, and config hints (e.g. `langchain` import, `api.anthropic.com`, `mcp.json`). Conflicting hints resolve via priority (repo framework beats weaker runtime hints).

5. **Risk detection** implements three required rules with explicit evidence strings. **Risk scoring** combines scope, sensitivity, autonomy, and drift into a 0–100 score mapped to LOW/MEDIUM/HIGH tiers.

6. **Policy recommendation** selects among three sample policies using capability and risk context, returning confidence and an evidence chain suitable for auditor review.

## Correlation trade-offs

- **Pros:** Explainable, fast, easy to tune per customer environment; works with incomplete signals.
- **Cons:** Heuristic scoring can mis-link agents that share workload names across teams; time-window-only links are weaker than cryptographic workload identity.
- **Production path:** Add entity resolution graph, probabilistic scores, and human-in-the-loop merge for low-confidence links.

## ML classifier evolution

The fingerprint classifier is intentionally rule-based. In production, labeled repo manifests + runtime traces would train a multiclass model (framework family, MCP vs SDK vs orchestrator). Rules remain as guardrails and for cold-start tenants with little training data.

## Known limitations

- In-memory agent store (no persistence across restarts).
- Baseline toolset inferred from first half of events — not from historical CMDB.
- No real OPA/Rego evaluation — policy output is recommendation only.
- Correlation confidence is heuristic, not calibrated probability.

## What to build next

- Persistent store (PostgreSQL) with agent versioning and event replay.
- Calibrated correlation confidence from labeled merge/no-merge pairs.
- OPA integration for policy enforcement, not just recommendation.
- Streaming ingestion (Kafka) and tenant isolation.
- Trained classifier shadow mode alongside rules.

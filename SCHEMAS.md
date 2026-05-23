# Documented Schemas

## Canonical event (`CanonicalEvent`)

| Field | Type | Description |
|-------|------|-------------|
| `event_id` | string | Unique normalized event id |
| `source_type` | enum | `RuntimeEvent`, `NHIManifest`, `CapabilityHint`, `SaaSAuditEvent` |
| `timestamp` | datetime (UTC) | Event time for window correlation |
| `nhi_id` | string? | Cloud identity / role id |
| `host_id` | string? | Runtime host |
| `pid` | int? | Process id (paired with host_id) |
| `workload_id` | string? | Workload / deployment id |
| `repo` | string? | Repository path |
| `provider` | string? | LLM provider |
| `framework_hint` | string? | Hint before classification |
| `tools_called` | string[] | Tools invoked |
| `data_classes` | string[] | e.g. PHI, PII |
| `destination` | string? | Network / egress target |
| `imports` | string[] | Detected Python imports |
| `config_hints` | string[] | e.g. mcp.json paths |

## Agent (`AgentRecord`)

| Field | Type | Description |
|-------|------|-------------|
| `agent_id` | string | Correlated agent identifier |
| `nhi_id`, `host_id`, `pid`, `workload_id` | partial identity | Merged from events |
| `framework` | string? | Classified stack (langchain, crewai, …) |
| `provider` | string? | LLM vendor |
| `data_classes`, `tools` | string[] | Aggregated capabilities |
| `risk_score` | int 0–100 | Composite score |
| `risk_tier` | LOW / MEDIUM / HIGH | Tier from score |
| `risk_findings` | RiskFinding[] | Explainable rule hits |
| `recommended_policy` | PolicyRecommendation? | Best policy + evidence |
| `correlation_confidence` | float 0–1 | Heuristic merge confidence |

## Risk finding (`RiskFinding`)

| Field | Type |
|-------|------|
| `rule_id` | string |
| `title` | string |
| `severity` | LOW / MEDIUM / HIGH |
| `description` | string |
| `evidence` | string[] |

## Policy recommendation (`PolicyRecommendation`)

| Field | Type |
|-------|------|
| `policy` | `phi-handling-v3` \| `external-egress-redact` \| `audit-all-llm-calls` |
| `confidence` | float 0–1 |
| `evidence` | string[] |
| `rationale` | string |

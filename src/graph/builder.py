"""Agent relationship graph — Agent → Identity → Tools → Data Classes → Policy."""

from __future__ import annotations

from src.schemas.agent import AgentGraph, GraphEdge, GraphNode, AgentRecord


def build_agent_graph(agent: AgentRecord) -> AgentGraph:
    nodes: list[GraphNode] = [
        GraphNode(id=agent.agent_id, label=agent.agent_id, type="agent"),
    ]
    edges: list[GraphEdge] = []

    identity_id = f"{agent.agent_id}_identity"
    identity_label = agent.nhi_id or agent.workload_id or "unknown-identity"
    nodes.append(GraphNode(id=identity_id, label=identity_label, type="identity"))
    edges.append(GraphEdge(source=agent.agent_id, target=identity_id, label="has_identity"))

    for tool in agent.tools:
        tid = f"{agent.agent_id}_tool_{tool}"
        nodes.append(GraphNode(id=tid, label=tool, type="tool"))
        edges.append(GraphEdge(source=agent.agent_id, target=tid, label="uses_tool"))

    for dc in agent.data_classes:
        did = f"{agent.agent_id}_dc_{dc}"
        nodes.append(GraphNode(id=did, label=dc, type="data_class"))
        edges.append(GraphEdge(source=agent.agent_id, target=did, label="touches_data"))

    if agent.recommended_policy:
        pid = f"{agent.agent_id}_policy"
        nodes.append(
            GraphNode(
                id=pid,
                label=agent.recommended_policy.policy,
                type="policy",
            )
        )
        edges.append(GraphEdge(source=agent.agent_id, target=pid, label="recommended_policy"))

    return AgentGraph(agent_id=agent.agent_id, nodes=nodes, edges=edges)

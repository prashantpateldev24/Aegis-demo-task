from src.policy.recommender import PolicyRecommender
from src.risk.detector import RiskDetector
from src.risk.scorer import RiskScorer
from src.schemas.agent import AgentRecord


def test_phi_external_llm_high_risk_and_phi_policy():
    agent = AgentRecord(
        agent_id="agent_test",
        data_classes=["PHI"],
        provider="anthropic",
        destinations=["https://api.anthropic.com/v1/messages"],
        framework="langchain",
        imports=["langchain"],
    )
    findings = RiskDetector().detect(agent)
    assert any(f.rule_id == "R1_PHI_EXTERNAL_LLM" for f in findings)
    RiskScorer().score(agent, findings)
    assert agent.risk_tier.value == "HIGH"
    rec = PolicyRecommender().recommend(agent, findings)
    assert rec.policy == "phi-handling-v3"
    assert rec.confidence >= 0.9
    assert "PHI" in " ".join(rec.evidence)


def test_aegislib_avoids_no_sdk_finding():
    agent = AgentRecord(
        agent_id="agent_safe",
        framework="langchain",
        imports=["langchain", "aegislib"],
        uses_aegislib=True,
    )
    findings = RiskDetector().detect(agent)
    assert not any(f.rule_id == "R2_NO_AEGIS_SDK" for f in findings)


def test_unexpected_tool_rule():
    agent = AgentRecord(
        agent_id="agent_drift",
        tools=["a", "b", "dangerous_admin"],
        baseline_tools={"a", "b"},
    )
    findings = RiskDetector().detect(agent)
    assert any(f.rule_id == "R3_UNEXPECTED_TOOL" for f in findings)

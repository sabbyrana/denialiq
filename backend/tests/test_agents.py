from types import SimpleNamespace

from app.agents.classifier_agent import run_classifier_agent
from app.agents.compliance_qa_agent import run_compliance_qa
from app.agents.policy_agent import search_payer_policy

def test_classifier_recognizes_known_code():
    result = run_classifier_agent({"denial_code": "CO-197", "denial_reason": None})
    assert result["category"] == "authorization"

def test_classifier_flags_unknown_code():
    result = run_classifier_agent({"denial_code": "CO-999", "denial_reason": "Unknown"})
    assert result["category"] == "unknown"

def test_policy_agent_does_not_invent_policy():
    result = search_payer_policy("Definitely Not A Payer", "CO-50")
    assert result["status"] in {"no_match", "not_configured"}
    assert result["matches"] == []

def test_qa_blocks_missing_policy_and_evidence():
    claim = SimpleNamespace(
        claim_number="SYN-1", payer_name="Example",
        denial_code="CO-50", billed_amount=100.0,
    )
    investigation = {
        "root_cause": "undetermined",
        "missing_evidence": ["Clinical record"],
    }
    resolution = {"human_review_required": True, "appeal": {"ready_for_drafting": False}}
    policy = {"status": "no_match", "matches": []}
    qa = run_compliance_qa(
        claim,
        {"category": "medical_necessity"},
        investigation,
        resolution,
        policy,
    )
    assert qa["passed"] is False
    assert qa["submission_authorized"] is False
    assert len(qa["blocking_issues"]) >= 3

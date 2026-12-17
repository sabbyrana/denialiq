import json
from datetime import date
from types import SimpleNamespace

import pytest

from app.agents import policy_agent
from app.agents.policy_agent import search_payer_policy
from app.agents.compliance_qa_agent import run_compliance_qa


def make_policy(**overrides):
    record = {
        "payer_name": "Example Health",
        "policy_id": "POL-100",
        "title": "Authorization Requirements",
        "version": "1.0",
        "effective_date": "2026-01-01",
        "expiration_date": None,
        "source_name": "Example Health Policy Manual",
        "source_url": "https://example.com/policies/pol-100",
        "denial_codes": ["CO-197"],
        "policy_text": "Prior authorization is required for the specified service.",
    }
    record.update(overrides)
    return record


def write_policies(tmp_path, records):
    path = tmp_path / "policies.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    policy_agent.POLICY_FILE = path
    return path


def test_empty_knowledge_base_returns_no_match(tmp_path):
    write_policies(tmp_path, [])
    result = search_payer_policy("Example Health", "CO-197")
    assert result["status"] == "no_match"
    assert result["matches"] == []


def test_exact_payer_and_code_match(tmp_path):
    write_policies(tmp_path, [make_policy()])
    result = search_payer_policy("Example Health", "CO-197")
    assert result["status"] == "matched"
    assert result["matches"][0]["policy_id"] == "POL-100"
    assert result["matches"][0]["source_url"].startswith("https://")


def test_payer_matching_is_case_insensitive(tmp_path):
    write_policies(tmp_path, [make_policy()])
    result = search_payer_policy("example health", "co-197")
    assert result["status"] == "matched"


def test_future_policy_is_not_current_match(tmp_path):
    write_policies(tmp_path, [make_policy(effective_date="2027-01-01")])
    result = search_payer_policy(
        "Example Health", "CO-197", as_of=date(2026, 12, 17)
    )
    assert result["status"] == "not_yet_effective"


def test_expired_policy_is_not_current_match(tmp_path):
    write_policies(
        tmp_path,
        [make_policy(expiration_date="2026-06-30")],
    )
    result = search_payer_policy(
        "Example Health", "CO-197", as_of=date(2026, 12, 17)
    )
    assert result["status"] == "expired"


def test_non_overlapping_versions_selects_current_version(tmp_path):
    old = make_policy(
        version="1.0",
        effective_date="2025-01-01",
        expiration_date="2025-12-31",
    )
    current = make_policy(
        version="2.0",
        effective_date="2026-01-01",
        expiration_date=None,
    )
    write_policies(tmp_path, [old, current])
    result = search_payer_policy(
        "Example Health", "CO-197", as_of=date(2026, 12, 17)
    )
    assert result["status"] == "matched"
    assert result["matches"][0]["version"] == "2.0"


def test_overlapping_active_versions_are_ambiguous(tmp_path):
    first = make_policy(version="1.0", effective_date="2025-01-01")
    second = make_policy(version="2.0", effective_date="2026-01-01")
    write_policies(tmp_path, [first, second])
    result = search_payer_policy(
        "Example Health", "CO-197", as_of=date(2026, 12, 17)
    )
    assert result["status"] == "ambiguous"


def test_policy_id_search(tmp_path):
    write_policies(tmp_path, [make_policy()])
    result = search_payer_policy(
        None, None, policy_id="POL-100"
    )
    assert result["status"] == "matched"


def test_policy_text_search(tmp_path):
    write_policies(tmp_path, [make_policy()])
    result = search_payer_policy(
        "Example Health", None, query="prior authorization"
    )
    assert result["status"] == "matched"


@pytest.mark.parametrize(
    "override",
    [
        {"effective_date": "not-a-date"},
        {"source_url": "http://example.com/policy"},
        {"denial_codes": []},
        {"policy_text": ""},
    ],
)
def test_invalid_policy_record_rejects_knowledge_base(tmp_path, override):
    write_policies(tmp_path, [make_policy(**override)])
    result = search_payer_policy("Example Health", "CO-197")
    assert result["status"] == "invalid_knowledge_base"
    assert result["matches"] == []


def test_non_list_knowledge_base_is_rejected(tmp_path):
    path = tmp_path / "policies.json"
    path.write_text('{"policy": "invalid"}', encoding="utf-8")
    policy_agent.POLICY_FILE = path
    result = search_payer_policy("Example Health", "CO-197")
    assert result["status"] == "invalid_knowledge_base"


def test_qa_blocks_expired_policy_even_if_status_says_matched():
    claim = SimpleNamespace(
        claim_number="SYN-1",
        payer_name="Example Health",
        denial_code="CO-197",
        denial_reason=None,
        billed_amount=100.0,
    )
    investigation = {
        "root_cause": "missing authorization",
        "missing_evidence": [],
        "evidence_analysis": {
            "conflict_count": 0,
            "discrepancy_count": 0,
            "claim_record_mismatch_count": 0,
            "total_documents": 1,
        },
    }
    resolution = {
        "human_review_required": True,
        "appeal": {"ready_for_drafting": False},
    }
    policy = {
        "status": "matched",
        "matches": [make_policy(expiration_date="2020-01-01")],
    }
    result = run_compliance_qa(
        claim, {"category": "authorization"}, investigation, resolution, policy
    )
    assert result["passed"] is False
    assert result["submission_authorized"] is False
    assert any("provenance" in item.lower() for item in result["blocking_issues"])


def test_qa_never_authorizes_submission():
    claim = SimpleNamespace(
        claim_number="SYN-2",
        payer_name="Example Health",
        denial_code="CO-197",
        denial_reason=None,
        billed_amount=100.0,
    )
    result = run_compliance_qa(
        claim,
        {"category": "authorization"},
        {"root_cause": "test", "missing_evidence": [],
         "evidence_analysis": {"total_documents": 1}},
        {"human_review_required": True, "appeal": {}},
        {"status": "no_match", "matches": []},
    )
    assert result["submission_authorized"] is False
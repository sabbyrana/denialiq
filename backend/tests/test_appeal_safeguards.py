from types import SimpleNamespace

from app.api.routes.appeals import _get_approval_blockers
from app.services.appeal_service import generate_appeal_draft


def ready_resolution():
    return {
        "appeal": {"ready_for_drafting": True},
        "missing_evidence": [],
        "evidence_coverage": {
            "total_requirements": 2,
            "verified_requirements": 2,
            "requirements": [
                {"requirement_id": "one", "status": "verified_present"},
                {"requirement_id": "two", "status": "verified_present"},
            ],
        },
        "evidence_conflicts": [],
        "unverified_discrepancies": [],
        "claim_record_mismatches": [],
    }


def test_approval_blocked_when_readiness_is_false():
    plan = ready_resolution()
    plan["appeal"]["ready_for_drafting"] = False

    blockers = _get_approval_blockers(plan)

    assert any("readiness" in item.lower() for item in blockers)


def test_approval_blocked_when_readiness_is_missing():
    plan = ready_resolution()
    plan["appeal"] = {}

    assert _get_approval_blockers(plan)


def test_approval_blocked_when_evidence_is_missing():
    plan = ready_resolution()
    plan["missing_evidence"] = ["Authorization record required."]

    assert any(
        "missing or unverified" in item
        for item in _get_approval_blockers(plan)
    )


def test_approval_blocked_when_coverage_is_not_complete():
    plan = ready_resolution()
    plan["evidence_coverage"]["requirements"][1]["status"] = "unverified"
    plan["evidence_coverage"]["verified_requirements"] = 1

    assert any(
        "every denial-specific" in item.lower()
        for item in _get_approval_blockers(plan)
    )


def test_approval_blocked_when_coverage_is_absent():
    plan = ready_resolution()
    plan.pop("evidence_coverage")

    assert any(
        "coverage" in item.lower()
        for item in _get_approval_blockers(plan)
    )


def test_approval_blocked_when_conflicts_exist():
    plan = ready_resolution()
    plan["evidence_conflicts"] = ["Conflicting source values"]

    assert any(
        "conflicts" in item.lower()
        for item in _get_approval_blockers(plan)
    )


def test_complete_resolution_has_no_readiness_blockers():
    assert _get_approval_blockers(ready_resolution()) == []


def test_appeal_draft_formats_confirmed_fact_dictionary():
    claim = SimpleNamespace(
        payer_name="Test Payer",
        claim_number="TEST-100",
        denial_code="CO-197",
        billed_amount=100.0,
        denial_reason="Authorization required",
    )
    resolution = SimpleNamespace(
        plan={"corrective_actions": ["Review authorization details."]}
    )
    investigation = SimpleNamespace(
        result={
            "confirmed_facts": [{
                "field": "claim_number",
                "value": "TEST-100",
                "source_page": 1,
                "verification_status": "text_match",
            }],
            "missing_evidence": [],
        }
    )

    draft = generate_appeal_draft(claim, resolution, investigation)

    assert "APPEAL LETTER ? WORKING DRAFT" in draft
    assert "- claim_number: TEST-100" in draft
    assert "source page: 1" in draft
    assert "Verification: text_match" in draft
    assert "NOT APPROVED FOR SUBMISSION" in draft

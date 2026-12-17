from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.services.appeal_service import (
    _format_confirmed_fact,
    _format_policy_references,
    generate_appeal_draft,
)


def test_fact_includes_nested_document_provenance():
    fact = {
        "field": "authorization_number",
        "value": "AUTH-123",
        "source": {
            "document_id": "DOC-1",
            "extraction_id": 22,
            "filename": "authorization.pdf",
            "page": 3,
            "source_text": "Authorization AUTH-123",
        },
        "verification_status": "reviewer_confirmed",
    }

    rendered = _format_confirmed_fact(fact)

    assert "AUTH-123" in rendered
    assert "authorization.pdf" in rendered
    assert "DOC-1" in rendered
    assert "extraction ID: 22" in rendered
    assert "page: 3" in rendered
    assert "reviewer_confirmed" in rendered


def test_unverified_fact_is_not_presented_as_verified():
    rendered = _format_confirmed_fact({
        "field": "service_date",
        "value": "2026-10-01",
        "verification_status": "provisional",
    })

    assert "Verification: provisional" in rendered


def test_policy_reference_includes_source_and_version():
    rendered = _format_policy_references({
        "payer_policy_research": {
            "status": "matched",
            "matches": [{
                "payer_name": "Example Health",
                "policy_id": "POL-100",
                "title": "Authorization Policy",
                "version": "2.0",
                "effective_date": "2026-01-01",
                "expiration_date": None,
                "source_name": "Policy Manual",
                "source_url": "https://example.com/policy",
            }],
        }
    })

    assert "POL-100" in rendered
    assert "2.0" in rendered
    assert "https://example.com/policy" in rendered
    assert "2026-01-01" in rendered


def test_unmatched_policy_is_not_presented_as_applicable():
    rendered = _format_policy_references({
        "payer_policy_research": {
            "status": "no_match",
            "matches": [],
        }
    })

    assert "no_match" in rendered
    assert "No policy-based appeal argument" in rendered


def test_generated_draft_contains_evidence_and_review_safeguards():
    claim = SimpleNamespace(
        payer_name="Example Health",
        claim_number="SYN-100",
        denial_code="CO-197",
        denial_reason="Authorization not found",
        billed_amount=Decimal("250.00"),
    )
    resolution = SimpleNamespace(plan={
        "corrective_actions": ["Verify authorization dates."],
        "payer_policy_research": {
            "status": "matched",
            "matches": [{
                "payer_name": "Example Health",
                "policy_id": "POL-100",
                "title": "Authorization Policy",
                "version": "2.0",
                "effective_date": "2026-01-01",
                "source_name": "Policy Manual",
                "source_url": "https://example.com/policy",
                "denial_codes": ["CO-197"],
            }],
        },
    })
    investigation = SimpleNamespace(result={
        "confirmed_facts": [{
            "field": "authorization_number",
            "value": "AUTH-123",
            "source": {
                "document_id": "DOC-1",
                "extraction_id": 22,
                "filename": "authorization.pdf",
                "page": 3,
                "source_text": "Authorization AUTH-123",
            },
            "verification_status": "reviewer_confirmed",
        }],
        "missing_evidence": [],
    })

    draft = generate_appeal_draft(claim, resolution, investigation)

    assert "AUTH-123" in draft
    assert "authorization.pdf" in draft
    assert "page: 3" in draft
    assert "POL-100" in draft
    assert "https://example.com/policy" in draft
    assert "NOT APPROVED FOR SUBMISSION" in draft
    assert "No appeal has been submitted" in draft
    assert "\n\n" in draft
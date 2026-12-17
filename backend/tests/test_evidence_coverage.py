from app.services.document_classification import classify_document
from app.services.evidence_coverage import analyze_evidence_coverage


def test_authorization_document_classification():
    text = """
    Prior Authorization
    Authorization Number: AUTH-12345
    Authorized Procedure: MRI
    Authorization Effective Date: 2026-01-01
    """
    result = classify_document(text)
    assert result["document_type"] == "authorization_record"
    assert result["status"] == "provisional"


def test_clinical_document_classification():
    text = """
    Clinical Notes
    History of Present Illness
    Physical Examination
    Assessment and Plan
    """
    result = classify_document(text)
    assert result["document_type"] == "clinical_documentation"
    assert result["status"] == "provisional"


def test_remittance_document_classification():
    text = """
    Explanation of Benefits
    Claim Adjustment Reason Code
    Amount Billed
    Amount Paid
    Patient Responsibility
    """
    result = classify_document(text)
    assert result["document_type"] == "remittance_advice"
    assert result["status"] == "provisional"


def test_empty_document_is_unclassified():
    result = classify_document("")
    assert result["document_type"] is None
    assert result["status"] == "unclassified"


def test_unrecognized_document_is_unclassified():
    result = classify_document("This document contains general correspondence.")
    assert result["status"] == "unclassified"


def test_classification_uses_source_pages():
    pages = [
        {"page": 1, "text": "Prior Authorization Number AUTH-123"},
        {"page": 2, "text": "Authorized Procedure MRI"},
    ]
    result = classify_document(
        "\n".join(page["text"] for page in pages),
        pages,
    )
    assert result["document_type"] == "authorization_record"
    assert result["supporting_pages"] == [1, 2]


def test_co197_missing_authorization_evidence():
    result = analyze_evidence_coverage("CO-197", [])
    assert result["total_requirements"] == 2
    assert result["missing_requirements"] == 2
    assert result["identified_coverage_percent"] == 0


def test_provisional_authorization_is_not_verified():
    documents = [{
        "document_id": "doc-1",
        "extraction_id": 1,
        "original_filename": "authorization.pdf",
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "provisional",
            }
        },
    }]
    result = analyze_evidence_coverage("CO-197", documents)
    assert result["identified_requirements"] == 1
    assert result["verified_requirements"] == 0
    assert result["unverified_requirements"] == 1
    assert result["identified_coverage_percent"] == 50
    assert result["verified_coverage_percent"] == 0
    assert result["requirements"][0]["status"] == "provisionally_present"
    assert result["requirements"][1]["status"] == "unverified"
    assert result["review_required"] is True


def test_reviewer_confirmed_authorization_is_verified():
    documents = [{
        "document_id": "doc-1",
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "reviewer_confirmed",
            }
        },
    }]
    result = analyze_evidence_coverage("CO-197", documents)
    assert result["identified_requirements"] == 1
    assert result["verified_requirements"] == 1
    assert result["unverified_requirements"] == 1
    assert result["verified_coverage_percent"] == 50
    assert result["requirements"][1]["status"] == "unverified"


def test_uncertain_classification_is_unverified():
    documents = [{
        "document_id": "doc-1",
        "page_metadata": {
            "document_classification": {
                "document_type": None,
                "status": "uncertain",
                "candidate_types": [
                    {"document_type": "authorization_record", "score": 2}
                ],
            }
        },
    }]
    result = analyze_evidence_coverage("CO-197", documents)
    assert result["unverified_requirements"] == 2
    assert result["verified_coverage_percent"] == 0


def test_co18_uses_previous_claim_requirements():
    result = analyze_evidence_coverage("CO-18", [])
    requirement_ids = {
        item["requirement_id"] for item in result["requirements"]
    }
    assert "previous_claim" in requirement_ids
    assert "previous_payer_response" in requirement_ids


def test_unknown_denial_uses_default_requirements():
    result = analyze_evidence_coverage("CO-99", [])
    assert result["total_requirements"] == 2
    assert result["missing_requirements"] == 2


def test_malformed_document_metadata_does_not_crash():
    result = analyze_evidence_coverage(
        "CO-197",
        [
            {},
            {"page_metadata": None},
            {"page_metadata": {"document_classification": "invalid"}},
        ],
    )
    assert result["missing_requirements"] == 2



def test_explicit_authorization_claim_validation_verifies_substantive_match():
    documents = [{
        "document_id": "doc-verified",
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "reviewer_confirmed",
            }
        },
        "requirement_validations": {
            "authorization_claim_match": {
                "status": "reviewer_confirmed",
                "checks": {
                    "authorization_dates_match": True,
                    "provider_matches": True,
                    "units_match": True,
                    "procedure_codes_match": True,
                },
            }
        },
    }]

    result = analyze_evidence_coverage("CO-197", documents)

    assert result["identified_requirements"] == 2
    assert result["verified_requirements"] == 2
    assert result["unverified_requirements"] == 0
    assert result["identified_coverage_percent"] == 100
    assert result["verified_coverage_percent"] == 100
    assert result["missing_evidence"] == []


def test_partial_authorization_claim_validation_does_not_verify_match():
    documents = [{
        "document_id": "doc-partial",
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "reviewer_confirmed",
            }
        },
        "requirement_validations": {
            "authorization_claim_match": {
                "status": "reviewer_confirmed",
                "checks": {
                    "authorization_dates_match": True,
                    "provider_matches": True,
                    "units_match": True,
                    "procedure_codes_match": False,
                },
            }
        },
    }]

    result = analyze_evidence_coverage("CO-197", documents)

    assert result["verified_requirements"] == 1
    assert result["unverified_requirements"] == 1
    assert result["verified_coverage_percent"] == 50

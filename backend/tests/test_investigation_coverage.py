from app.services.investigation_service import investigate_denial


def test_investigation_includes_denial_specific_coverage():
    result = investigate_denial({
        "claim_number": "TEST-001",
        "denial_code": "CO-197",
        "denial_reason": "Authorization required",
    })

    assert "evidence_coverage" in result
    assert result["evidence_coverage"]["total_requirements"] == 2
    assert result["evidence_coverage"]["missing_requirements"] == 2
    assert len(result["missing_evidence"]) >= 2
    assert result["root_cause"] == "undetermined"
    assert result["human_review_required"] is True
    assert result["appeal_recommended"] is False


def test_provisional_document_does_not_clear_investigation_blockers():
    documents = [{
        "document_id": "doc-1",
        "extraction_id": 1,
        "original_filename": "authorization.pdf",
        "extracted_data": {
            "claim_number": "TEST-002",
        },
        "field_evidence": {
            "claim_number": {
                "source_page": 1,
                "source_text": "Claim Number TEST-002",
                "verification_status": "text_match",
            }
        },
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "provisional",
            }
        },
    }]

    result = investigate_denial({
        "claim_number": "TEST-002",
        "denial_code": "CO-197",
        "denial_reason": "Authorization required",
    }, documents)

    coverage = result["evidence_coverage"]

    assert coverage["identified_requirements"] == 1
    assert coverage["verified_requirements"] == 0
    assert coverage["unverified_requirements"] == 1
    assert coverage["identified_coverage_percent"] == 50
    assert coverage["verified_coverage_percent"] == 0
    assert len(result["missing_evidence"]) == 2
    assert result["human_review_required"] is True


def test_reviewer_confirmed_document_clears_coverage_requirements():
    documents = [{
        "document_id": "doc-2",
        "extraction_id": 2,
        "original_filename": "reviewed-authorization.pdf",
        "extracted_data": {
            "claim_number": "TEST-003",
        },
        "field_evidence": {
            "claim_number": {
                "source_page": 1,
                "source_text": "Claim Number TEST-003",
                "verification_status": "text_match",
            }
        },
        "page_metadata": {
            "document_classification": {
                "document_type": "authorization_record",
                "status": "reviewer_confirmed",
            }
        },
    }]

    result = investigate_denial({
        "claim_number": "TEST-003",
        "denial_code": "CO-197",
        "denial_reason": "Authorization required",
    }, documents)

    coverage = result["evidence_coverage"]

    assert coverage["identified_requirements"] == 1
    assert coverage["verified_requirements"] == 1
    assert coverage["unverified_requirements"] == 1
    assert coverage["verified_coverage_percent"] == 50
    assert len(result["missing_evidence"]) == 1
    assert result["human_review_required"] is True
    assert result["root_cause"] == "undetermined"

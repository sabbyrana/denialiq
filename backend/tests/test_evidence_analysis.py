from app.services.evidence_analysis import analyze_claim_evidence


def make_document(extraction_id, filename, amount, status="text_match"):
    return {
        "extraction_id": extraction_id,
        "document_id": f"doc-{extraction_id}",
        "original_filename": filename,
        "extracted_data": {
            "claim_number": "TEST-9001",
            "billed_amount": amount,
        },
        "field_evidence": {
            "claim_number": {
                "verification_status": "text_match",
                "source_page": 1,
                "source_text": "Claim Number: TEST-9001",
            },
            "billed_amount": {
                "verification_status": status,
                "source_page": 1,
                "source_text": f"Billed Amount: ${amount}",
            },
        },
    }


def test_no_linked_documents():
    result = analyze_claim_evidence(
        {"claim_number": "TEST-9001", "denial_code": "CO-197"},
        [],
    )

    assert result["total_documents"] == 0
    assert result["conflict_count"] == 0
    assert result["missing_evidence"]


def test_agreeing_documents_do_not_create_conflict():
    documents = [
        make_document(1, "first.pdf", "1250.00", status="reviewer_confirmed"),
        make_document(2, "second.pdf", "1250.00"),
    ]

    result = analyze_claim_evidence(
        {"claim_number": "TEST-9001", "billed_amount": 1250.0},
        documents,
    )

    assert result["conflict_count"] == 0
    assert result["discrepancy_count"] == 0
    assert result["claim_record_mismatch_count"] == 0


def test_two_verified_different_values_are_a_conflict():
    documents = [
        make_document(1, "first.pdf", "1250.00", status="reviewer_confirmed"),
        make_document(2, "second.pdf", "1500.00", status="reviewer_confirmed"),
    ]

    result = analyze_claim_evidence(
        {"claim_number": "TEST-9001"},
        documents,
    )

    assert result["conflict_count"] == 1
    assert result["discrepancy_count"] == 0
    assert result["conflicts"][0]["field"] == "billed_amount"


def test_unverified_difference_is_a_discrepancy():
    documents = [
        make_document(1, "verified.pdf", "1250.00", "text_match"),
        make_document(2, "unverified.pdf", "1500.00", "unverified"),
    ]

    result = analyze_claim_evidence(
        {"claim_number": "TEST-9001"},
        documents,
    )

    assert result["conflict_count"] == 0
    assert result["discrepancy_count"] == 1


def test_document_value_different_from_claim_record_is_flagged():
    documents = [
        make_document(1, "source.pdf", "1500.00"),
    ]

    result = analyze_claim_evidence(
        {"claim_number": "TEST-9001", "billed_amount": 1250.0},
        documents,
    )

    assert result["claim_record_mismatch_count"] == 1
    assert result["claim_record_mismatches"][0]["field"] == "billed_amount"

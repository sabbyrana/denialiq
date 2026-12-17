from copy import deepcopy
from types import SimpleNamespace

from app.services.evidence_coverage import REQUIREMENTS
from app.services.investigation_service import investigate_denial
from app.services.investigation_storage import (
    _apply_reviewer_validations,
    _build_validation_index,
    DOCUMENT_TYPE_REQUIREMENT,
)


CO197_REQUIREMENT = next(
    requirement
    for requirement in REQUIREMENTS["CO-197"]
    if requirement["id"] == "authorization_claim_match"
)

REQUIRED_CHECKS = CO197_REQUIREMENT["required_checks"]


def make_document():
    return {
        "document_id": "doc-stage-e",
        "extraction_id": 501,
        "original_filename": "authorization.pdf",
        "extracted_data": {},
        "field_evidence": {},
        "page_metadata": {
            "page_count": 2,
            "document_classification": {
                "document_type": "authorization_record",
                "status": "provisional",
            },
        },
    }


def make_validation(
    validation_id,
    requirement_id,
    decision,
    checks,
    extraction_id=501,
):
    return SimpleNamespace(
        id=validation_id,
        claim_id=10,
        extraction_id=extraction_id,
        requirement_id=requirement_id,
        source_page=1,
        reviewer="Test Reviewer",
        decision=decision,
        checks=checks,
        verification_note="Stage E automated test",
    )


class FakeQuery:
    def __init__(self, records):
        self.records = records

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def all(self):
        return self.records


class FakeDB:
    def __init__(self, records):
        self.records = records

    def query(self, *args, **kwargs):
        return FakeQuery(self.records)


def test_reviewer_document_type_confirmation_updates_classification():
    document = make_document()

    validations = {
        DOCUMENT_TYPE_REQUIREMENT: make_validation(
            1,
            DOCUMENT_TYPE_REQUIREMENT,
            "confirmed",
            {"document_type": "authorization_record"},
        )
    }

    result = _apply_reviewer_validations(document, validations)

    classification = result["page_metadata"]["document_classification"]

    assert classification["document_type"] == "authorization_record"
    assert classification["status"] == "reviewer_confirmed"
    assert classification["reviewer_validation_id"] == 1


def test_rejected_document_type_does_not_confirm_classification():
    document = make_document()

    validations = {
        DOCUMENT_TYPE_REQUIREMENT: make_validation(
            2,
            DOCUMENT_TYPE_REQUIREMENT,
            "rejected",
            {"document_type": "authorization_record"},
        )
    }

    result = _apply_reviewer_validations(document, validations)

    classification = result["page_metadata"]["document_classification"]

    assert classification["status"] == "provisional"


def test_all_true_substantive_checks_verify_co197_requirements():
    document = make_document()

    validations = {
        DOCUMENT_TYPE_REQUIREMENT: make_validation(
            3,
            DOCUMENT_TYPE_REQUIREMENT,
            "confirmed",
            {"document_type": "authorization_record"},
        ),
        "authorization_claim_match": make_validation(
            4,
            "authorization_claim_match",
            "confirmed",
            {check: True for check in REQUIRED_CHECKS},
        ),
    }

    reviewed_document = _apply_reviewer_validations(
        document,
        validations,
    )

    result = investigate_denial(
        {
            "claim_number": "STAGE-E-001",
            "denial_code": "CO-197",
            "denial_reason": "Authorization required",
        },
        [reviewed_document],
    )

    coverage = result["evidence_coverage"]

    assert coverage["verified_requirements"] == 2
    assert coverage["verified_coverage_percent"] == 100
    assert result["human_review_required"] is True
    assert result["appeal_recommended"] is False


def test_false_substantive_check_does_not_verify_requirement():
    document = make_document()

    checks = {check: True for check in REQUIRED_CHECKS}
    checks[REQUIRED_CHECKS[0]] = False

    validations = {
        DOCUMENT_TYPE_REQUIREMENT: make_validation(
            5,
            DOCUMENT_TYPE_REQUIREMENT,
            "confirmed",
            {"document_type": "authorization_record"},
        ),
        "authorization_claim_match": make_validation(
            6,
            "authorization_claim_match",
            "confirmed",
            checks,
        ),
    }

    reviewed_document = _apply_reviewer_validations(
        document,
        validations,
    )

    result = investigate_denial(
        {
            "claim_number": "STAGE-E-002",
            "denial_code": "CO-197",
            "denial_reason": "Authorization required",
        },
        [reviewed_document],
    )

    assert result["evidence_coverage"]["verified_requirements"] == 1
    assert result["evidence_coverage"]["verified_coverage_percent"] == 50


def test_later_rejection_supersedes_earlier_confirmation():
    earlier = make_validation(
        10,
        "authorization_claim_match",
        "confirmed",
        {check: True for check in REQUIRED_CHECKS},
    )

    later = make_validation(
        11,
        "authorization_claim_match",
        "rejected",
        {},
    )

    index = _build_validation_index(
        FakeDB([earlier, later]),
        claim_id=10,
    )

    latest = index[501]["authorization_claim_match"]

    assert latest.id == 11
    assert latest.decision == "rejected"


def test_later_needs_information_supersedes_earlier_confirmation():
    earlier = make_validation(
        12,
        "authorization_claim_match",
        "confirmed",
        {check: True for check in REQUIRED_CHECKS},
    )

    later = make_validation(
        13,
        "authorization_claim_match",
        "needs_more_information",
        {},
    )

    index = _build_validation_index(
        FakeDB([earlier, later]),
        claim_id=10,
    )

    latest = index[501]["authorization_claim_match"]

    assert latest.id == 13
    assert latest.decision == "needs_more_information"


def test_reviewer_validation_does_not_modify_original_extraction_metadata():
    document = make_document()
    original_metadata = deepcopy(document["page_metadata"])

    validations = {
        DOCUMENT_TYPE_REQUIREMENT: make_validation(
            14,
            DOCUMENT_TYPE_REQUIREMENT,
            "confirmed",
            {"document_type": "authorization_record"},
        )
    }

    _apply_reviewer_validations(document, validations)

    assert document["page_metadata"] == original_metadata


def test_validation_index_keeps_extractions_separate():
    first = make_validation(
        15,
        "authorization_claim_match",
        "confirmed",
        {check: True for check in REQUIRED_CHECKS},
        extraction_id=501,
    )

    second = make_validation(
        16,
        "authorization_claim_match",
        "rejected",
        {},
        extraction_id=502,
    )

    index = _build_validation_index(
        FakeDB([first, second]),
        claim_id=10,
    )

    assert index[501]["authorization_claim_match"].decision == "confirmed"
    assert index[502]["authorization_claim_match"].decision == "rejected"

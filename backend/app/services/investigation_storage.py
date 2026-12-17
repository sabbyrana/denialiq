from copy import deepcopy

from sqlalchemy.orm import Session

from app.models.investigation import Investigation
from app.models.claim import Claim
from app.models.document_claim_link import DocumentClaimLink
from app.models.document_extraction import DocumentExtraction
from app.models.evidence_validation import EvidenceValidation
from app.services.investigation_service import (
    investigate_denial,
    INVESTIGATION_ENGINE_VERSION,
)


DOCUMENT_TYPE_REQUIREMENT = "document_type_confirmation"


def _build_validation_index(
    db: Session,
    claim_id: int,
) -> dict[int, dict[str, EvidenceValidation]]:
    """
    Return the latest validation for each extraction and requirement.

    Validation records remain append-only in the database.
    Higher IDs represent later records.
    """
    records = (
        db.query(EvidenceValidation)
        .filter(EvidenceValidation.claim_id == claim_id)
        .order_by(EvidenceValidation.id.asc())
        .all()
    )

    latest_by_extraction = {}

    for record in records:
        extraction_validations = latest_by_extraction.setdefault(
            record.extraction_id,
            {},
        )

        extraction_validations[record.requirement_id] = record

    return latest_by_extraction


def _apply_reviewer_validations(
    document: dict,
    validations: dict[str, EvidenceValidation],
) -> dict:
    """
    Apply persisted reviewer decisions to an in-memory document.

    Does not modify the original extraction JSON stored in the database.
    """
    document = deepcopy(document)

    page_metadata = document.get("page_metadata")

    if not isinstance(page_metadata, dict):
        page_metadata = {}

    page_metadata = deepcopy(page_metadata)

    classification = page_metadata.get("document_classification")

    if not isinstance(classification, dict):
        classification = {}

    classification = deepcopy(classification)

    # Document-type confirmation is separate from substantive validation.
    type_validation = validations.get(DOCUMENT_TYPE_REQUIREMENT)

    if type_validation and type_validation.decision == "confirmed":
        document_type = (
            type_validation.checks or {}
        ).get("document_type")

        allowed_types = {
            "authorization_record",
            "clinical_documentation",
            "remittance_advice",
            "claim_submission",
            "prior_claim_record",
            "payer_policy",
        }

        if document_type in allowed_types:
            classification["document_type"] = document_type
            classification["status"] = "reviewer_confirmed"
            classification["candidate_types"] = []
            classification["reviewer_validation_id"] = type_validation.id

    page_metadata["document_classification"] = classification

    # Attach the latest substantive decision for each requirement.
    requirement_validations = {}

    for requirement_id, record in validations.items():
        if requirement_id == DOCUMENT_TYPE_REQUIREMENT:
            continue

        requirement_validations[requirement_id] = {
            "status": (
                "reviewer_confirmed"
                if record.decision == "confirmed"
                else record.decision
            ),
            "checks": deepcopy(record.checks or {}),
            "source_page": record.source_page,
            "reviewer": record.reviewer,
            "validation_id": record.id,
        }

    document["page_metadata"] = page_metadata
    document["requirement_validations"] = requirement_validations

    return document


def run_and_save_investigation(
    db: Session,
    claim: Claim,
) -> Investigation:
    claim_data = {
        "claim_number": claim.claim_number,
        "organization_id": claim.organization_id,
        "patient_reference": claim.patient_reference,
        "payer_name": claim.payer_name,
        "billed_amount": claim.billed_amount,
        "denial_code": claim.denial_code,
        "denial_reason": claim.denial_reason,
    }

    records = (
        db.query(DocumentClaimLink, DocumentExtraction)
        .join(
            DocumentExtraction,
            DocumentClaimLink.extraction_id == DocumentExtraction.id,
        )
        .filter(DocumentClaimLink.claim_id == claim.id)
        .order_by(DocumentClaimLink.created_at.asc())
        .all()
    )

    latest_validations = _build_validation_index(
        db,
        claim.id,
    )

    linked_documents = []

    for link, extraction in records:
        document = {
            "link_id": link.id,
            "extraction_id": extraction.id,
            "document_id": extraction.document_id,
            "original_filename": extraction.original_filename,
            "extracted_data": extraction.extracted_data,
            "field_evidence": extraction.field_evidence,
            "page_metadata": extraction.page_metadata,
            "extraction_status": extraction.status,
        }

        document = _apply_reviewer_validations(
            document,
            latest_validations.get(extraction.id, {}),
        )

        linked_documents.append(document)

    result = investigate_denial(
        claim_data,
        linked_documents=linked_documents,
    )

    investigation = Investigation(
        claim_id=claim.id,
        model_name=INVESTIGATION_ENGINE_VERSION,
        result=result,
    )

    db.add(investigation)
    db.commit()
    db.refresh(investigation)

    return investigation

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.claim import Claim
from app.models.document_claim_link import DocumentClaimLink
from app.models.document_extraction import DocumentExtraction
from app.models.evidence_validation import EvidenceValidation
from app.services.evidence_coverage import REQUIREMENTS, DEFAULT_REQUIREMENTS


router = APIRouter(
    prefix="/claims",
    tags=["Evidence Validation"],
)

DOCUMENT_TYPE_REQUIREMENT = "document_type_confirmation"

ALLOWED_DOCUMENT_TYPES = {
    "authorization_record",
    "clinical_documentation",
    "remittance_advice",
    "claim_submission",
    "prior_claim_record",
    "payer_policy",
}


class EvidenceValidationRequest(BaseModel):
    extraction_id: int = Field(gt=0)
    requirement_id: str = Field(min_length=1, max_length=100)
    source_page: int = Field(ge=1)
    reviewer: str = Field(min_length=2, max_length=150)
    decision: Literal[
        "confirmed",
        "rejected",
        "needs_more_information",
    ]
    checks: dict[str, Any]
    verification_note: str = Field(min_length=3, max_length=5000)


def _get_requirement(denial_code: str | None, requirement_id: str):
    code = (denial_code or "").strip().upper()
    requirements = REQUIREMENTS.get(code, DEFAULT_REQUIREMENTS)

    return next(
        (
            requirement
            for requirement in requirements
            if requirement["id"] == requirement_id
        ),
        None,
    )


def _validate_payload(payload: EvidenceValidationRequest, claim: Claim):
    if payload.requirement_id == DOCUMENT_TYPE_REQUIREMENT:
        if set(payload.checks) != {"document_type"}:
            raise HTTPException(
                status_code=422,
                detail="Document-type confirmation requires exactly one check: document_type.",
            )

        document_type = payload.checks.get("document_type")

        if document_type not in ALLOWED_DOCUMENT_TYPES:
            raise HTTPException(
                status_code=422,
                detail="Unsupported document type.",
            )

        return

    requirement = _get_requirement(
        claim.denial_code,
        payload.requirement_id,
    )

    if not requirement:
        raise HTTPException(
            status_code=422,
            detail="This requirement does not belong to the claim's denial category.",
        )

    if requirement.get("verification_mode") != "substantive_validation":
        raise HTTPException(
            status_code=422,
            detail="Document-presence requirements must use document-type confirmation.",
        )

    required_checks = requirement.get("required_checks", [])

    if not isinstance(payload.checks, dict):
        raise HTTPException(
            status_code=422,
            detail="Checks must be an object.",
        )

    if not set(payload.checks).issubset(set(required_checks)):
        raise HTTPException(
            status_code=422,
            detail="One or more supplied checks are not valid for this requirement.",
        )

    if any(type(value) is not bool for value in payload.checks.values()):
        raise HTTPException(
            status_code=422,
            detail="Every substantive check must have a true or false value.",
        )

    if payload.decision == "confirmed":
        if set(payload.checks) != set(required_checks):
            raise HTTPException(
                status_code=422,
                detail="Confirmation requires every required check.",
            )

        if not all(payload.checks.get(check) is True for check in required_checks):
            raise HTTPException(
                status_code=422,
                detail="A requirement cannot be confirmed unless every required check is true.",
            )


@router.post(
    "/{claim_number}/evidence-validations",
    status_code=201,
)
def create_evidence_validation(
    claim_number: str,
    payload: EvidenceValidationRequest,
    db: Session = Depends(get_db),
):
    claim = db.query(Claim).filter(
        Claim.claim_number == claim_number
    ).first()

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found.",
        )

    _validate_payload(payload, claim)

    linked_record = (
        db.query(DocumentClaimLink, DocumentExtraction)
        .join(
            DocumentExtraction,
            DocumentClaimLink.extraction_id == DocumentExtraction.id,
        )
        .filter(
            DocumentClaimLink.claim_id == claim.id,
            DocumentClaimLink.extraction_id == payload.extraction_id,
        )
        .first()
    )

    if not linked_record:
        raise HTTPException(
            status_code=404,
            detail="The extraction is not linked to this claim.",
        )

    link, extraction = linked_record

    page_metadata = extraction.page_metadata

    if not isinstance(page_metadata, dict):
        raise HTTPException(
            status_code=422,
            detail="Document page metadata is unavailable.",
        )

    page_count = page_metadata.get("page_count")

    if type(page_count) is not int or page_count < 1:
        raise HTTPException(
            status_code=422,
            detail="A valid document page count is unavailable.",
        )

    if payload.source_page > page_count:
        raise HTTPException(
            status_code=422,
            detail=f"Source page must be between 1 and {page_count}.",
        )

    record = EvidenceValidation(
        claim_id=claim.id,
        extraction_id=extraction.id,
        requirement_id=payload.requirement_id,
        source_page=payload.source_page,
        reviewer=payload.reviewer.strip(),
        decision=payload.decision,
        checks=payload.checks,
        verification_note=payload.verification_note.strip(),
    )

    try:
        db.add(record)
        db.commit()
        db.refresh(record)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save evidence validation.",
        )

    return {
        "message": "Evidence validation recorded.",
        "validation_id": record.id,
        "claim_number": claim.claim_number,
        "claim_id": claim.id,
        "link_id": link.id,
        "extraction_id": extraction.id,
        "document_id": extraction.document_id,
        "requirement_id": record.requirement_id,
        "source_page": record.source_page,
        "reviewer": record.reviewer,
        "decision": record.decision,
        "checks": record.checks,
        "verification_note": record.verification_note,
        "created_at": record.created_at,
        "audit_record": "append_only",
    }


@router.get("/{claim_number}/evidence-validations")
def get_evidence_validations(
    claim_number: str,
    extraction_id: int | None = None,
    db: Session = Depends(get_db),
):
    claim = db.query(Claim).filter(
        Claim.claim_number == claim_number
    ).first()

    if not claim:
        raise HTTPException(
            status_code=404,
            detail="Claim not found.",
        )

    query = db.query(EvidenceValidation).filter(
        EvidenceValidation.claim_id == claim.id
    )

    if extraction_id is not None:
        query = query.filter(
            EvidenceValidation.extraction_id == extraction_id
        )

    records = query.order_by(
        EvidenceValidation.id.asc()
    ).all()

    return {
        "claim_number": claim.claim_number,
        "claim_id": claim.id,
        "validation_count": len(records),
        "validations": [
            {
                "validation_id": record.id,
                "extraction_id": record.extraction_id,
                "requirement_id": record.requirement_id,
                "source_page": record.source_page,
                "reviewer": record.reviewer,
                "decision": record.decision,
                "checks": record.checks,
                "verification_note": record.verification_note,
                "created_at": record.created_at,
            }
            for record in records
        ],
    }

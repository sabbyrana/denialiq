from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.claim import Claim
from app.models.document_extraction import DocumentExtraction
from app.models.document_claim_link import DocumentClaimLink

router = APIRouter(prefix="/documents", tags=["Document to Claim"])


class ClaimConfirmation(BaseModel):
    organization_id: str
    confirm_extracted_data: bool


@router.post("/{document_id}/create-claim")
def create_claim_from_document(
    document_id: str,
    confirmation: ClaimConfirmation,
    db: Session = Depends(get_db),
):
    if not confirmation.confirm_extracted_data:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation of extracted data is required."
        )

    extraction = db.query(DocumentExtraction).filter(
        DocumentExtraction.document_id == document_id
    ).order_by(DocumentExtraction.id.desc()).first()

    if not extraction:
        raise HTTPException(status_code=404, detail="Extraction not found.")

    existing_link = db.query(DocumentClaimLink).filter(
        DocumentClaimLink.extraction_id == extraction.id
    ).first()

    if existing_link:
        existing_claim = db.query(Claim).filter(
            Claim.id == existing_link.claim_id
        ).first()

        return {
            "message": "This extraction has already been converted.",
            "claim_id": existing_claim.id,
            "claim_number": existing_claim.claim_number,
        }

    data = extraction.extracted_data or {}

    required_fields = [
        "claim_number",
        "payer_name",
        "billed_amount",
        "denial_code",
        "denial_reason",
        "patient_reference",
    ]

    missing = [
        field for field in required_fields
        if data.get(field) is None or data.get(field) == ""
    ]

    if missing:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Required claim information is missing.",
                "missing_fields": missing,
            },
        )

    duplicate = db.query(Claim).filter(
        Claim.claim_number == data["claim_number"]
    ).first()

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="A claim with this claim number already exists."
        )

    claim = Claim(
        claim_number=data["claim_number"],
        organization_id=confirmation.organization_id,
        patient_reference=data["patient_reference"],
        payer_name=data["payer_name"],
        billed_amount=data["billed_amount"],
        denial_code=data["denial_code"],
        denial_reason=data["denial_reason"],
        status="new",
    )

    try:
        db.add(claim)
        db.flush()

        link = DocumentClaimLink(
            extraction_id=extraction.id,
            claim_id=claim.id,
        )
        db.add(link)

        extraction.status = "claim_created"

        db.commit()
        db.refresh(claim)

        return {
            "message": "Claim created and linked to its source document.",
            "claim_id": claim.id,
            "claim_number": claim.claim_number,
            "status": claim.status,
            "extraction_id": extraction.id,
            "document_id": document_id,
        }

    except Exception as exc:
        db.rollback()
        print(f"CLAIM CONVERSION ERROR: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Claim conversion failed. Check backend logs."
        ) from exc


from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.claim import Claim
from app.models.investigation import Investigation
from app.models.resolution import ResolutionPlan
from app.services.resolution_engine import build_resolution_plan

router = APIRouter(prefix="/claims", tags=["Resolution"])


@router.post("/{claim_number}/resolution")
def create_resolution(
    claim_number: str,
    db: Session = Depends(get_db)
):
    claim = db.query(Claim).filter(
        Claim.claim_number == claim_number
    ).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")

    investigation = db.query(Investigation).filter(
        Investigation.claim_id == claim.id
    ).order_by(Investigation.id.desc()).first()

    if not investigation:
        raise HTTPException(
            status_code=409,
            detail="Run a claim investigation before generating a resolution plan."
        )

    try:
        plan = build_resolution_plan(claim, investigation)

        record = ResolutionPlan(
            claim_id=claim.id,
            investigation_id=investigation.id,
            plan=plan,
            status="review_required"
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return {
            "message": "Resolution plan generated and saved.",
            "resolution_id": record.id,
            "investigation_id": investigation.id,
            "result": record.plan,
            "created_at": record.created_at
        }

    except Exception as exc:
        db.rollback()
        print(f"RESOLUTION ERROR: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Resolution generation failed. Check backend logs."
        ) from exc

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.claim import Claim
from app.agents.orchestrator import run_claim_workflow

router = APIRouter(prefix="/claims", tags=["AI Agent Workflow"])

@router.post("/{claim_number}/workflow")
def execute_claim_workflow(claim_number: str, db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.claim_number == claim_number).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")

    try:
        return run_claim_workflow(db, claim)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        db.rollback()
        print(f"WORKFLOW ERROR: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=502,
            detail="AI workflow failed. Check backend logs; no appeal was submitted.",
        ) from exc

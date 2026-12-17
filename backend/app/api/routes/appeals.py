
from datetime import datetime, timezone, date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.claim import Claim
from app.models.investigation import Investigation
from app.models.resolution import ResolutionPlan
from app.models.appeal import Appeal, AppealEvidence
from app.services.appeal_service import generate_appeal_draft


router = APIRouter(prefix="/appeals", tags=["Appeal Management"])


class CreateAppealRequest(BaseModel):
    filing_deadline: date | None = None


class EvidenceRequest(BaseModel):
    evidence_type: str
    description: str
    source_reference: str
    verified_by: str
    verification_note: str


class ApprovalRequest(BaseModel):
    reviewer: str
    confirm_evidence_complete: bool
    review_note: str


class RejectionRequest(BaseModel):
    reviewer: str
    reason: str


class SubmissionRequest(BaseModel):
    submitted_by: str
    submission_method: str
    submission_reference: str




def _get_approval_blockers(resolution_plan):
    """Return blockers unless the linked resolution explicitly supports approval."""
    blockers = []

    if not isinstance(resolution_plan, dict):
        return ["The linked resolution plan is missing or invalid."]

    appeal_readiness = resolution_plan.get("appeal")
    if not isinstance(appeal_readiness, dict):
        return ["The resolution does not contain a valid appeal-readiness assessment."]

    if appeal_readiness.get("ready_for_drafting") is not True:
        blockers.append(
            "The linked resolution has not explicitly established appeal readiness."
        )

    missing_evidence = resolution_plan.get("missing_evidence")
    if not isinstance(missing_evidence, list) or missing_evidence:
        blockers.append("Required evidence is missing or unverified.")

    coverage = resolution_plan.get("evidence_coverage")
    if not isinstance(coverage, dict):
        blockers.append("Verified evidence coverage is unavailable.")
    else:
        requirements = coverage.get("requirements")
        total = coverage.get("total_requirements")
        verified = coverage.get("verified_requirements")

        if (
            not isinstance(requirements, list)
            or not requirements
            or not isinstance(total, int)
            or total <= 0
            or len(requirements) != total
            or verified != total
            or any(
                not isinstance(item, dict)
                or item.get("status") != "verified_present"
                for item in requirements
            )
        ):
            blockers.append(
                "Every denial-specific evidence requirement must be verified."
            )

    for key, message in (
        ("evidence_conflicts", "Unresolved evidence conflicts remain."),
        ("unverified_discrepancies", "Unverified evidence discrepancies remain."),
        ("claim_record_mismatches", "Claim-record mismatches remain unresolved."),
    ):
        items = resolution_plan.get(key)
        if not isinstance(items, list) or items:
            blockers.append(message)

    return blockers


@router.post("/claims/{claim_number}")
def create_appeal(
    claim_number: str,
    request: CreateAppealRequest,
    db: Session = Depends(get_db)
):
    claim = db.query(Claim).filter(
        Claim.claim_number == claim_number
    ).first()

    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")

    resolution = db.query(ResolutionPlan).filter(
        ResolutionPlan.claim_id == claim.id
    ).order_by(ResolutionPlan.id.desc()).first()

    if not resolution:
        raise HTTPException(
            status_code=409,
            detail="Generate a resolution plan before creating an appeal."
        )

    investigation = db.query(Investigation).filter(
        Investigation.id == resolution.investigation_id
    ).first()

    if not investigation:
        raise HTTPException(
            status_code=409,
            detail="The resolution's investigation record was not found."
        )

    draft = generate_appeal_draft(claim, resolution, investigation)

    appeal = Appeal(
        claim_id=claim.id,
        resolution_id=resolution.id,
        draft_text=draft,
        filing_deadline=request.filing_deadline,
        status="draft"
    )

    db.add(appeal)
    db.commit()
    db.refresh(appeal)

    return {
        "message": "Appeal draft created.",
        "appeal_id": appeal.id,
        "claim_number": claim.claim_number,
        "status": appeal.status,
        "draft": appeal.draft_text,
        "filing_deadline": appeal.filing_deadline,
        "human_review_required": True
    }


@router.get("/{appeal_id}")
def get_appeal(
    appeal_id: int,
    db: Session = Depends(get_db)
):
    appeal = db.query(Appeal).filter(
        Appeal.id == appeal_id
    ).first()

    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found.")

    evidence = db.query(AppealEvidence).filter(
        AppealEvidence.appeal_id == appeal.id
    ).all()

    return {
        "appeal_id": appeal.id,
        "claim_id": appeal.claim_id,
        "resolution_id": appeal.resolution_id,
        "status": appeal.status,
        "draft": appeal.draft_text,
        "filing_deadline": appeal.filing_deadline,
        "evidence": [
            {
                "id": item.id,
                "type": item.evidence_type,
                "description": item.description,
                "source_reference": item.source_reference,
                "verified_by": item.verified_by,
                "verification_note": item.verification_note,
                "verified_at": item.verified_at
            }
            for item in evidence
        ],
        "reviewed_by": appeal.reviewed_by,
        "review_note": appeal.review_note,
        "submitted_by": appeal.submitted_by,
        "submission_method": appeal.submission_method,
        "submission_reference": appeal.submission_reference,
        "submitted_at": appeal.submitted_at
    }


@router.post("/{appeal_id}/evidence")
def add_evidence(
    appeal_id: int,
    request: EvidenceRequest,
    db: Session = Depends(get_db)
):
    appeal = db.query(Appeal).filter(
        Appeal.id == appeal_id
    ).first()

    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found.")

    if appeal.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Evidence can only be added while the appeal is in draft status."
        )

    evidence = AppealEvidence(
        appeal_id=appeal.id,
        evidence_type=request.evidence_type,
        description=request.description,
        source_reference=request.source_reference,
        verified_by=request.verified_by,
        verification_note=request.verification_note
    )

    db.add(evidence)
    db.commit()
    db.refresh(evidence)

    return {
        "message": "Evidence reference recorded.",
        "evidence_id": evidence.id,
        "appeal_id": appeal.id,
        "verified_by": evidence.verified_by
    }


@router.post("/{appeal_id}/approve")
def approve_appeal(
    appeal_id: int,
    request: ApprovalRequest,
    db: Session = Depends(get_db)
):
    appeal = db.query(Appeal).filter(
        Appeal.id == appeal_id
    ).first()

    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found.")

    if appeal.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft appeals can be approved."
        )

    resolution = db.query(ResolutionPlan).filter(
        ResolutionPlan.id == appeal.resolution_id,
        ResolutionPlan.claim_id == appeal.claim_id
    ).first()

    if not resolution:
        raise HTTPException(
            status_code=409,
            detail="The appeal's linked resolution was not found or does not match its claim."
        )

    blockers = _get_approval_blockers(resolution.plan)

    if blockers:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Appeal approval is blocked by unresolved readiness requirements.",
                "blockers": blockers,
            }
        )

    if not request.confirm_evidence_complete:
        raise HTTPException(
            status_code=400,
            detail="Explicit evidence-completeness confirmation is required."
        )

    evidence = db.query(AppealEvidence).filter(
        AppealEvidence.appeal_id == appeal.id
    ).all()

    if not evidence:
        raise HTTPException(
            status_code=422,
            detail="At least one evidence reference is required."
        )

    appeal.status = "approved"
    appeal.reviewed_by = request.reviewer
    appeal.review_note = request.review_note
    appeal.reviewed_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Appeal approved by the recorded reviewer.",
        "appeal_id": appeal.id,
        "status": appeal.status,
        "reviewed_by": appeal.reviewed_by,
        "approved_at": appeal.reviewed_at
    }


@router.post("/{appeal_id}/reject")
def reject_appeal(
    appeal_id: int,
    request: RejectionRequest,
    db: Session = Depends(get_db)
):
    appeal = db.query(Appeal).filter(
        Appeal.id == appeal_id
    ).first()

    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found.")

    if appeal.status != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft appeals can be rejected."
        )

    appeal.status = "rejected"
    appeal.reviewed_by = request.reviewer
    appeal.review_note = request.reason
    appeal.reviewed_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Appeal rejected.",
        "appeal_id": appeal.id,
        "status": appeal.status,
        "reviewed_by": appeal.reviewed_by
    }


@router.post("/{appeal_id}/record-submission")
def record_submission(
    appeal_id: int,
    request: SubmissionRequest,
    db: Session = Depends(get_db)
):
    appeal = db.query(Appeal).filter(
        Appeal.id == appeal_id
    ).first()

    if not appeal:
        raise HTTPException(status_code=404, detail="Appeal not found.")

    if appeal.status != "approved":
        raise HTTPException(
            status_code=409,
            detail="Only approved appeals can have a submission recorded."
        )

    appeal.status = "submitted_user_reported"
    appeal.submitted_by = request.submitted_by
    appeal.submission_method = request.submission_method
    appeal.submission_reference = request.submission_reference
    appeal.submitted_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Submission details recorded as user-reported.",
        "appeal_id": appeal.id,
        "status": appeal.status,
        "submission_reference": appeal.submission_reference,
        "independently_verified": False
    }

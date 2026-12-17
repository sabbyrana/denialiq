from datetime import datetime, timezone
from math import ceil

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.models.claim import Claim
from app.models.claim_audit import ClaimAuditEvent, ClaimStatusHistory
from app.models.document_claim_link import DocumentClaimLink
from app.models.document_extraction import DocumentExtraction
from app.schemas.claim import ClaimCreate, ClaimUpdate, ClaimStatusUpdate, ClaimArchiveRequest
from app.services.denial_classifier import classify_denial
from app.services.investigation_storage import run_and_save_investigation

router = APIRouter(prefix="/claims", tags=["Claims"])

VALID_STATUSES = {
    "new", "pending", "under_review", "review_required",
    "in_progress", "draft", "submitted", "resolved", "closed",
}
TRANSITIONS = {
    "new": {"pending", "under_review", "review_required", "in_progress", "closed"},
    "pending": {"under_review", "review_required", "in_progress", "closed"},
    "under_review": {"review_required", "in_progress", "draft", "closed"},
    "review_required": {"under_review", "in_progress", "closed"},
    "in_progress": {"under_review", "review_required", "draft", "submitted", "resolved", "closed"},
    "draft": {"in_progress", "submitted", "closed"},
    "submitted": {"in_progress", "resolved", "closed"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}


def _get_claim(
    db: Session,
    claim_number: str,
    organization_id: str,
    include_archived: bool = False,
) -> Claim:
    q = db.query(Claim).filter(
        Claim.claim_number == claim_number,
        Claim.organization_id == organization_id,
    )
    if not include_archived:
        q = q.filter(Claim.archived_at.is_(None))
    claim = q.first()
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return claim


def _claim_dict(claim: Claim) -> dict:
    return {
        "id": claim.id,
        "claim_number": claim.claim_number,
        "organization_id": claim.organization_id,
        "patient_reference": claim.patient_reference,
        "payer_name": claim.payer_name,
        "billed_amount": float(claim.billed_amount),
        "denial_code": claim.denial_code,
        "denial_reason": claim.denial_reason,
        "status": claim.status,
        "created_at": claim.created_at,
        "archived_at": claim.archived_at,
    }


def _audit(db: Session, claim_id: int, event_type: str, changed_fields: list[str], reason: str | None = None) -> None:
    db.add(ClaimAuditEvent(
        claim_id=claim_id, event_type=event_type,
        changed_fields=changed_fields,
        reason=reason, actor_type="system",
    ))


@router.get("/")
def get_claims(
    q: str | None = Query(default=None, max_length=200),
    status: str | None = None,
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    include_archived: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed_sort = {
        "created_at": Claim.created_at, "claim_number": Claim.claim_number,
        "payer_name": Claim.payer_name, "billed_amount": Claim.billed_amount,
        "status": Claim.status,
    }
    if sort_by not in allowed_sort:
        raise HTTPException(status_code=422, detail="Unsupported sort field.")
    query = db.query(Claim).filter(
        Claim.organization_id == current_user.organization_id
    )
    if not include_archived:
        query = query.filter(Claim.archived_at.is_(None))
    if status:
        if status not in VALID_STATUSES:
            raise HTTPException(status_code=422, detail="Unsupported claim status.")
        query = query.filter(Claim.status == status)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(
            Claim.claim_number.ilike(term),
            Claim.patient_reference.ilike(term),
            Claim.payer_name.ilike(term),
            Claim.denial_code.ilike(term),
        ))
    total = query.count()
    order_col = allowed_sort[sort_by]
    query = query.order_by((asc if sort_order == "asc" else desc)(order_col), Claim.id.desc())
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [_claim_dict(row) for row in rows],
        "total": total, "page": page, "page_size": page_size,
        "pages": ceil(total / page_size) if total else 0,
    }


@router.post("/", status_code=201)
def create_claim(payload: ClaimCreate, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    if db.query(Claim).filter(
        Claim.claim_number == payload.claim_number,
        Claim.organization_id == current_user.organization_id,
    ).first():
        raise HTTPException(status_code=409, detail="A claim with this claim number already exists.")
    claim_data = payload.model_dump(exclude={"organization_id", "status"})
    claim = Claim(
        **claim_data,
        organization_id=current_user.organization_id,
        status="new",
    )
    try:
        db.add(claim)
        db.flush()
        db.add(ClaimStatusHistory(
            claim_id=claim.id, old_status=None, new_status=claim.status,
            reason="Claim created", actor_type="system",
        ))
        _audit(db, claim.id, "created", ["claim"])
        db.commit()
        db.refresh(claim)
        return _claim_dict(claim)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Claim number or organization constraint failed.") from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to create claim.") from exc


@router.get("/{claim_number}")
def get_claim(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    return _claim_dict(_get_claim(db, claim_number, current_user.organization_id))


@router.patch("/{claim_number}")
def update_claim(claim_number: str, payload: ClaimUpdate, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No claim fields provided for update.")
    for field in ("patient_reference", "payer_name", "billed_amount"):
        if field in updates and updates[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")
    changed = [field for field, value in updates.items() if getattr(claim, field) != value]
    if not changed:
        return _claim_dict(claim)
    for field, value in updates.items():
        setattr(claim, field, value)
    try:
        _audit(db, claim.id, "updated", changed)
        db.commit()
        db.refresh(claim)
        return _claim_dict(claim)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to update claim.") from exc


@router.patch("/{claim_number}/status")
def update_claim_status(claim_number: str, payload: ClaimStatusUpdate, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id)
    new_status = payload.status
    if new_status == claim.status:
        return {"message": "Claim status unchanged.", "claim_number": claim.claim_number, "status": claim.status}
    if new_status not in TRANSITIONS.get(claim.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Invalid claim status transition: {claim.status} -> {new_status}.",
        )
    old_status = claim.status
    claim.status = new_status
    try:
        db.add(ClaimStatusHistory(
            claim_id=claim.id, old_status=old_status, new_status=new_status,
            reason=payload.reason, actor_type="system",
        ))
        _audit(db, claim.id, "status_changed", ["status"], reason=payload.reason)
        db.commit()
        db.refresh(claim)
        return {"message": "Claim status updated successfully.", "claim_number": claim.claim_number, "status": claim.status}
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to update claim status.") from exc


@router.get("/{claim_number}/history")
def get_claim_history(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id, include_archived=True)
    statuses = db.query(ClaimStatusHistory).filter(
        ClaimStatusHistory.claim_id == claim.id
    ).order_by(ClaimStatusHistory.created_at.asc(), ClaimStatusHistory.id.asc()).all()
    audits = db.query(ClaimAuditEvent).filter(
        ClaimAuditEvent.claim_id == claim.id
    ).order_by(ClaimAuditEvent.created_at.asc(), ClaimAuditEvent.id.asc()).all()
    return {
        "claim_number": claim.claim_number,
        "status_history": [{
            "old_status": row.old_status, "new_status": row.new_status,
            "reason": row.reason, "actor_type": row.actor_type, "created_at": row.created_at, "reason": row.reason,
        } for row in statuses],
        "audit_events": [{
            "event_type": row.event_type, "changed_fields": row.changed_fields,
            "actor_type": row.actor_type, "created_at": row.created_at,
        } for row in audits],
    }


@router.post("/{claim_number}/archive")
def archive_claim(claim_number: str, payload: ClaimArchiveRequest, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id)
    claim.archived_at = datetime.now(timezone.utc)
    try:
        _audit(db, claim.id, "archived", ["archived_at"], reason=payload.reason)
        db.commit()
        return {"message": "Claim archived.", "claim_number": claim.claim_number, "archived_at": claim.archived_at}
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to archive claim.") from exc


@router.post("/{claim_number}/restore")
def restore_claim(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id, include_archived=True)
    if claim.archived_at is None:
        raise HTTPException(status_code=409, detail="Claim is not archived.")
    claim.archived_at = None
    try:
        _audit(db, claim.id, "restored", ["archived_at"])
        db.commit()
        return {"message": "Claim restored.", "claim_number": claim.claim_number}
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to restore claim.") from exc


@router.get("/{claim_number}/analysis")
def analyze_claim(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id)
    classification = classify_denial(claim.denial_code, claim.denial_reason)
    return {
        "claim_number": claim.claim_number, "payer_name": claim.payer_name,
        "billed_amount": float(claim.billed_amount), "denial_reason": claim.denial_reason,
        "classification": classification,
    }


@router.post("/{claim_number}/investigation")
def create_investigation(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id)
    try:
        investigation = run_and_save_investigation(db, claim)
        return {
            "message": "Investigation completed and saved successfully",
            "investigation_id": investigation.id, "claim_number": claim.claim_number,
            "model": investigation.model_name, "result": investigation.result,
            "created_at": investigation.created_at,
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail="Investigation failed. Check the backend logs.") from exc


@router.get("/{claim_number}/documents")
def get_claim_documents(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id, include_archived=True)
    records = (
        db.query(DocumentClaimLink, DocumentExtraction)
        .join(DocumentExtraction, DocumentClaimLink.extraction_id == DocumentExtraction.id)
        .filter(DocumentClaimLink.claim_id == claim.id)
        .order_by(DocumentClaimLink.created_at.desc()).all()
    )
    documents = [{
        "link_id": link.id, "extraction_id": extraction.id,
        "document_id": extraction.document_id, "original_filename": extraction.original_filename,
        "status": extraction.status, "extracted_data": extraction.extracted_data,
        "missing_fields": extraction.missing_fields, "field_evidence": extraction.field_evidence,
        "page_metadata": extraction.page_metadata, "linked_at": link.created_at,
    } for link, extraction in records]
    return {
        "claim_number": claim.claim_number, "claim_id": claim.id,
        "document_count": len(documents), "documents": documents,
    }


@router.get("/{claim_number}/evidence")
def get_claim_evidence(claim_number: str, current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    claim = _get_claim(db, claim_number, current_user.organization_id, include_archived=True)
    records = (
        db.query(DocumentClaimLink, DocumentExtraction)
        .join(DocumentExtraction, DocumentClaimLink.extraction_id == DocumentExtraction.id)
        .filter(DocumentClaimLink.claim_id == claim.id)
        .order_by(DocumentClaimLink.created_at.asc()).all()
    )
    evidence_items, field_values = [], {}
    verified_statuses = {"reviewer_confirmed"}
    for link, extraction in records:
        extracted_data, field_evidence = extraction.extracted_data, extraction.field_evidence
        if not isinstance(extracted_data, dict) or not isinstance(field_evidence, dict):
            continue
        for field, source in field_evidence.items():
            if not isinstance(source, dict):
                continue
            value = extracted_data.get(field)
            if value is None:
                continue
            verification_status = source.get("verification_status")
            is_verified = verification_status in verified_statuses
            evidence_items.append({
                "field": field, "value": value, "extraction_id": extraction.id,
                "link_id": link.id, "document_id": extraction.document_id,
                "original_filename": extraction.original_filename,
                "source_page": source.get("source_page"), "source_text": source.get("source_text"),
                "verification_status": verification_status, "is_verified": is_verified,
            })
            groups = field_values.setdefault(field, [])
            group = next((g for g in groups if g["value"] == value), None)
            if group is None:
                group = {"value": value, "has_verified_evidence": False, "documents": []}
                groups.append(group)
            if is_verified:
                group["has_verified_evidence"] = True
            group["documents"].append({
                "extraction_id": extraction.id, "original_filename": extraction.original_filename,
                "source_page": source.get("source_page"),
                "verification_status": verification_status, "is_verified": is_verified,
            })
    conflicts, discrepancies = [], []
    for field, groups in field_values.items():
        if len(groups) <= 1:
            continue
        verified_groups = [g for g in groups if g["has_verified_evidence"]]
        target = conflicts if len(verified_groups) > 1 else discrepancies
        target.append({"field": field, "values": groups})
    return {
        "claim_number": claim.claim_number, "claim_id": claim.id,
        "total_documents": len(records), "total_evidence_items": len(evidence_items),
        "conflict_count": len(conflicts), "conflicts": conflicts,
        "discrepancy_count": len(discrepancies), "unverified_discrepancies": discrepancies,
        "evidence": evidence_items,
    }

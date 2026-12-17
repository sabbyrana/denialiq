from sqlalchemy.orm import Session

from app.agents.classifier_agent import run_classifier_agent
from app.agents.policy_agent import search_payer_policy
from app.agents.compliance_qa_agent import run_compliance_qa
from app.models.resolution import ResolutionPlan
from app.services.investigation_storage import run_and_save_investigation
from app.services.resolution_engine import build_resolution_plan

def run_claim_workflow(db: Session, claim) -> dict:
    claim_context = {
        "claim_number": claim.claim_number,
        "payer_name": claim.payer_name,
        "billed_amount": claim.billed_amount,
        "denial_code": claim.denial_code,
        "denial_reason": claim.denial_reason,
    }

    classification = run_classifier_agent(claim_context)
    investigation_record = run_and_save_investigation(db, claim)
    policy_result = search_payer_policy(claim.payer_name, claim.denial_code)

    resolution = build_resolution_plan(claim, investigation_record)
    resolution["payer_policy_research"] = {
        "status": policy_result["status"],
        "matches": policy_result["matches"],
        "message": policy_result["message"],
    }
    resolution["human_review_required"] = True

    qa = run_compliance_qa(
        claim, classification, investigation_record.result,
        resolution, policy_result,
    )

    resolution_record = ResolutionPlan(
        claim_id=claim.id,
        investigation_id=investigation_record.id,
        plan=resolution,
        status="review_required",
    )
    db.add(resolution_record)
    db.commit()
    db.refresh(resolution_record)

    return {
        "claim_number": claim.claim_number,
        "workflow_status": "review_required" if qa["passed"] else "blocked_for_review",
        "agents": {
            "classifier": {"status": "completed", "result": classification},
            "investigation": {
                "status": "completed",
                "investigation_id": investigation_record.id,
                "model": investigation_record.model_name,
                "result": investigation_record.result,
            },
            "policy_research": {"status": policy_result["status"], **policy_result},
            "resolution": {
                "status": "completed",
                "resolution_id": resolution_record.id,
                "result": resolution_record.plan,
            },
            "compliance_qa": {"status": qa["status"], "result": qa},
            "appeal_writer": {
                "status": "awaiting_review",
                "message": "Create a draft through the Appeals module after reviewing evidence and policy.",
            },
            "human_approval": {
                "status": "required",
                "message": "An authorized reviewer must verify source evidence and approve any appeal.",
            },
            "tracking": {
                "status": "not_submitted",
                "message": "Submission tracking begins only after an approved appeal is submitted.",
            },
        },
        "next_action": (
            "Review evidence and policy match, then create an appeal draft."
            if qa["passed"] else
            "Resolve blocking issues and verify source documents before creating or approving an appeal."
        ),
        "created_at": resolution_record.created_at,
    }

from datetime import date


def run_compliance_qa(
    claim,
    classification: dict,
    investigation: dict,
    resolution: dict,
    policy_result: dict,
) -> dict:
    """Conservative structural checks; this is not legal or HIPAA certification."""
    blockers = []
    warnings = []

    if not claim.claim_number:
        blockers.append("Claim number is missing.")

    if not claim.payer_name:
        blockers.append("Payer name is missing.")

    if not claim.denial_code and not claim.denial_reason:
        blockers.append("Denial code and denial reason are both missing.")

    if classification.get("category") == "unknown":
        blockers.append(
            "Denial classification is unknown; specialist review is required."
        )

    if investigation.get("root_cause") in (None, "", "undetermined"):
        blockers.append(
            "Root cause has not been established by source evidence."
        )

    missing = investigation.get("missing_evidence", [])

    if not isinstance(missing, list):
        blockers.append("Investigation missing_evidence is not a valid list.")
    elif missing:
        blockers.append(
            "Investigation identifies missing or unverified required evidence."
        )

    evidence_analysis = investigation.get("evidence_analysis", {})

    if not isinstance(evidence_analysis, dict):
        blockers.append("Evidence analysis is missing or invalid.")
        evidence_analysis = {}

    if evidence_analysis.get("conflict_count", 0) > 0:
        blockers.append(
            "Conflicting verified document values require human resolution."
        )

    if evidence_analysis.get("discrepancy_count", 0) > 0:
        blockers.append(
            "Unverified document discrepancies require human review."
        )

    if evidence_analysis.get("claim_record_mismatch_count", 0) > 0:
        blockers.append(
            "Extracted document values differ from the claim record."
        )

    if evidence_analysis.get("total_documents", 0) == 0:
        blockers.append("No linked source documents are available.")

    if policy_result.get("status") != "matched":
        blockers.append(
            "No matching payer policy is available in the local knowledge base."
        )
    else:
        warnings.append(
            "A local policy match exists; a qualified reviewer must verify "
            "version, effective date and applicability."
        )

    if resolution.get("human_review_required") is not True:
        blockers.append("Human review safeguard is not enabled.")

    if resolution.get("appeal", {}).get("ready_for_drafting"):
        warnings.append(
            "The resolution engine marked drafting readiness; "
            "this QA check does not authorize submission."
        )

    if claim.billed_amount is None or float(claim.billed_amount) < 0:
        blockers.append("Billed amount is missing or invalid.")

    return {
        "status": "passed_with_warnings" if not blockers else "blocked",
        "passed": len(blockers) == 0,
        "blocking_issues": blockers,
        "warnings": warnings,
        "checked_at": date.today().isoformat(),
        "human_review_required": True,
        "submission_authorized": False,
        "disclaimer": (
            "Automated structural checks only; not legal, clinical, "
            "payer-coverage or HIPAA compliance certification."
        ),
    }

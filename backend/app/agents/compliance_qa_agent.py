from datetime import date


def _valid_policy_provenance(policy):
    if not isinstance(policy, dict):
        return False

    required = (
        "payer_name",
        "policy_id",
        "title",
        "effective_date",
        "source_name",
        "source_url",
        "denial_codes",
    )
    if any(not policy.get(field) for field in required):
        return False

    try:
        effective = date.fromisoformat(policy["effective_date"])
    except (TypeError, ValueError):
        return False

    expiration_value = policy.get("expiration_date", policy.get("end_date"))
    expiration = None
    if expiration_value not in (None, ""):
        try:
            expiration = date.fromisoformat(expiration_value)
        except (TypeError, ValueError):
            return False

    today = date.today()
    if effective > today:
        return False
    if expiration is not None and expiration < today:
        return False

    if not isinstance(policy.get("denial_codes"), list):
        return False

    from urllib.parse import urlparse
    parsed = urlparse(str(policy.get("source_url", "")))
    if parsed.scheme != "https" or not parsed.netloc:
        return False

    return True


def run_compliance_qa(
    claim,
    classification: dict,
    investigation: dict,
    resolution: dict,
    policy_result: dict,
) -> dict:
    """Conservative structural checks; not legal or HIPAA certification."""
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

    for field, message in (
        ("conflict_count", "Conflicting verified document values require human resolution."),
        ("discrepancy_count", "Unverified document discrepancies require human review."),
        ("claim_record_mismatch_count", "Extracted document values differ from the claim record."),
    ):
        value = evidence_analysis.get(field, 0)
        if not isinstance(value, (int, float)) or value > 0:
            blockers.append(message)

    total_documents = evidence_analysis.get("total_documents", 0)
    if not isinstance(total_documents, (int, float)) or total_documents <= 0:
        blockers.append("No linked source documents are available.")

    if not isinstance(policy_result, dict) or policy_result.get("status") != "matched":
        blockers.append(
            "No verified, currently applicable matching payer policy is available."
        )
    else:
        matches = policy_result.get("matches")
        if not isinstance(matches, list) or not matches:
            blockers.append("Policy result is marked matched but contains no policy records.")
        elif any(not _valid_policy_provenance(item) for item in matches):
            blockers.append(
                "Policy provenance, source URL, or effective-date validation failed."
            )
        else:
            warnings.append(
                "A local policy match exists; a qualified reviewer must verify "
                "source authenticity, version and applicability."
            )

    if not isinstance(resolution, dict) or resolution.get("human_review_required") is not True:
        blockers.append("Human review safeguard is not enabled.")

    appeal = resolution.get("appeal", {})
    if isinstance(appeal, dict) and appeal.get("ready_for_drafting"):
        warnings.append(
            "The resolution engine marked drafting readiness; "
            "this QA check does not authorize submission."
        )

    amount = claim.billed_amount
    try:
        if amount is None or float(amount) < 0:
            blockers.append("Billed amount is missing or invalid.")
    except (TypeError, ValueError):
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
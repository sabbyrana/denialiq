def build_resolution_plan(claim, investigation):
    code = (claim.denial_code or "").strip().upper()
    result = investigation.result or {}

    missing_evidence = result.get("missing_evidence", [])
    confirmed_facts = result.get("confirmed_facts", [])
    evidence_analysis = result.get("evidence_analysis", {})
    evidence_coverage = result.get("evidence_coverage", {})
    if not isinstance(evidence_coverage, dict):
        evidence_coverage = {}

    if not isinstance(missing_evidence, list):
        missing_evidence = ["Evidence requires human verification."]

    if not isinstance(confirmed_facts, list):
        confirmed_facts = []

    if not isinstance(evidence_analysis, dict):
        evidence_analysis = {}

    rules = {
        "CO-197": [
            "Obtain the authorization record from the provider or authorization system.",
            "Match authorization dates against the date of service.",
            "Verify the authorized service, provider, units and procedure codes.",
            "Compare authorization details with the submitted claim.",
            "Check the payer's applicable authorization policies.",
        ],
        "CO-50": [
            "Obtain the complete clinical documentation.",
            "Review the payer's applicable medical necessity policy.",
            "Compare clinical findings with policy criteria.",
            "Identify missing clinical records.",
        ],
        "CO-16": [
            "Obtain the complete remittance advice.",
            "Identify missing or incorrect claim information.",
            "Compare submitted claim data with source documentation.",
            "Correct verified errors before considering resubmission.",
        ],
        "CO-18": [
            "Retrieve previous claim submissions and payer responses.",
            "Check whether the earlier claim was paid, pending or rejected.",
            "Compare claim identifiers, dates and billed services.",
            "Determine whether a corrected claim or payer inquiry is appropriate.",
        ],
    }

    actions = rules.get(code, [
        "Review the complete remittance advice.",
        "Obtain the applicable payer policy.",
        "Verify submitted claim data against source documentation.",
        "Escalate unclear cases for specialist review.",
    ])

    conflicts = evidence_analysis.get("conflicts", [])
    discrepancies = evidence_analysis.get("unverified_discrepancies", [])
    claim_mismatches = evidence_analysis.get("claim_record_mismatches", [])

    if conflicts:
        actions.insert(
            0,
            "Resolve verified conflicts by reviewing the original documents and cited pages.",
        )

    if discrepancies:
        actions.insert(
            0,
            "Investigate unverified discrepancies before relying on the extracted values.",
        )

    if claim_mismatches:
        actions.insert(
            0,
            "Reconcile document values against the claim record and correct only verified errors.",
        )

    root_cause = result.get("root_cause", "undetermined")

    if conflicts:
        blocker = "Conflicting verified document evidence requires resolution."
    elif discrepancies:
        blocker = "Unverified document discrepancies require review."
    elif claim_mismatches:
        blocker = "Document values differ from the claim record."
    elif missing_evidence:
        blocker = "Required evidence is missing or unverified."
    elif root_cause == "undetermined":
        blocker = "The denial root cause has not been established."
    else:
        blocker = "Payer deadline and supporting evidence require verification."

    return {
        "claim_number": claim.claim_number,
        "denial_code": code,
        "denial_category": result.get("denial_category", "unknown"),
        "root_cause": root_cause,
        "confirmed_facts": confirmed_facts,
        "corrective_actions": actions,
        "missing_evidence": missing_evidence,
        "evidence_summary": {
            "total_documents": evidence_analysis.get("total_documents", 0),
            "total_evidence_items": evidence_analysis.get("total_evidence_items", 0),
            "verified_evidence_items": evidence_analysis.get("verified_evidence_items", 0),
            "unverified_evidence_items": evidence_analysis.get("unverified_evidence_items", 0),
            "conflict_count": evidence_analysis.get("conflict_count", 0),
            "discrepancy_count": evidence_analysis.get("discrepancy_count", 0),
            "claim_record_mismatch_count": evidence_analysis.get(
                "claim_record_mismatch_count", 0
            ),
            "coverage_total_requirements": evidence_coverage.get(
                "total_requirements", 0
            ),
            "coverage_identified_requirements": evidence_coverage.get(
                "identified_requirements", 0
            ),
            "coverage_verified_requirements": evidence_coverage.get(
                "verified_requirements", 0
            ),
            "identified_coverage_percent": evidence_coverage.get(
                "identified_coverage_percent", 0
            ),
            "verified_coverage_percent": evidence_coverage.get(
                "verified_coverage_percent", 0
            ),
        },
        "evidence_coverage": evidence_coverage,
        "evidence_conflicts": conflicts,
        "unverified_discrepancies": discrepancies,
        "claim_record_mismatches": claim_mismatches,
        "appeal": {
            "recommended": False,
            "ready_for_drafting": False,
            "blocker": blocker,
        },
        "human_review_required": True,
        "status": "review_required",
        "limitations": [
            "Payer-specific policy and filing deadlines have not been independently verified.",
            "Document text matching does not establish document authenticity.",
            "No appeal submission or claim correction has been performed.",
        ],
    }

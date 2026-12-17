from app.services.denial_classifier import classify_denial
from app.services.evidence_analysis import analyze_claim_evidence
from app.services.evidence_coverage import analyze_evidence_coverage


INVESTIGATION_ENGINE_VERSION = "deterministic-evidence-engine-v2"


def investigate_denial(
    claim_data: dict,
    linked_documents: list[dict] | None = None,
) -> dict:
    """
    Build an evidence-first investigation.

    Root cause remains undetermined. Automated document classification
    does not establish authenticity, completeness, or factual accuracy.
    Human review remains mandatory.
    """
    linked_documents = linked_documents or []

    denial_classification = classify_denial(
        claim_data.get("denial_code"),
        claim_data.get("denial_reason"),
    )

    evidence_analysis = analyze_claim_evidence(
        claim_data,
        linked_documents,
    )

    evidence_coverage = analyze_evidence_coverage(
        claim_data.get("denial_code"),
        linked_documents,
    )

    confirmed_facts = []

    for item in evidence_analysis["evidence"]:
        if item["is_verified"]:
            confirmed_facts.append({
                "field": item["field"],
                "value": item["value"],
                "source": {
                    "document_id": item["document_id"],
                    "extraction_id": item["extraction_id"],
                    "filename": item["original_filename"],
                    "page": item["source_page"],
                    "source_text": item["source_text"],
                },
                "verification_status": item["verification_status"],
            })

    possible_causes = []

    if evidence_analysis["conflict_count"]:
        possible_causes.append(
            "Linked documents contain conflicting verified values."
        )

    if evidence_analysis["discrepancy_count"]:
        possible_causes.append(
            "Linked documents contain differing values that are not both verified."
        )

    if evidence_analysis["claim_record_mismatch_count"]:
        possible_causes.append(
            "One or more extracted document values differ from the claim record."
        )

    if not linked_documents:
        possible_causes.append(
            "The investigation has no linked source documents to evaluate."
        )

    if evidence_coverage["missing_requirements"]:
        possible_causes.append(
            "One or more denial-specific evidence requirements have no identified document."
        )

    if evidence_coverage["unverified_requirements"]:
        possible_causes.append(
            "One or more denial-specific evidence requirements have only uncertain document classifications."
        )

    provisional_requirements = [
        item
        for item in evidence_coverage["requirements"]
        if item.get("status") == "provisionally_present"
    ]

    if provisional_requirements:
        possible_causes.append(
            "Some evidence requirements have provisionally identified documents that still require reviewer confirmation."
        )

    # Compliance QA blocks until every requirement is reviewer-confirmed.
    # A provisional match is identified coverage, not verified evidence.
    missing_evidence = [
        item["description"]
        for item in evidence_coverage["requirements"]
        if item["status"] != "verified_present"
    ]

    if not evidence_analysis["evidence"] and linked_documents:
        missing_evidence.append(
            "Linked documents contain no usable extracted field evidence."
        )

    recommended_actions = [
        "Review every linked source document and its cited page.",
        "Confirm each automatically classified document type against the original document.",
        "Resolve conflicting or discrepant extracted values with the original records.",
        "Obtain missing denial-specific evidence identified by the coverage analysis.",
        "Verify applicable payer policy and filing deadlines independently.",
        "Require an authorized human reviewer before preparing or approving an appeal.",
    ]

    return {
        "denial_category": denial_classification.get("category", "unknown"),
        "root_cause": "undetermined",
        "confirmed_facts": confirmed_facts,
        "possible_causes": possible_causes,
        "missing_evidence": missing_evidence,
        "recommended_actions": recommended_actions,
        "appeal_recommended": False,
        "human_review_required": True,
        "confidence": "low",
        "limitations": [
            "Root cause is not established by the currently available evidence.",
            "Text matching does not establish document authenticity or factual accuracy.",
            "Automated document classification is provisional until confirmed by a reviewer.",
            "Document classification does not establish substantive evidence sufficiency.",
            "Payer-specific policy applicability and deadlines are not independently verified.",
            "No appeal has been drafted or submitted.",
        ],
        "classification": denial_classification,
        "evidence_analysis": evidence_analysis,
        "evidence_coverage": evidence_coverage,
    }

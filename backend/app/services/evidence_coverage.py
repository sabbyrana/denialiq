REQUIREMENTS = {
    "CO-197": [
        {
            "id": "authorization_record",
            "description": "Authorization record containing authorization number and applicable service details.",
            "document_types": ["authorization_record"],
            "verification_mode": "document_presence",
        },
        {
            "id": "authorization_claim_match",
            "description": "Evidence matching authorization dates, provider, units and procedure codes to the claim.",
            "document_types": ["authorization_record"],
            "verification_mode": "substantive_validation",
            "required_checks": [
                "authorization_dates_match",
                "provider_matches",
                "units_match",
                "procedure_codes_match",
            ],
        },
    ],
    "CO-50": [
        {
            "id": "clinical_documentation",
            "description": "Clinical documentation supporting the billed service.",
            "document_types": ["clinical_documentation"],
            "verification_mode": "document_presence",
        },
        {
            "id": "medical_necessity_criteria",
            "description": "Applicable medical-necessity criteria and evidence addressing those criteria.",
            "document_types": ["payer_policy", "clinical_documentation"],
            "verification_mode": "document_presence",
        },
    ],
    "CO-16": [
        {
            "id": "remittance_advice",
            "description": "Complete remittance advice identifying missing or incorrect information.",
            "document_types": ["remittance_advice"],
            "verification_mode": "document_presence",
        },
        {
            "id": "claim_submission",
            "description": "Submitted claim details and supporting source documentation.",
            "document_types": ["claim_submission"],
            "verification_mode": "document_presence",
        },
    ],
    "CO-18": [
        {
            "id": "previous_claim",
            "description": "Previous claim submission records.",
            "document_types": ["prior_claim_record", "claim_submission"],
            "verification_mode": "document_presence",
        },
        {
            "id": "previous_payer_response",
            "description": "Payer responses or remittance records for the earlier submission.",
            "document_types": ["remittance_advice"],
            "verification_mode": "document_presence",
        },
    ],
}

DEFAULT_REQUIREMENTS = [
    {
        "id": "denial_documentation",
        "description": "Complete remittance advice or equivalent payer denial documentation.",
        "document_types": ["remittance_advice"],
        "verification_mode": "document_presence",
    },
    {
        "id": "supporting_documentation",
        "description": "Supporting source documentation relevant to the denial.",
        "document_types": [
            "claim_submission",
            "clinical_documentation",
            "authorization_record",
        ],
        "verification_mode": "document_presence",
    },
]


def _classification(document):
    metadata = document.get("page_metadata")

    if not isinstance(metadata, dict):
        metadata = {}

    classification = metadata.get("document_classification")

    if not isinstance(classification, dict):
        classification = document.get("document_classification")

    return classification if isinstance(classification, dict) else {}


def _matches_requirement(classification, requirement):
    document_type = classification.get("document_type")

    if document_type in requirement["document_types"]:
        return True

    if classification.get("status") == "uncertain":
        candidates = classification.get("candidate_types", [])

        if isinstance(candidates, list):
            return any(
                isinstance(candidate, dict)
                and candidate.get("document_type") in requirement["document_types"]
                for candidate in candidates
            )

    return False


def _substantive_validation_confirmed(document, requirement):
    validations = document.get("requirement_validations")

    if not isinstance(validations, dict):
        return False

    validation = validations.get(requirement["id"])

    if not isinstance(validation, dict):
        return False

    if validation.get("status") != "reviewer_confirmed":
        return False

    checks = validation.get("checks")

    if not isinstance(checks, dict):
        return False

    required_checks = requirement.get("required_checks", [])

    return bool(required_checks) and all(
        checks.get(check) is True
        for check in required_checks
    )


def analyze_evidence_coverage(denial_code, documents):
    """Calculate document identification and requirement verification separately."""
    code = (denial_code or "").strip().upper()
    requirements = REQUIREMENTS.get(code, DEFAULT_REQUIREMENTS)

    if not isinstance(documents, list):
        documents = []

    results = []

    for requirement in requirements:
        matches = []

        for document in documents:
            if not isinstance(document, dict):
                continue

            classification = _classification(document)

            if not _matches_requirement(classification, requirement):
                continue

            classification_status = classification.get("status")
            verification_mode = requirement.get(
                "verification_mode",
                "document_presence",
            )

            if verification_mode == "substantive_validation":
                if _substantive_validation_confirmed(document, requirement):
                    coverage_status = "verified_present"
                else:
                    coverage_status = "unverified"

            elif classification_status == "reviewer_confirmed":
                coverage_status = "verified_present"

            elif classification_status == "provisional":
                coverage_status = "provisionally_present"

            else:
                coverage_status = "unverified"

            matches.append({
                "document_id": document.get("document_id"),
                "extraction_id": document.get("extraction_id"),
                "filename": document.get("original_filename"),
                "document_type": classification.get("document_type"),
                "classification_status": classification_status,
                "coverage_status": coverage_status,
                "verification_mode": verification_mode,
            })

        if any(item["coverage_status"] == "verified_present" for item in matches):
            status = "verified_present"
        elif any(item["coverage_status"] == "provisionally_present" for item in matches):
            status = "provisionally_present"
        elif matches:
            status = "unverified"
        else:
            status = "missing"

        results.append({
            "requirement_id": requirement["id"],
            "description": requirement["description"],
            "verification_mode": requirement.get(
                "verification_mode",
                "document_presence",
            ),
            "required_checks": requirement.get("required_checks", []),
            "status": status,
            "matched_documents": matches,
        })

    total = len(results)

    identified = sum(
        1 for item in results
        if item["status"] in {
            "verified_present",
            "provisionally_present",
        }
    )

    verified = sum(
        1 for item in results
        if item["status"] == "verified_present"
    )

    unverified = sum(
        1 for item in results
        if item["status"] == "unverified"
    )

    missing = sum(
        1 for item in results
        if item["status"] == "missing"
    )

    return {
        "denial_code": code or None,
        "total_requirements": total,
        "identified_requirements": identified,
        "verified_requirements": verified,
        "unverified_requirements": unverified,
        "missing_requirements": missing,
        "identified_coverage_percent": round(
            identified / total * 100, 2
        ) if total else 0,
        "verified_coverage_percent": round(
            verified / total * 100, 2
        ) if total else 0,
        "requirements": results,
        "missing_evidence": [
            item["description"]
            for item in results
            if item["status"] != "verified_present"
        ],
        "review_required": True,
        "limitations": [
            "Provisional document classification is not reviewer verification.",
            "Reviewer confirmation of document type does not verify substantive claim matching.",
            "Substantive validation requires explicit reviewer confirmation of every required check.",
            "Document classification does not establish authenticity or completeness.",
            "Coverage does not establish payer-policy compliance or appeal readiness.",
        ],
    }

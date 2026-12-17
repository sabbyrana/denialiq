from decimal import Decimal, InvalidOperation


VERIFIED_STATUSES = {"reviewer_confirmed"}

FIELD_TO_CLAIM = {
    "claim_number": "claim_number",
    "payer_name": "payer_name",
    "payer": "payer_name",
    "billed_amount": "billed_amount",
    "denial_code": "denial_code",
    "denial_reason": "denial_reason",
    "patient_reference": "patient_reference",
}


def _normalize_value(field: str, value):
    if value is None:
        return None

    if field == "billed_amount":
        try:
            cleaned = str(value).replace(",", "").replace("$", "").strip()
            return str(Decimal(cleaned).normalize())
        except (InvalidOperation, ValueError):
            pass

    return str(value).strip().casefold()


def _is_verified(source: dict) -> bool:
    status = source.get("verification_status")
    page = source.get("source_page")
    source_text = source.get("source_text")

    return (
        status in VERIFIED_STATUSES
        and isinstance(page, int)
        and not isinstance(page, bool)
        and page > 0
        and isinstance(source_text, str)
        and bool(source_text.strip())
    )


def _required_evidence_for_denial(denial_code: str | None) -> list[str]:
    code = (denial_code or "").strip().upper()

    requirements = {
        "CO-197": [
            "Authorization record, including authorization number and applicable service details.",
            "Evidence matching authorization dates, provider, units and procedure codes to the claim.",
        ],
        "CO-50": [
            "Clinical documentation supporting the billed service.",
            "Applicable medical-necessity criteria and evidence addressing those criteria.",
        ],
        "CO-16": [
            "Complete remittance advice identifying the missing or incorrect information.",
            "Submitted claim details and supporting source documentation.",
        ],
        "CO-18": [
            "Previous claim submission records.",
            "Payer responses or remittance records for the earlier submission.",
        ],
    }

    return requirements.get(code, [
        "Complete remittance advice or equivalent payer denial documentation.",
        "Supporting source documentation relevant to the denial.",
    ])


def analyze_claim_evidence(claim_data: dict, documents: list[dict]) -> dict:
    """
    Analyze linked extraction records without relying on an LLM.

    A text_match means an extracted value matched its supplied source excerpt.
    It does not establish document authenticity or prove that the source itself
    is factually correct.
    """
    evidence_items = []
    field_groups = {}
    claim_mismatches = []

    for document in documents:
        extracted_data = document.get("extracted_data")
        field_evidence = document.get("field_evidence")

        if not isinstance(extracted_data, dict):
            continue

        if not isinstance(field_evidence, dict):
            field_evidence = {}

        for field, value in extracted_data.items():
            if value is None:
                continue

            source = field_evidence.get(field)
            if not isinstance(source, dict):
                source = {}

            is_verified = _is_verified(source)
            status = source.get("verification_status") or "unverified"

            item = {
                "field": field,
                "value": value,
                "extraction_id": document.get("extraction_id"),
                "document_id": document.get("document_id"),
                "original_filename": document.get("original_filename"),
                "source_page": source.get("source_page"),
                "source_text": source.get("source_text"),
                "verification_status": status,
                "is_verified": is_verified,
            }
            evidence_items.append(item)

            normalized = _normalize_value(field, value)
            groups = field_groups.setdefault(field, [])

            group = next(
                (entry for entry in groups if entry["normalized_value"] == normalized),
                None,
            )

            if group is None:
                group = {
                    "value": value,
                    "normalized_value": normalized,
                    "has_verified_evidence": False,
                    "documents": [],
                }
                groups.append(group)

            if is_verified:
                group["has_verified_evidence"] = True

            group["documents"].append({
                "extraction_id": document.get("extraction_id"),
                "document_id": document.get("document_id"),
                "original_filename": document.get("original_filename"),
                "source_page": source.get("source_page"),
                "verification_status": status,
                "is_verified": is_verified,
            })

            claim_field = FIELD_TO_CLAIM.get(field)
            claim_value = claim_data.get(claim_field) if claim_field else None

            if claim_value is not None:
                claim_normalized = _normalize_value(field, claim_value)

                if normalized != claim_normalized:
                    claim_mismatches.append({
                        "field": field,
                        "claim_record_value": claim_value,
                        "document_value": value,
                        "extraction_id": document.get("extraction_id"),
                        "document_id": document.get("document_id"),
                        "original_filename": document.get("original_filename"),
                        "source_page": source.get("source_page"),
                        "verification_status": status,
                        "is_verified": is_verified,
                    })

    conflicts = []
    unverified_discrepancies = []

    for field, groups in field_groups.items():
        if len(groups) <= 1:
            continue

        verified_groups = [
            group for group in groups
            if group["has_verified_evidence"]
        ]

        public_groups = [
            {
                "value": group["value"],
                "has_verified_evidence": group["has_verified_evidence"],
                "documents": group["documents"],
            }
            for group in groups
        ]

        if len(verified_groups) > 1:
            conflicts.append({
                "field": field,
                "values": public_groups,
            })
        else:
            unverified_discrepancies.append({
                "field": field,
                "values": public_groups,
            })

    missing_evidence = []

    if not documents:
        missing_evidence.append(
            "No documents are currently linked to this claim."
        )

    # The current extraction schema does not reliably classify document types
    # or establish that these specific records are present.
    missing_evidence.extend(
        _required_evidence_for_denial(claim_data.get("denial_code"))
    )

    if not evidence_items and documents:
        missing_evidence.append(
            "Linked documents contain no usable extracted field evidence."
        )

    return {
        "total_documents": len(documents),
        "total_evidence_items": len(evidence_items),
        "verified_evidence_items": sum(
            1 for item in evidence_items if item["is_verified"]
        ),
        "unverified_evidence_items": sum(
            1 for item in evidence_items if not item["is_verified"]
        ),
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "discrepancy_count": len(unverified_discrepancies),
        "unverified_discrepancies": unverified_discrepancies,
        "claim_record_mismatch_count": len(claim_mismatches),
        "claim_record_mismatches": claim_mismatches,
        "evidence": evidence_items,
        "missing_evidence": missing_evidence,
    }

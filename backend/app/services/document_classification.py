import re


DOCUMENT_RULES = {
    "authorization_record": [
        ["prior authorization", "preauthorization", "pre-certification",
         "precertification", "authorization number", "authorization request"],
        ["authorized procedure", "authorized service", "authorization period",
         "approved units", "authorization approval"],
        ["authorization status", "approved authorization",
         "authorization effective date", "authorization reference"],
    ],
    "clinical_documentation": [
        ["clinical notes", "medical records", "progress notes",
         "physician notes", "discharge summary"],
        ["history of present illness", "physical examination",
         "assessment and plan", "clinical findings", "diagnosis"],
        ["treatment plan", "laboratory results", "radiology report",
         "operative report", "medical necessity"],
    ],
    "remittance_advice": [
        ["explanation of benefits", "remittance advice",
         "electronic remittance advice", "835 remittance", "payment remittance"],
        ["claim adjustment reason code", "remark code", "adjustment reason",
         "denial code", "claim status"],
        ["amount billed", "amount paid", "patient responsibility",
         "claim adjustment", "payment information"],
    ],
    "claim_submission": [
        ["professional claim", "institutional claim", "cms-1500",
         "ub-04", "837 claim"],
        ["place of service", "date of service", "procedure code",
         "diagnosis code", "billing provider"],
        ["total charge", "billed amount", "rendering provider",
         "service units", "claim information"],
    ],
    "prior_claim_record": [
        ["previous claim", "prior claim", "original claim",
         "original submission", "resubmitted claim"],
        ["original reference number", "previous claim number",
         "original claim date", "corrected claim"],
        ["claim submission history", "submission date",
         "resubmission", "replacement claim"],
    ],
    "payer_policy": [
        ["medical policy", "coverage policy", "clinical policy",
         "payer policy", "coverage guidelines"],
        ["medical necessity criteria", "coverage criteria",
         "policy effective date", "policy number", "clinical criteria"],
    ],
}


def _normalize_text(value):
    return re.sub(r"\s+", " ", value.casefold()).strip()


def classify_document(document_text, pages=None):
    """Classify document content using deterministic text indicators."""
    if not isinstance(document_text, str) or not document_text.strip():
        return {
            "document_type": None,
            "status": "unclassified",
            "confidence": "low",
            "supporting_pages": [],
            "supporting_indicators": [],
            "candidate_types": [],
            "limitations": ["No readable document text was supplied."],
        }

    normalized = _normalize_text(document_text)
    page_lookup = {}

    if isinstance(pages, list):
        for page in pages:
            if not isinstance(page, dict):
                continue

            number = page.get("page")
            page_text = page.get("text")

            if (
                isinstance(number, int)
                and not isinstance(number, bool)
                and number > 0
                and isinstance(page_text, str)
            ):
                page_lookup[number] = _normalize_text(page_text)

    results = []

    for document_type, groups in DOCUMENT_RULES.items():
        matched_groups = []
        indicators = []
        supporting_pages = set()

        for group in groups:
            group_matches = [
                indicator for indicator in group
                if indicator in normalized
            ]

            if group_matches:
                matched_groups.append(group_matches)

                for indicator in group_matches:
                    indicators.append(indicator)

                    for page_number, page_text in page_lookup.items():
                        if indicator in page_text:
                            supporting_pages.add(page_number)

        score = len(matched_groups)

        if score:
            results.append({
                "document_type": document_type,
                "score": score,
                "supporting_indicators": indicators,
                "supporting_pages": sorted(supporting_pages),
            })

    results.sort(key=lambda item: item["score"], reverse=True)

    if not results:
        return {
            "document_type": None,
            "status": "unclassified",
            "confidence": "low",
            "supporting_pages": [],
            "supporting_indicators": [],
            "candidate_types": [],
            "limitations": [
                "No recognized document classification indicators were found.",
                "Filename alone is not used to classify documents.",
            ],
        }

    best = results[0]
    second_score = results[1]["score"] if len(results) > 1 else 0

    candidates = [
        {
            "document_type": item["document_type"],
            "score": item["score"],
        }
        for item in results
    ]

    if best["score"] < 2 or best["score"] == second_score:
        return {
            "document_type": None,
            "status": "uncertain",
            "confidence": "low",
            "supporting_pages": best["supporting_pages"],
            "supporting_indicators": best["supporting_indicators"],
            "candidate_types": candidates,
            "limitations": [
                "Document classification is ambiguous or insufficiently supported.",
                "Human confirmation is required.",
            ],
        }

    return {
        "document_type": best["document_type"],
        "status": "provisional",
        "confidence": "high" if best["score"] >= 3 else "medium",
        "supporting_pages": best["supporting_pages"],
        "supporting_indicators": best["supporting_indicators"],
        "candidate_types": candidates,
        "limitations": [
            "Automated content classification is provisional.",
            "Classification does not establish authenticity or validity.",
            "Human confirmation is required before treating evidence as verified.",
        ],
    }

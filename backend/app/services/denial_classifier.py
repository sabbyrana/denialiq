
DENIAL_RULES = {
    "CO-197": {
        "category": "authorization",
        "title": "Authorization-related denial",
        "description": "Precertification, authorization, or notification was absent or insufficient.",
        "priority": "high",
        "next_action": "Verify authorization records against the denied claim."
    },
    "CO-50": {
        "category": "medical_necessity",
        "title": "Medical necessity denial",
        "description": "The payer indicates that the service was not considered medically necessary.",
        "priority": "high",
        "next_action": "Review clinical documentation and applicable payer policy."
    },
    "CO-16": {
        "category": "claim_information",
        "title": "Missing or incomplete claim information",
        "description": "Required claim information is missing or incorrect.",
        "priority": "medium",
        "next_action": "Identify and validate the missing or incorrect claim information."
    },
    "CO-18": {
        "category": "duplicate_claim",
        "title": "Duplicate claim denial",
        "description": "The payer identifies the claim as a duplicate.",
        "priority": "medium",
        "next_action": "Check previous submissions and payment records."
    }
}


def classify_denial(denial_code: str | None, denial_reason: str | None = None):
    code = (denial_code or "").strip().upper()

    rule = DENIAL_RULES.get(code)

    if not rule:
        return {
            "denial_code": code or None,
            "category": "unknown",
            "title": "Unclassified denial",
            "description": denial_reason or "No recognized denial code or reason.",
            "priority": "review_required",
            "next_action": "Request human review and investigate the denial."
        }

    return {
        "denial_code": code,
        **rule
    }

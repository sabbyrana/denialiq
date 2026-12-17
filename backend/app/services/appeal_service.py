def _format_confirmed_fact(fact):
    """Format extracted fact dictionaries without implying stronger verification."""
    if not isinstance(fact, dict):
        return f"- {fact}"

    field = (
        fact.get("field")
        or fact.get("field_name")
        or fact.get("name")
        or "Evidence item"
    )
    value = fact.get("value")
    value_text = str(value) if value is not None else "Value not supplied"

    line = f"- {field}: {value_text}"

    source_page = fact.get("source_page")
    if source_page is not None:
        line += f" (source page: {source_page})"

    verification = (
        fact.get("verification_status")
        or fact.get("status")
    )
    if verification:
        line += f" [verification: {verification}]"

    return line


def generate_appeal_draft(claim, resolution, investigation):
    result = investigation.result or {}
    plan = resolution.plan or {}

    confirmed_facts = result.get("confirmed_facts", [])
    missing_evidence = result.get("missing_evidence", [])

    if not isinstance(confirmed_facts, list):
        confirmed_facts = []

    if not isinstance(missing_evidence, list):
        missing_evidence = []

    facts_text = "\\n".join(
        _format_confirmed_fact(fact) for fact in confirmed_facts
    ) or "- No independently verified supporting facts supplied."

    missing_text = "\\n".join(
        f"- {item}" for item in missing_evidence
    ) or "- Evidence completeness requires human verification."

    actions = plan.get("corrective_actions", [])
    if not isinstance(actions, list):
        actions = []

    actions_text = "\\n".join(
        f"- {action}" for action in actions
    ) or "- No corrective actions recorded."

    return f"""
APPEAL LETTER ? WORKING DRAFT
Status: NOT APPROVED FOR SUBMISSION

Date: [INSERT DATE]
To: [PAYER APPEALS DEPARTMENT]
Payer: {claim.payer_name}

RE: Appeal of Claim Denial

Claim Number: {claim.claim_number}
Denial Code: {claim.denial_code or "Not provided"}
Billed Amount: ${claim.billed_amount:,.2f}

Dear Appeals Reviewer,

We request a review of the denial associated with the claim
identified above.

DENIAL INFORMATION

Reported denial reason:
{claim.denial_reason or "Not provided"}

CONFIRMED INFORMATION PROVIDED FOR THIS REVIEW

{facts_text}

SUPPORTING EVIDENCE REQUIRED

{missing_text}

CORRECTIVE ACTIONS IDENTIFIED

{actions_text}

APPEAL ARGUMENT

[HUMAN REVIEWER: Insert the evidence-supported appeal argument.
Cite applicable payer policy and supporting documentation.
Do not assert authorization, medical necessity, or compliance
unless the source evidence establishes those facts.]

REQUESTED RESOLUTION

[HUMAN REVIEWER: Specify the requested correction or
reconsideration based on verified evidence.]

ATTACHMENTS

[LIST VERIFIED SUPPORTING DOCUMENTS AND THEIR REFERENCES]

Sincerely,

[AUTHORIZED REPRESENTATIVE]
[ORGANIZATION]
[CONTACT INFORMATION]

IMPORTANT:
This is an automatically assembled working template.
It has not verified payer policy, filing deadlines, or clinical
evidence. Human review and approval are mandatory.
""".strip()

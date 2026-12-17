from datetime import date


def _format_confirmed_fact(fact):
    """Format a fact with its original document provenance and verification state."""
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

    lines = [f"- {field}: {value_text}"]

    source = fact.get("source")
    if not isinstance(source, dict):
        source = {}

    filename = source.get("filename") or fact.get("filename")
    document_id = source.get("document_id") or fact.get("document_id")
    extraction_id = source.get("extraction_id") or fact.get("extraction_id")
    page = (
        source.get("page")
        or fact.get("source_page")
        or fact.get("page")
    )

    references = []
    if filename:
        references.append(f"document: {filename}")
    if document_id:
        references.append(f"document ID: {document_id}")
    if extraction_id:
        references.append(f"extraction ID: {extraction_id}")
    if page is not None:
        references.append(f"source page: {page}")

    if references:
        lines.append("  Source: " + "; ".join(references))

    verification = (
        fact.get("verification_status")
        or fact.get("status")
        or "not independently verified"
    )
    lines.append(f"  Verification: {verification}")

    source_text = source.get("source_text")
    if isinstance(source_text, str) and source_text.strip():
        lines.append(f"  Extracted source text: {source_text.strip()}")

    return "\n".join(lines)


def _format_policy_references(plan):
    """Include traceable policy references only when research says matched."""
    research = plan.get("payer_policy_research")

    if not isinstance(research, dict):
        return (
            "No matched payer-policy reference is attached to this resolution. "
            "A reviewer must independently obtain and verify the applicable policy."
        )

    if research.get("status") != "matched":
        return (
            f"Policy research status: {research.get('status', 'unknown')}. "
            "No policy-based appeal argument has been generated."
        )

    matches = research.get("matches")
    if not isinstance(matches, list) or not matches:
        return "Policy status was marked matched, but no policy references were supplied."

    lines = []
    for policy in matches[:10]:
        if not isinstance(policy, dict):
            continue

        lines.append(
            "\n".join([
                f"- Policy: {policy.get('title') or 'Title not supplied'}",
                f"  Payer: {policy.get('payer_name') or 'Not supplied'}",
                f"  Policy ID: {policy.get('policy_id') or 'Not supplied'}",
                f"  Version: {policy.get('version') or 'Not supplied'}",
                f"  Effective date: {policy.get('effective_date') or 'Not supplied'}",
                f"  Expiration date: {policy.get('expiration_date') or 'Not supplied'}",
                f"  Source: {policy.get('source_name') or 'Not supplied'}",
                f"  URL: {policy.get('source_url') or 'Not supplied'}",
            ])
        )

    return "\n\n".join(lines) or "No usable policy references supplied."


def generate_appeal_draft(claim, resolution, investigation):
    result = investigation.result or {}
    plan = resolution.plan or {}

    confirmed_facts = result.get("confirmed_facts", [])
    missing_evidence = result.get("missing_evidence", [])

    if not isinstance(confirmed_facts, list):
        confirmed_facts = []

    if not isinstance(missing_evidence, list):
        missing_evidence = []

    facts_text = "\n\n".join(
        _format_confirmed_fact(fact) for fact in confirmed_facts
    ) or "- No independently verified supporting facts supplied."

    missing_text = "\n".join(
        f"- {item}" for item in missing_evidence
    ) or "- Evidence completeness requires human verification."

    actions = plan.get("corrective_actions", [])
    if not isinstance(actions, list):
        actions = []

    actions_text = "\n".join(
        f"- {action}" for action in actions
    ) or "- No corrective actions recorded."

    policy_text = _format_policy_references(plan)

    try:
        billed_amount = f"${float(claim.billed_amount):,.2f}"
    except (TypeError, ValueError):
        billed_amount = "Not supplied"

    return f"""
APPEAL LETTER ? WORKING DRAFT
Status: NOT APPROVED FOR SUBMISSION
Generated: {date.today().isoformat()}

Date: [INSERT DATE]
To: [PAYER APPEALS DEPARTMENT]
Payer: {claim.payer_name}

RE: Appeal of Claim Denial

Claim Number: {claim.claim_number}
Denial Code: {claim.denial_code or "Not provided"}
Billed Amount: {billed_amount}

Dear Appeals Reviewer,

We request a review of the denial associated with the claim identified above.

DENIAL INFORMATION

Reported denial reason:
{claim.denial_reason or "Not provided"}

EVIDENCE-LINKED FACTS

The following information was extracted from linked source documents.
Verification labels and source references are retained below. The
reviewer must inspect the original documents before relying on any fact.

{facts_text}

MISSING OR UNVERIFIED EVIDENCE

{missing_text}

CORRECTIVE ACTIONS IDENTIFIED

{actions_text}

PAYER POLICY REFERENCES

{policy_text}

APPEAL ARGUMENT — HUMAN REVIEW REQUIRED

[Insert an argument supported by the original documents and applicable
payer policy. Cite the evidence references above. Do not state that
authorization, medical necessity, eligibility, or coverage is established
unless the source material and reviewer verification support that conclusion.]

REQUESTED RESOLUTION — HUMAN REVIEW REQUIRED

[Specify the requested correction or reconsideration based on verified facts.]

ATTACHMENTS

[List the actual supporting documents and confirm each attachment is complete.]

Sincerely,

[AUTHORIZED REPRESENTATIVE]
[ORGANIZATION]
[CONTACT INFORMATION]

REVIEW SAFEGUARDS

This is an automatically assembled working draft, not an approved appeal.
Extracted facts may contain errors. Policy references require independent
source and applicability verification. Filing deadlines must be checked
by an authorized reviewer. Human review and approval are mandatory.
No appeal has been submitted by generating this document.
""".strip()

import json
import re
from decimal import Decimal, InvalidOperation

from app.services.gemini_service import generate_text, GEMINI_MODEL


REQUIRED_FIELDS = [
    "claim_number",
    "payer_name",
    "billed_amount",
    "denial_code",
    "denial_reason",
    "patient_reference",
]


def _parse_json_response(response: str) -> dict:
    response = response.strip()

    if response.startswith("```"):
        response = response.split("\n", 1)[-1]
        response = response.rsplit("```", 1)[0].strip()

    try:
        data = json.loads(response)
    except json.JSONDecodeError as exc:
        raise ValueError("AI returned invalid extraction JSON.") from exc

    if not isinstance(data, dict):
        raise ValueError("AI returned an invalid extraction structure.")

    return data


def _normalize_value(field: str, value):
    if value is None:
        return None

    if field == "billed_amount":
        try:
            amount = float(value)
            return amount if amount >= 0 else None
        except (ValueError, TypeError):
            return None

    if isinstance(value, str):
        return value.strip() or None

    return None


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def _verify_source_text(source_text: str, page_text: str) -> bool:
    if not source_text or not page_text:
        return False
    source = _normalize_text(source_text)
    page = _normalize_text(page_text)
    return bool(source) and source in page


def _value_matches_source(field: str, value, source_text: str) -> bool:
    if value is None or not source_text:
        return False

    if field == "billed_amount":
        try:
            expected = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            return False

        pattern = r"(?<![\w.])-?\$?\s*\d[\d,]*(?:\.\d+)?"

        for match in re.findall(pattern, source_text):
            try:
                candidate = Decimal(
                    match.replace("$", "").replace(",", "").strip()
                )
                if candidate == expected:
                    return True
            except InvalidOperation:
                continue
        return False

    normalized_value = _normalize_text(str(value))
    normalized_source = _normalize_text(source_text)
    return bool(normalized_value) and normalized_value in normalized_source


def extract_claim_fields_from_pages(pages: list[dict]) -> dict:
    if not pages:
        raise ValueError("No readable PDF pages were supplied.")

    valid_pages = []

    for page in pages:
        if not isinstance(page, dict):
            continue

        page_number = page.get("page")
        page_text = page.get("text")

        if (
            isinstance(page_number, int)
            and page_number > 0
            and isinstance(page_text, str)
            and page_text.strip()
        ):
            valid_pages.append({
                "page": page_number,
                "text": page_text,
            })

    if not valid_pages:
        raise ValueError("No readable PDF page text was found. OCR is required.")

    document_text = "\n\n".join(
        f"--- Page {page['page']} ---\n{page['text']}"
        for page in valid_pages
    )

    prompt = f"""
You are a healthcare insurance claim data extraction assistant.

Extract information only from the supplied document pages.

DOCUMENT:
{document_text[:30000]}

Return ONLY valid JSON in this exact structure:

{{
  "fields": {{
    "claim_number": {{"value": null, "source_page": null, "source_text": null}},
    "payer_name": {{"value": null, "source_page": null, "source_text": null}},
    "billed_amount": {{"value": null, "source_page": null, "source_text": null}},
    "denial_code": {{"value": null, "source_page": null, "source_text": null}},
    "denial_reason": {{"value": null, "source_page": null, "source_text": null}},
    "patient_reference": {{"value": null, "source_page": null, "source_text": null}}
  }}
}}

Rules:
- Extract only values explicitly present in the supplied pages.
- Use null for missing or unclear values.
- billed_amount must be a number.
- Never confuse billed amount with paid amount or patient responsibility.
- source_page must be the actual supplied page number.
- source_text must be a short exact supporting excerpt copied from that page.
- If a value cannot be supported by a source excerpt, use null for its source page and source text.
- Do not invent identifiers, amounts, or payer details.
- Return JSON only, without Markdown fences.
"""

    data = _parse_json_response(generate_text(prompt))

    fields = data.get("fields")

    if not isinstance(fields, dict):
        raise ValueError("AI returned an invalid fields structure.")

    page_lookup = {
        page["page"]: page["text"]
        for page in valid_pages
    }

    extracted_data = {}
    field_evidence = {}
    missing_fields = []
    unverified_fields = []

    for field in REQUIRED_FIELDS:
        item = fields.get(field)

        if not isinstance(item, dict):
            item = {}

        value = _normalize_value(field, item.get("value"))
        source_page = item.get("source_page")
        source_text = item.get("source_text")

        verified = (
            value is not None
            and isinstance(source_page, int)
            and not isinstance(source_page, bool)
            and isinstance(source_text, str)
            and _verify_source_text(
                source_text,
                page_lookup.get(source_page, ""),
            )
            and _value_matches_source(
                field,
                value,
                source_text,
            )
        )

        extracted_data[field] = value

        field_evidence[field] = {
            "source_page": source_page if verified else None,
            "source_text": source_text if verified else None,
            "verification_status": (
                "text_match" if verified
                else "unverified"
            ),
        }

        if value is None:
            missing_fields.append(field)
        elif not verified:
            unverified_fields.append(field)

    return {
        "extracted_data": extracted_data,
        "field_evidence": field_evidence,
        "missing_fields": missing_fields,
        "unverified_fields": unverified_fields,
        "status": "review_required",
        "model_name": GEMINI_MODEL,
        "human_review_required": True,
    }


def extract_claim_fields(document_text: str) -> dict:
    if not document_text.strip():
        raise ValueError(
            "No readable text was found in this PDF. OCR is required."
        )

    return extract_claim_fields_from_pages([
        {
            "page": 1,
            "text": document_text[:30000],
        }
    ])

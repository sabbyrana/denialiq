import json
from pathlib import Path

POLICY_FILE = Path(__file__).resolve().parents[1] / "knowledge" / "policies.json"

def search_payer_policy(payer_name: str | None, denial_code: str | None) -> dict:
    """Search only policies explicitly supplied to the local knowledge base.

    This function intentionally does not claim to browse payer websites.
    """
    if not POLICY_FILE.exists():
        return {
            "status": "not_configured",
            "matches": [],
            "message": "No local payer-policy knowledge base is configured.",
        }

    try:
        records = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "status": "invalid_knowledge_base",
            "matches": [],
            "message": "The local payer-policy knowledge base could not be read.",
        }

    if not isinstance(records, list):
        return {
            "status": "invalid_knowledge_base",
            "matches": [],
            "message": "The policy knowledge base must contain a JSON array.",
        }

    payer = (payer_name or "").strip().casefold()
    code = (denial_code or "").strip().upper()
    matches = []

    for item in records:
        if not isinstance(item, dict):
            continue
        item_payer = str(item.get("payer_name", "")).strip().casefold()
        codes = item.get("denial_codes", [])
        if not isinstance(codes, list):
            codes = []
        code_match = not code or code in [str(x).strip().upper() for x in codes]
        payer_match = bool(payer) and item_payer == payer
        if payer_match and code_match:
            matches.append({
                "payer_name": item.get("payer_name"),
                "policy_id": item.get("policy_id"),
                "title": item.get("title"),
                "effective_date": item.get("effective_date"),
                "source_url": item.get("source_url"),
                "source_name": item.get("source_name"),
                "denial_codes": codes,
                "policy_text": item.get("policy_text"),
            })

    return {
        "status": "matched" if matches else "no_match",
        "matches": matches[:10],
        "message": (
            "Matched locally supplied policy records; verify source currency and applicability."
            if matches else
            "No matching payer policy was found in the local knowledge base."
        ),
    }

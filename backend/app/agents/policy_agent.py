import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

POLICY_FILE = Path(__file__).resolve().parents[1] / "knowledge" / "policies.json"

_REQUIRED_FIELDS = (
    "payer_name",
    "policy_id",
    "title",
    "effective_date",
    "source_name",
    "source_url",
    "denial_codes",
    "policy_text",
)


def _parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _validate_record(record):
    if not isinstance(record, dict):
        return "Policy record must be an object."

    for field in _REQUIRED_FIELDS:
        value = record.get(field)
        if value is None or value == "":
            return f"Required field is missing: {field}."

    for field in ("payer_name", "policy_id", "title", "source_name", "policy_text"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            return f"Field must be a non-empty string: {field}."

    effective = _parse_date(record.get("effective_date"))
    if effective is None:
        return "effective_date must be a valid ISO date (YYYY-MM-DD)."

    expiration_value = record.get("expiration_date", record.get("end_date"))
    if expiration_value not in (None, ""):
        expiration = _parse_date(expiration_value)
        if expiration is None:
            return "expiration_date must be a valid ISO date (YYYY-MM-DD)."
        if expiration < effective:
            return "expiration_date cannot be earlier than effective_date."

    codes = record.get("denial_codes")
    if (
        not isinstance(codes, list)
        or not codes
        or any(not isinstance(code, str) or not code.strip() for code in codes)
    ):
        return "denial_codes must be a non-empty list of non-empty strings."

    source_url = record.get("source_url")
    if not isinstance(source_url, str):
        return "source_url must be an HTTPS URL."

    parsed_url = urlparse(source_url.strip())
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        return "source_url must be an HTTPS URL."

    version = record.get("version")
    if version is not None and (
        not isinstance(version, (str, int, float)) or isinstance(version, bool)
    ):
        return "version must be a string or number."

    return None


def _public_record(record):
    return {
        "payer_name": record["payer_name"],
        "policy_id": record["policy_id"],
        "title": record["title"],
        "version": record.get("version"),
        "effective_date": record["effective_date"],
        "expiration_date": record.get("expiration_date", record.get("end_date")),
        "source_name": record["source_name"],
        "source_url": record["source_url"],
        "denial_codes": record["denial_codes"],
        "policy_text": record["policy_text"],
    }


def _result(status, matches=None, message="", **extra):
    result = {
        "status": status,
        "matches": matches or [],
        "message": message,
    }
    result.update(extra)
    return result


def search_payer_policy(
    payer_name: str | None,
    denial_code: str | None,
    *,
    policy_id: str | None = None,
    query: str | None = None,
    as_of: date | None = None,
) -> dict:
    """Search locally supplied, validated payer policies.

    This function does not browse payer websites or establish coverage.
    Only records effective on the requested date can produce a matched result.
    """
    if not POLICY_FILE.exists():
        return _result(
            "not_configured",
            message="No local payer-policy knowledge base is configured.",
        )

    try:
        records = json.loads(POLICY_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return _result(
            "invalid_knowledge_base",
            message="The local payer-policy knowledge base could not be read.",
        )

    if not isinstance(records, list):
        return _result(
            "invalid_knowledge_base",
            message="The policy knowledge base must contain a JSON array.",
        )

    # Reject the entire knowledge base if any record is malformed.
    # This prevents a partial result from being mistaken for a complete search.
    validation_errors = []
    for index, record in enumerate(records):
        error = _validate_record(record)
        if error:
            validation_errors.append({"record_index": index, "error": error})

    if validation_errors:
        return _result(
            "invalid_knowledge_base",
            message="One or more policy records failed validation.",
            validation_errors=validation_errors,
        )

    if not records:
        return _result(
            "no_match",
            message="The local payer-policy knowledge base contains no policy records.",
        )

    target_date = as_of or date.today()
    payer = (payer_name or "").strip().casefold()
    code = (denial_code or "").strip().upper()
    wanted_id = (policy_id or "").strip().casefold()
    search_text = (query or "").strip().casefold()

    candidates = []

    for record in records:
        if payer and record["payer_name"].strip().casefold() != payer:
            continue

        if wanted_id and record["policy_id"].strip().casefold() != wanted_id:
            continue

        record_codes = [item.strip().upper() for item in record["denial_codes"]]
        if code and code not in record_codes:
            continue

        if search_text:
            searchable = " ".join(
                str(record.get(field, ""))
                for field in ("title", "policy_id", "policy_text", "source_name")
            ).casefold()
            if search_text not in searchable:
                continue

        candidates.append(record)

    if not candidates:
        return _result(
            "no_match",
            message="No policy matched the supplied payer, code, ID, or search text.",
        )

    active = []
    future = []
    expired = []

    for record in candidates:
        effective = _parse_date(record["effective_date"])
        expiration = _parse_date(
            record.get("expiration_date", record.get("end_date"))
        )

        if effective > target_date:
            future.append(record)
        elif expiration is not None and expiration < target_date:
            expired.append(record)
        else:
            active.append(record)

    if active:
        # Multiple active versions of the same policy ID are ambiguous.
        by_policy_id = {}
        for record in active:
            key = (
                record["payer_name"].strip().casefold(),
                record["policy_id"].strip().casefold(),
            )
            by_policy_id.setdefault(key, []).append(record)

        ambiguous_groups = {
            key: group for key, group in by_policy_id.items() if len(group) > 1
        }

        if ambiguous_groups:
            ambiguous_records = [
                _public_record(record)
                for group in ambiguous_groups.values()
                for record in group
            ]
            return _result(
                "ambiguous",
                matches=ambiguous_records[:10],
                message=(
                    "Multiple versions of the same policy are effective on the "
                    "requested date. Human verification is required."
                ),
            )

        return _result(
            "matched",
            matches=[_public_record(record) for record in active[:10]],
            message=(
                "Matched locally supplied policy records. Verify source currency, "
                "version and applicability before relying on them."
            ),
            as_of=target_date.isoformat(),
        )

    if future and not expired:
        return _result(
            "not_yet_effective",
            matches=[_public_record(record) for record in future[:10]],
            message="Matching policy records exist, but their effective dates are in the future.",
            as_of=target_date.isoformat(),
        )

    if expired and not future:
        return _result(
            "expired",
            matches=[_public_record(record) for record in expired[:10]],
            message="Matching policy records have expired and cannot be treated as current.",
            as_of=target_date.isoformat(),
        )

    return _result(
        "no_match",
        message="No applicable policy version was found for the requested date.",
        as_of=target_date.isoformat(),
    )
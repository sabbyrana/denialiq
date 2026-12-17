from pathlib import Path
import re
import sys

model_path = Path("app/models/claim_audit.py")
routes_path = Path("app/api/routes/claims.py")

model = model_path.read_text(encoding="utf-8")
routes = routes_path.read_text(encoding="utf-8")

# 1. Add the reason field to ClaimAuditEvent only.
if "class ClaimAuditEvent" not in model:
    raise SystemExit("Cannot find ClaimAuditEvent. No changes applied.")

if "reason: Mapped[str | None]" not in model and "reason: Mapped[str | None]" not in model:
    marker = '    actor_type: Mapped[str] = mapped_column(String(30), default="system")'
    if marker not in model:
        raise SystemExit("Could not safely locate ClaimAuditEvent.actor_type.")
    model = model.replace(
        marker,
        marker + '\n    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)',
        1
    )

# 2. Make the audit helper accept and save a reason.
if "def _audit(" not in routes:
    raise SystemExit("Cannot find _audit helper. No changes applied.")

audit_pattern = re.compile(
    r'def _audit\(db,\s*claim_id,\s*event_type,\s*changed_fields\):'
)
if audit_pattern.search(routes):
    routes = audit_pattern.sub(
        'def _audit(db, claim_id, event_type, changed_fields, reason=None):',
        routes,
        count=1
    )

# Add reason to the ClaimAuditEvent constructor in _audit.
audit_start = routes.find("def _audit(")
if audit_start < 0:
    raise SystemExit("Audit helper signature could not be updated.")

audit_end = routes.find("\ndef ", audit_start + 5)
if audit_end < 0:
    audit_end = len(routes)

audit_block = routes[audit_start:audit_end]

if "reason=reason" not in audit_block:
    constructor_pattern = re.compile(
        r'(ClaimAuditEvent\([\s\S]*?changed_fields\s*=\s*changed_fields,?)([\s\S]*?\))'
    )
    if constructor_pattern.search(audit_block):
        audit_block = constructor_pattern.sub(
            lambda m: m.group(1) + '\n        reason=reason,' + m.group(2),
            audit_block,
            count=1
        )
    else:
        raise SystemExit(
            "Could not safely locate ClaimAuditEvent constructor inside _audit. "
            "No files written."
        )

routes = routes[:audit_start] + audit_block + routes[audit_end:]

# 3. Pass status-change reason into the audit record.
status_audit = '_audit(db, claim.id, "status_changed", ["status"])'
if status_audit in routes:
    routes = routes.replace(
        status_audit,
        '_audit(db, claim.id, "status_changed", ["status"], reason=payload.reason)',
        1
    )

# 4. Pass archive reason into the archive audit record.
archive_audit = '_audit(db, claim.id, "archived", ["archived_at"])'
if archive_audit in routes:
    routes = routes.replace(
        archive_audit,
        '_audit(db, claim.id, "archived", ["archived_at"], reason=payload.reason)',
        1
    )

# Do not silently write if the expected audit call sites were not found.
if 'reason=payload.reason' not in routes:
    raise SystemExit("Expected status/archive audit call sites were not found.")

model_path.write_text(model, encoding="utf-8")
routes_path.write_text(routes, encoding="utf-8")

print("Updated ClaimAuditEvent and audit helper.")
print("Review archive/status audit call sites before migrating.")

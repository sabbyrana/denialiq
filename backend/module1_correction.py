from pathlib import Path

model_path = Path("app/models/claim_audit.py")
routes_path = Path("app/api/routes/claims.py")

model = model_path.read_text(encoding="utf-8")
routes = routes_path.read_text(encoding="utf-8")

# Fix 1: Add reason to ClaimAuditEvent.
audit_class = model.find("class ClaimAuditEvent")
if audit_class < 0:
    raise SystemExit("ClaimAuditEvent class not found.")

audit_section = model[audit_class:]

if "reason:" not in audit_section:
    marker = '    actor_type: Mapped[str] = mapped_column(String(30), default="system")'
    position = model.find(marker, audit_class)

    if position < 0:
        raise SystemExit("Could not find ClaimAuditEvent.actor_type.")

    end = position + len(marker)
    model = (
        model[:end]
        + '\n    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)'
        + model[end:]
    )

# Fix 2: Make _audit accept an optional reason.
old_signature = (
    "def _audit(db: Session, claim_id: int, event_type: str, changed_fields: list[str]) -> None:"
)
new_signature = (
    "def _audit(db: Session, claim_id: int, event_type: str, "
    "changed_fields: list[str], reason: str | None = None) -> None:"
)

if old_signature in routes:
    routes = routes.replace(old_signature, new_signature, 1)
elif new_signature not in routes:
    raise SystemExit("Unexpected _audit signature. Stopping safely.")

if "reason=reason" not in routes:
    raise SystemExit("Audit event constructor is missing reason assignment.")

# Fix 3: Ensure status changes store their reason.
routes = routes.replace(
    '_audit(db, claim.id, "status_changed", ["status"])',
    '_audit(db, claim.id, "status_changed", ["status"], reason=payload.reason)',
    1
)

# Fix 4: Ensure audit history includes its reason.
old_history = '"actor_type": row.actor_type, "created_at": row.created_at,'
new_history = (
    '"actor_type": row.actor_type, "created_at": row.created_at, '
    '"reason": row.reason,'
)

if old_history in routes:
    routes = routes.replace(old_history, new_history, 1)

# Write only after all checks have passed.
model_path.write_text(model, encoding="utf-8")
routes_path.write_text(routes, encoding="utf-8")

print("Correction applied.")

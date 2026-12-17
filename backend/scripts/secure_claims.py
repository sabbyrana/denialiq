from pathlib import Path
from datetime import datetime

path = Path("app/api/routes/claims.py")
source = path.read_text(encoding="utf-8-sig")

# Verify expected source before making changes.
assert "def _get_claim(db: Session, claim_number: str, include_archived: bool = False)" in source
assert "claim = Claim(**payload.model_dump())" in source
assert "query = db.query(Claim)" in source

# Preserve the current source.
backup = path.with_name(
    f"claims.py.before-tenant-{datetime.now().strftime('%Y%m%d-%H%M%S')}.bak"
)
backup.write_text(source, encoding="utf-8")

# Add authentication imports.
source = source.replace(
    "from app.database.connection import get_db",
    "from app.database.connection import get_db\n"
    "from app.core.security import get_current_user\n"
    "from app.models.user import User",
    1,
)

# Make every claim lookup organization-specific.
source = source.replace(
    "def _get_claim(db: Session, claim_number: str, include_archived: bool = False) -> Claim:\n"
    "    q = db.query(Claim).filter(Claim.claim_number == claim_number)",
    "def _get_claim(db: Session, claim_number: str, organization_id: str, include_archived: bool = False) -> Claim:\n"
    "    q = db.query(Claim).filter(\n"
    "        Claim.claim_number == claim_number,\n"
    "        Claim.organization_id == organization_id,\n"
    "    )",
    1,
)

# Add the authenticated user dependency to every endpoint using the DB.
dependency_line = "    db: Session = Depends(get_db)"
count = source.count(dependency_line)
assert count == 12, f"Expected 12 database-backed endpoints; found {count}"

source = source.replace(
    dependency_line,
    "    current_user: User = Depends(get_current_user),\n" + dependency_line,
)

# Scope the claim list to the authenticated organization.
source = source.replace(
    "    query = db.query(Claim)\n",
    "    query = db.query(Claim).filter(\n"
    "        Claim.organization_id == current_user.organization_id\n"
    "    )\n",
    1,
)

# Do not allow a caller to request another organization's claims.
source = source.replace(
    "    if organization_id:\n"
    "        query = query.filter(Claim.organization_id == organization_id)",
    "    if organization_id and organization_id != current_user.organization_id:\n"
    "        raise HTTPException(status_code=403, detail='Organization access denied.')",
    1,
)

# Scope duplicate checking and assign ownership on the server.
source = source.replace(
    "    if db.query(Claim).filter(Claim.claim_number == payload.claim_number).first():",
    "    if db.query(Claim).filter(\n"
    "        Claim.claim_number == payload.claim_number,\n"
    "        Claim.organization_id == current_user.organization_id,\n"
    "    ).first():",
    1,
)

source = source.replace(
    "    claim = Claim(**payload.model_dump())",
    "    claim_data = payload.model_dump(exclude={'organization_id', 'status'})\n"
    "    claim_data['organization_id'] = current_user.organization_id\n"
    "    claim_data['status'] = 'new'\n"
    "    claim = Claim(**claim_data)",
    1,
)

# Pass the authenticated organization into every claim lookup.
import re
source, lookup_count = re.subn(
    r"(?<!def )_get_claim\(db, claim_number",
    "_get_claim(db, claim_number, current_user.organization_id",
    source,
)
assert lookup_count == 10, f"Expected 10 scoped claim lookups; found {lookup_count}"

# Confirm all expected transformations before saving.
assert "from app.core.security import get_current_user" in source
assert "Claim.organization_id == current_user.organization_id" in source
assert "claim_data['organization_id'] = current_user.organization_id" in source
assert "current_user: User = Depends(get_current_user)" in source

path.write_text(source, encoding="utf-8")
print("TENANT PATCH APPLIED")
print("Backup:", backup)
print("Authenticated endpoints:", count)
print("Organization-scoped claim lookups:", lookup_count)
print("New claims receive server-controlled organization and status.")

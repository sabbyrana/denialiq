from pathlib import Path
from datetime import datetime
import shutil

root = Path.cwd()
api_path = root / "app/api/routes/evidence_validations.py"
panel_path = root.parent / "frontend/src/app/claims/EvidenceReviewPanel.tsx"
form_path = root.parent / "frontend/src/app/claims/EvidenceValidationForm.tsx"
page_path = root.parent / "frontend/src/app/claims/page.tsx"

paths = [api_path, panel_path, form_path, page_path]
for path in paths:
    if not path.is_file():
        raise SystemExit(f"Missing required file: {path}")

api = api_path.read_text(encoding="utf-8")
panel = panel_path.read_text(encoding="utf-8")
form = form_path.read_text(encoding="utf-8")
page = page_path.read_text(encoding="utf-8")

import_line = "from app.models.evidence_validation import EvidenceValidation\n"
if "run_and_save_investigation" not in api:
    if api.count(import_line) != 1:
        raise SystemExit("Backend import location did not match.")
    api = api.replace(
        import_line,
        import_line + "from app.services.investigation_storage import run_and_save_investigation\n",
        1,
    )

old = '''    return {
        "message": "Evidence validation recorded.",
        "validation_id": record.id,
        "claim_number": claim.claim_number,
        "claim_id": claim.id,
        "link_id": link.id,
        "extraction_id": extraction.id,
        "document_id": extraction.document_id,
        "requirement_id": record.requirement_id,
        "source_page": record.source_page,
        "reviewer": record.reviewer,
        "decision": record.decision,
        "checks": record.checks,
        "verification_note": record.verification_note,
        "created_at": record.created_at,
        "audit_record": "append_only",
    }
'''

new = '''    refresh_result = {
        "status": "failed",
        "message": "Validation saved, but investigation refresh failed. Retry the investigation.",
        "investigation": None,
    }

    try:
        investigation = run_and_save_investigation(db, claim)
        refresh_result = {
            "status": "refreshed",
            "message": "Validation saved and investigation refreshed.",
            "investigation": {
                "message": "Investigation completed and saved successfully",
                "investigation_id": investigation.id,
                "claim_number": claim.claim_number,
                "model": investigation.model_name,
                "result": investigation.result,
                "created_at": investigation.created_at,
            },
        }
    except Exception:
        db.rollback()

    return {
        "message": "Evidence validation recorded.",
        "validation_id": record.id,
        "claim_number": claim.claim_number,
        "claim_id": claim.id,
        "link_id": link.id,
        "extraction_id": extraction.id,
        "document_id": extraction.document_id,
        "requirement_id": record.requirement_id,
        "source_page": record.source_page,
        "reviewer": record.reviewer,
        "decision": record.decision,
        "checks": record.checks,
        "verification_note": record.verification_note,
        "created_at": record.created_at,
        "audit_record": "append_only",
        "investigation_refresh": refresh_result,
    }
'''

if old in api:
    api = api.replace(old, new, 1)
elif '"investigation_refresh": refresh_result' not in api:
    raise SystemExit("Validation response block did not match. No files changed.")

# Frontend form: remove test reviewer default and return refresh information.
form = form.replace(
    'const [reviewer, setReviewer] = useState("F6 UI Integration Test");',
    'const [reviewer, setReviewer] = useState("");',
)

form = form.replace(
    '  onSubmitted: () => void;',
    '  onSubmitted: (response: any) => void;',
)

form = form.replace(
    '      setSuccess(`Validation #${body.validation_id} recorded successfully.`);\n      setNote("");\n      onSubmitted();',
    '      setSuccess(body.investigation_refresh?.message || `Validation #${body.validation_id} recorded.`);\n      setNote("");\n      onSubmitted(body);',
)

if "onSubmitted(body)" not in form:
    raise SystemExit("Validation form callback section did not match.")

# Evidence panel: accept and forward the refreshed investigation.
panel = panel.replace(
    '  denialCode,\n}: {\n  claimNumber: string;\n  denialCode: string;\n}) {',
    '  denialCode,\n  onInvestigationRefresh,\n}: {\n  claimNumber: string;\n  denialCode: string;\n  onInvestigationRefresh?: (refresh: any) => void;\n}) {',
)

panel = panel.replace(
    '            onSubmitted={refresh}',
    '''            onSubmitted={(response) => {
              refresh();
              if (response.investigation_refresh) {
                onInvestigationRefresh?.(response.investigation_refresh);
              }
            }}''',
)

if "onInvestigationRefresh" not in panel:
    raise SystemExit("Evidence panel callback section did not match.")

# Claims page: receive the updated investigation.
old_panel = '''                <EvidenceReviewPanel
                  claimNumber={selected.claim_number}
                  denialCode={selected.denial_code || ""}
                />'''

new_panel = '''                <EvidenceReviewPanel
                  claimNumber={selected.claim_number}
                  denialCode={selected.denial_code || ""}
                  onInvestigationRefresh={(refresh) => {
                    setResolution(null);
                    if (refresh.status === "refreshed" && refresh.investigation) {
                      setInvestigation(refresh.investigation);
                    } else {
                      setInvestigation(null);
                    }
                    setNotice(refresh.message || "Evidence validation saved.");
                  }}
                />'''

if old_panel in page:
    page = page.replace(old_panel, new_panel, 1)
elif "onInvestigationRefresh" not in page:
    raise SystemExit("Claims page panel location did not match.")

# Validate all changes before writing any source file.
if "run_and_save_investigation" not in api:
    raise SystemExit("Backend integration missing.")
if "onSubmitted(body)" not in form:
    raise SystemExit("Form callback missing.")
if "onInvestigationRefresh" not in panel or "onInvestigationRefresh" not in page:
    raise SystemExit("Frontend integration incomplete.")

backup_dir = root / "backups"
backup_dir.mkdir(exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

for path in paths:
    backup = backup_dir / f"phase3-{stamp}-{path.stem}.bak"
    shutil.copy2(path, backup)
    print(f"Backup created: {backup}")

api_path.write_text(api, encoding="utf-8")
panel_path.write_text(panel, encoding="utf-8")
form_path.write_text(form, encoding="utf-8")
page_path.write_text(page, encoding="utf-8")

print("Phase 3 source integration applied.")
print("No database or migration files changed.")

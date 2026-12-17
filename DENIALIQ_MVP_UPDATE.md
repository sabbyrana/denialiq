# DenialIQ MVP update

## Added in this update

- Coordinated claim workflow endpoint: `POST /claims/{claim_number}/workflow`.
- Agent modules for classification, local payer-policy lookup and conservative compliance QA.
- Workflow orchestration that reuses the existing Gemini investigation and SQLAlchemy resolution services.
- New frontend page at `/agents` with claim selection and workflow results.
- Appeals listing endpoint: `GET /appeals/`.
- Configurable CORS allow-list using `DENIALIQ_CORS_ORIGINS`.
- Backend dependency manifest.

## Start locally (Windows PowerShell)

Backend:
```powershell
cd "$HOME\Documents\denialiq\backend"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py init_db.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend (new terminal):
```powershell
cd "$HOME\Documents\denialiq\frontend"
npm install
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"
npm run dev
```

Open `http://localhost:3000/agents`.

## Local payer-policy knowledge base

Add only payer policy material your organization is authorized to use to:
`backend/app/knowledge/policies.json`.

Example record format (replace all values with verified real policy data):
```json
[
  {
    "payer_name": "EXAMPLE PAYER",
    "policy_id": "POLICY-ID",
    "title": "Policy title",
    "effective_date": "YYYY-MM-DD",
    "source_name": "Official payer policy document",
    "source_url": "https://payer.example/policy",
    "denial_codes": ["CO-50"],
    "policy_text": "Paste the relevant policy text here."
  }
]
```
This file ships empty. The app does not invent or fetch payer policies.

## Important production blockers

This is a development MVP enhancement, not a production-ready healthcare system.
Before real patient data or external deployment, implement authentication, role-based
authorization, tenant-scoped queries, encryption, secure file storage, audit logging,
retention controls, rate limiting, malware scanning, backup/restore, monitoring,
and a formal HIPAA/security risk assessment. Have healthcare compliance counsel and
qualified billing staff validate the workflow. OCR, payer API integrations and
independently verified appeal outcome ingestion are not included.

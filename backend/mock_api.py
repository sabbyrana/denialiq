import json

from app.main import app
from app.services import claim_extraction


def mock_generate_text(prompt: str) -> str:
    print("TEST MODE: Gemini call intercepted.")

    return json.dumps({
        "fields": {
            "claim_number": {
                "value": "DIQ-API-TEST-20261210-001",
                "source_page": 1,
                "source_text": "Claim Number: DIQ-API-TEST-20261210-001"
            },
            "payer_name": {
                "value": "Test Health Insurance",
                "source_page": 1,
                "source_text": "Payer Name: Test Health Insurance"
            },
            "billed_amount": {
                "value": None,
                "source_page": None,
                "source_text": None
            },
            "denial_code": {
                "value": None,
                "source_page": None,
                "source_text": None
            },
            "denial_reason": {
                "value": None,
                "source_page": None,
                "source_text": None
            },
            "patient_reference": {
                "value": "DIQ-TEST-PATIENT-001",
                "source_page": 1,
                "source_text": "Patient Reference: DIQ-TEST-PATIENT-001"
            }
        }
    })


claim_extraction.generate_text = mock_generate_text

print("DenialIQ TEST SERVER: Gemini safely mocked.")

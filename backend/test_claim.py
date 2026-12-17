import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.database.connection import SessionLocal
from app.models.claim import Claim

db = SessionLocal()

try:
    existing_claim = db.query(Claim).filter(
        Claim.claim_number == "CLM-10021"
    ).first()

    if existing_claim:
        print("Claim already exists:", existing_claim.claim_number)
    else:
        claim = Claim(
            claim_number="CLM-10021",
            organization_id="ORG-001",
            patient_reference="PAT-SYN-001",
            payer_name="Example Health Plan",
            billed_amount=1250.00,
            denial_code="CO-197",
            denial_reason="Authorization required",
            status="new",
        )

        db.add(claim)
        db.commit()
        db.refresh(claim)

        print("Claim inserted successfully")
        print("Database ID:", claim.id)
        print("Claim Number:", claim.claim_number)
        print("Payer:", claim.payer_name)
        print("Amount:", claim.billed_amount)
        print("Denial Code:", claim.denial_code)
        print("Status:", claim.status)

finally:
    db.close()

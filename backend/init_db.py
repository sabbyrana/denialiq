
import sys
from pathlib import Path

# Ensure the backend directory is available for imports
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from app.database.connection import Base, engine

# Import every model so SQLAlchemy registers all database tables
from app.models.claim import Claim
from app.models.investigation import Investigation
from app.models.document_extraction import DocumentExtraction
from app.models.document_claim_link import DocumentClaimLink
from app.models.resolution import ResolutionPlan
from app.models.appeal import Appeal, AppealEvidence


def initialize_database():
    Base.metadata.create_all(bind=engine)

    print("\nDenialIQ database initialized successfully.")
    print("\nRegistered database tables:")

    for table_name in Base.metadata.tables:
        print(f"- {table_name}")

    print(f"\nTotal tables: {len(Base.metadata.tables)}")


if __name__ == "__main__":
    initialize_database()

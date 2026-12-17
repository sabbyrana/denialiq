import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.connection import Base, get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.organization import Organization
from app.models.claim import Claim
from app.models.claim_audit import ClaimAuditEvent, ClaimStatusHistory
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    # Import all models that own tables/FKs before create_all.
    from app.models import appeal, document_claim_link, document_extraction
    from app.models import evidence_validation, investigation, resolution, user, organization_invitation
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestingSession() as db:
        db.add(Organization(id="ORG-T", name="Test Org", is_active=True))
        db.flush()

        test_user = User(
            organization_id="ORG-T",
            email="test-admin@example.com",
            password_hash="test-only-not-a-real-password-hash",
            role="organization_admin",
            is_active=True,
        )
        db.add(test_user)
        db.commit()
        db.refresh(test_user)
        test_user_id = test_user.id

    def override_current_user():
        with TestingSession() as db:
            return db.query(User).filter(User.id == test_user_id).one()

    app.dependency_overrides[get_current_user] = override_current_user
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def make_claim(client, number="CLM-TEST-1"):
    response = client.post("/claims/", json={
        "claim_number": number, "organization_id": "ORG-T",
        "patient_reference": "SYNTHETIC-001", "payer_name": "Test Payer",
        "billed_amount": "1234.56", "status": "new",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_create_decimal_and_initial_history(client):
    claim = make_claim(client)
    assert claim["billed_amount"] == 1234.56
    history = client.get(f"/claims/{claim['claim_number']}/history").json()
    assert history["status_history"][0]["new_status"] == "new"


def test_status_transition_and_rejection(client):
    make_claim(client)
    ok = client.patch("/claims/CLM-TEST-1/status", json={"status": "under_review", "reason": "triage"})
    assert ok.status_code == 200
    bad = client.patch("/claims/CLM-TEST-1/status", json={"status": "new"})
    assert bad.status_code == 409


def test_update_audit_and_pagination(client):
    make_claim(client)
    client.patch("/claims/CLM-TEST-1", json={"payer_name": "Updated Payer"})
    history = client.get("/claims/CLM-TEST-1/history").json()
    assert any("payer_name" in event["changed_fields"] for event in history["audit_events"])
    listing = client.get("/claims/?page=1&page_size=1&q=CLM-TEST")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["page_size"] == 1


def test_archive_restore(client):
    make_claim(client)
    archived = client.post("/claims/CLM-TEST-1/archive", json={"reason": "Duplicate test record"})
    assert archived.status_code == 200
    assert client.get("/claims/CLM-TEST-1").status_code == 404
    assert client.get("/claims/?include_archived=true").json()["total"] == 1
    assert client.post("/claims/CLM-TEST-1/restore").status_code == 200
    assert client.get("/claims/CLM-TEST-1").status_code == 200

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import re
import msvcrt

from app.database.connection import SessionLocal
from app.core.security import hash_password
from app.models.organization import Organization
from app.models.user import User


def masked_input(prompt):
    print(prompt, end="", flush=True)
    password = ""

    while True:
        char = msvcrt.getwch()

        if char in ("\r", "\n"):
            print()
            return password

        if char == "\003":
            raise KeyboardInterrupt

        if char == "\b":
            if password:
                password = password[:-1]
                print("\b \b", end="", flush=True)
            continue

        if char in ("\x00", "\xe0"):
            msvcrt.getwch()
            continue

        password += char
        print("*", end="", flush=True)

ORG_ID = "ORG-001"

db = SessionLocal()

try:
    organization = (
        db.query(Organization)
        .filter(
            Organization.id == ORG_ID,
            Organization.is_active == True,
        )
        .first()
    )

    if not organization:
        raise RuntimeError("ORG-001 does not exist or is inactive.")

    print("DenialIQ — First Administrator Setup")
    print("Organization:", organization.name)

    email = input("Administrator email: ").strip().lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Please enter a valid email address.")

    existing = db.query(User).filter(User.email == email).first()

    if existing:
        raise RuntimeError("This email address already has an account.")

    existing_admin = (
        db.query(User)
        .filter(
            User.organization_id == ORG_ID,
            User.role == "organization_admin",
        )
        .first()
    )

    if existing_admin:
        raise RuntimeError("An organization administrator already exists.")

    password = masked_input("New administrator password (minimum 12 characters): ")
    confirmation = masked_input("Confirm administrator password: ")

    if password != confirmation:
        raise ValueError("Passwords do not match.")

    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")

    password_hash = hash_password(password)

    user = User(
        organization_id=ORG_ID,
        email=email,
        password_hash=password_hash,
        role="organization_admin",
        is_active=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    print("\nSUCCESS: First administrator created.")
    print("User ID:", user.id)
    print("Email:", user.email)
    print("Organization:", user.organization_id)
    print("Role:", user.role)
    print("Password: securely hashed; never displayed.")

except Exception:
    db.rollback()
    raise

finally:
    db.close()

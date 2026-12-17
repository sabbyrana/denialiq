
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime, Date, ForeignKey, Integer, String, Text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Appeal(Base):
    __tablename__ = "appeals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id"), index=True
    )

    resolution_id: Mapped[int] = mapped_column(
        ForeignKey("resolution_plans.id"), index=True
    )

    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )

    draft_text: Mapped[str] = mapped_column(Text)

    filing_deadline: Mapped[datetime | None] = mapped_column(
        Date, nullable=True
    )

    reviewed_by: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    review_note: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    submitted_by: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    submission_method: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    submission_reference: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    follow_up_date: Mapped[datetime | None] = mapped_column(
        Date, nullable=True
    )
    follow_up_by: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    follow_up_note: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    payer_response: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    payer_response_by: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    payer_response_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


class AppealEvidence(Base):
    __tablename__ = "appeal_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    appeal_id: Mapped[int] = mapped_column(
        ForeignKey("appeals.id"), index=True
    )

    evidence_type: Mapped[str] = mapped_column(String(100))

    description: Mapped[str] = mapped_column(Text)

    source_reference: Mapped[str] = mapped_column(String(255))

    verified_by: Mapped[str] = mapped_column(String(150))

    verification_note: Mapped[str] = mapped_column(Text)

    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


class AppealStatusHistory(Base):
    __tablename__ = "appeal_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    appeal_id: Mapped[int] = mapped_column(
        ForeignKey("appeals.id", ondelete="RESTRICT"), index=True
    )
    event_type: Mapped[str] = mapped_column(
        String(50), default="status_changed"
    )
    old_status: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    new_status: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    actor: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

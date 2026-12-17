from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class EvidenceValidation(Base):
    __tablename__ = "evidence_validations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id"),
        index=True,
    )

    extraction_id: Mapped[int] = mapped_column(
        ForeignKey("document_extractions.id"),
        index=True,
    )

    requirement_id: Mapped[str] = mapped_column(
        String(100),
        index=True,
    )

    source_page: Mapped[int] = mapped_column(Integer)

    reviewer: Mapped[str] = mapped_column(String(150))

    decision: Mapped[str] = mapped_column(String(50))

    checks: Mapped[dict] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )

    verification_note: Mapped[str] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

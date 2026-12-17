
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class DocumentClaimLink(Base):
    __tablename__ = "document_claim_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    extraction_id: Mapped[int] = mapped_column(
        ForeignKey("document_extractions.id"),
        unique=True,
        index=True,
    )

    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id"),
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

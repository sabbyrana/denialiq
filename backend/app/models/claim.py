from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    claim_number: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    organization_id: Mapped[str] = mapped_column(
        String(100), ForeignKey("organizations.id", ondelete="RESTRICT"), index=True
    )
    patient_reference: Mapped[str] = mapped_column(String(100))
    payer_name: Mapped[str] = mapped_column(String(200))
    billed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True))
    denial_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    denial_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="new")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

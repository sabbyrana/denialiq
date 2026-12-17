
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ResolutionPlan(Base):
    __tablename__ = "resolution_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id"), index=True
    )

    investigation_id: Mapped[int] = mapped_column(
        ForeignKey("investigations.id"), index=True
    )

    plan: Mapped[dict] = mapped_column(JSON)

    status: Mapped[str] = mapped_column(
        String(50), default="review_required"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Boolean, Numeric, Integer, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.variant import Variant


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    variant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    requested_variant_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    vehicle_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    user_name: Mapped[str] = mapped_column(String(100), nullable=False)
    user_email: Mapped[str] = mapped_column(String(100), nullable=False)
    user_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    state_code: Mapped[str] = mapped_column(String(5), nullable=False)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    computed_on_road_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    
    # Lead Status Workflow: created -> sent -> contacted -> test_drive_booked -> won / lost (plus legacy acknowledged/converted/failed)
    status: Mapped[str] = mapped_column(String(30), default="created", nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    qualification_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    qualification_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    purchase_timeline: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    budget_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    assigned_staff_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)
    
    # Explicit Consent Tracking
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    variant: Mapped[Optional["Variant"]] = relationship("Variant", back_populates="leads")

    __table_args__ = (
        Index("idx_leads_status_created", "status", "created_at"),
        Index("idx_leads_dealer_status", "dealership_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Lead id={self.id} user={self.user_name!r} status={self.status!r}>"

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy import (
    String,
    Integer,
    Text,
    JSON,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class LeadVehicle(Base):
    """Association between a sales lead and one or more candidate vehicle variants."""

    __tablename__ = "lead_vehicles"
    __table_args__ = (
        Index("idx_lead_vehicles_lead", "lead_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interest_level: Mapped[str] = mapped_column(String(20), nullable=False, default="primary")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class Appointment(Base):
    """Transactional test-drive appointment with explicit state machine and double-booking guard."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested','pending_confirmation','confirmed','completed','cancelled','rejected')",
            name="ck_appointment_status",
        ),
        Index(
            "uq_active_appointment_slot",
            "dealership_id",
            "dealership_location",
            "preferred_date",
            "preferred_time_slot",
            "vehicle_label",
            unique=True,
            postgresql_where=text("status IN ('requested','pending_confirmation','confirmed')"),
            sqlite_where=text("status IN ('requested','pending_confirmation','confirmed')"),
        ),
        Index("idx_appointments_dealer_date", "dealership_id", "preferred_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    variant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    vehicle_label: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    customer_email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dealership_location: Mapped[str] = mapped_column(
        String(150), nullable=False, default="Apex Motors Kochi Central"
    )
    preferred_date: Mapped[str] = mapped_column(String(20), nullable=False)
    preferred_time_slot: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="requested", index=True)
    assigned_staff_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class FollowUpTask(Base):
    """Durable background follow-up and notification job queue item."""

    __tablename__ = "follow_up_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','sent','completed','cancelled','failed','dead_letter')",
            name="ck_followup_status",
        ),
        Index("idx_followup_dealer_status", "dealership_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_staff_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="internal")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="pending", index=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String,
    Integer,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class OwnedVehicle(Base):
    """Verified customer-owned vehicle profile tracking service intervals and warranty coverage."""

    __tablename__ = "owned_vehicles"
    __table_args__ = (
        CheckConstraint("category IN ('4W','2W')", name="ck_owned_vehicle_category"),
        Index("idx_owned_vehicles_dealer_customer", "dealership_id", "customer_id"),
        Index("idx_owned_vehicles_dealer_reg", "dealership_id", "registration_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    variant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    variant: Mapped[str] = mapped_column(String(140), nullable=False, default="Standard")
    category: Mapped[str] = mapped_column(String(10), nullable=False, default="4W")
    fuel_type: Mapped[str] = mapped_column(String(30), nullable=False, default="Petrol")
    registration_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    vin_masked: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    purchase_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_service_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    last_service_km: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    next_service_due_km: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    next_service_due_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    warranty_expiry_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    warranty_km_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=100000)
    extended_warranty_years: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class ServiceAppointment(Base):
    """Dealership workshop service appointment request with slot-collision guard and status lifecycle."""

    __tablename__ = "service_appointments"
    __table_args__ = (
        CheckConstraint(
            "service_type IN ('routine_service','warranty_claim','repair','recall_inspection','diagnostic')",
            name="ck_service_apt_type",
        ),
        CheckConstraint(
            "status IN ('requested','pending_confirmation','confirmed','in_service','completed','cancelled','rejected')",
            name="ck_service_apt_status",
        ),
        Index(
            "uq_active_service_slot",
            "dealership_id",
            "dealership_location",
            "preferred_date",
            "preferred_time_slot",
            "customer_phone",
            "vehicle_label",
            unique=True,
            postgresql_where=text("status IN ('requested','pending_confirmation','confirmed','in_service')"),
            sqlite_where=text("status IN ('requested','pending_confirmation','confirmed','in_service')"),
        ),
        Index("idx_service_apt_dealer_date", "dealership_id", "preferred_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owned_vehicle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("owned_vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    vehicle_label: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    customer_email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dealership_location: Mapped[str] = mapped_column(
        String(150), nullable=False, default="Apex Motors Kochi Service Center"
    )
    service_type: Mapped[str] = mapped_column(String(30), nullable=False, default="routine_service")
    reported_issue: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    odometer_km: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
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


class CustomerComplaint(Base):
    """Persistent customer complaint and resolution escalation record."""

    __tablename__ = "customer_complaints"
    __table_args__ = (
        CheckConstraint(
            "category IN ('service_quality','warranty_dispute','billing','delivery_delay','vehicle_defect','staff_behavior','other')",
            name="ck_complaint_category",
        ),
        CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_complaint_severity",
        ),
        CheckConstraint(
            "status IN ('open','acknowledged','investigating','escalated','resolved','closed')",
            name="ck_complaint_status",
        ),
        Index("idx_complaints_dealer_status", "dealership_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owned_vehicle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("owned_vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    customer_email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    vehicle_label: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="service_quality")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="open", index=True)
    resolution_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_staff_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    escalated_to_manager: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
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
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

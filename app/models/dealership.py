import uuid
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import (
    String,
    Boolean,
    Integer,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.variant import Variant


class Dealership(Base):
    """Represents a dealership tenant (e.g., apex-kerala-01)."""

    __tablename__ = "dealerships"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    state_code: Mapped[str] = mapped_column(String(5), nullable=False, default="KL", index=True)
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="Kochi")
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    memberships: Mapped[List["StaffMembership"]] = relationship(
        "StaffMembership", back_populates="dealership", cascade="all, delete-orphan"
    )
    inventory_items: Mapped[List["DealershipInventory"]] = relationship(
        "DealershipInventory", back_populates="dealership", cascade="all, delete-orphan"
    )


class StaffUser(Base):
    """Dealership employee account metadata."""

    __tablename__ = "staff_users"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, unique=True)
    phone: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    memberships: Mapped[List["StaffMembership"]] = relationship(
        "StaffMembership", back_populates="staff_user", cascade="all, delete-orphan"
    )


class StaffMembership(Base):
    """Tenant-scoped role assignment for dealership staff."""

    __tablename__ = "staff_memberships"
    __table_args__ = (
        UniqueConstraint("staff_id", "dealership_id", name="uq_staff_dealership_membership"),
        CheckConstraint(
            "role IN ('owner','manager','sales_executive','viewer')",
            name="ck_staff_membership_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    staff_id: Mapped[str] = mapped_column(
        ForeignKey("staff_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dealership_id: Mapped[str] = mapped_column(
        ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(25), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    staff_user: Mapped["StaffUser"] = relationship("StaffUser", back_populates="memberships")
    dealership: Mapped["Dealership"] = relationship("Dealership", back_populates="memberships")


class DealershipInventory(Base):
    """Tenant-scoped vehicle variant stock and showcase metadata."""

    __tablename__ = "dealership_inventory"
    __table_args__ = (
        UniqueConstraint("dealership_id", "variant_id", name="uq_dealership_variant_inventory"),
        CheckConstraint(
            "availability_status IN ('in_stock','low_stock','backorder','discontinued')",
            name="ck_inventory_availability_status",
        ),
        Index("idx_inventory_dealer_status", "dealership_id", "availability_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(
        ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stock_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    availability_status: Mapped[str] = mapped_column(String(25), nullable=False, default="in_stock")
    image_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verified_source: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Apex Motors Verified Catalog 2026"
    )
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dealership: Mapped["Dealership"] = relationship("Dealership", back_populates="inventory_items")
    variant: Mapped["Variant"] = relationship("Variant")

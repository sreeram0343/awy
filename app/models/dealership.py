import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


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

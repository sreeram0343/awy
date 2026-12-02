from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

StaffRole = Literal["viewer", "manager"]


class StaffCredential(Base):
    __tablename__ = "staff_credentials"
    __table_args__ = (CheckConstraint("role IN ('viewer','manager')", name="ck_staff_role"),)

    staff_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    dealership_id: Mapped[str] = mapped_column(String(50))
    role: Mapped[str] = mapped_column(String(10))
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

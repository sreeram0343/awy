import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.staff import StaffCredential, StaffRole

bearer = HTTPBearer(auto_error=False)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def issue_credential(db: AsyncSession, staff_id: str, dealership_id: str, role: StaffRole,
                           hours: int = 8) -> str:
    if not (1 <= len(staff_id.strip()) <= 100 and 1 <= len(dealership_id.strip()) <= 50):
        raise ValueError("Invalid staff or dealership identifier")
    if role not in ("viewer", "manager") or not 1 <= hours <= 24:
        raise ValueError("Invalid role or credential lifetime")
    token = secrets.token_urlsafe(32)
    await db.merge(StaffCredential(
        staff_id=staff_id.strip(), dealership_id=dealership_id.strip(), role=role,
        token_digest=token_digest(token), expires_at=datetime.now(timezone.utc) + timedelta(hours=hours),
    ))
    await db.commit()
    return token


async def require_staff(response: Response, auth: HTTPAuthorizationCredentials | None = Depends(bearer),
                        db: AsyncSession = Depends(get_db)) -> StaffCredential:
    if auth and len(auth.credentials) == 43:
        result = await db.scalar(select(StaffCredential).where(
            StaffCredential.token_digest == token_digest(auth.credentials),
            StaffCredential.expires_at > datetime.now(timezone.utc),
        ))
        if result is not None:
            response.headers["Cache-Control"] = "private, no-store"
            return result
    raise HTTPException(401, "Valid staff credential required", headers={"WWW-Authenticate": "Bearer"})


def require_manager(staff: StaffCredential = Depends(require_staff)) -> StaffCredential:
    if staff.role != "manager":
        raise HTTPException(403, "Manager permission required")
    return staff

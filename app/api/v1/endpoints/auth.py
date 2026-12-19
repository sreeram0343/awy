import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.db.session import get_db
from app.models.customer import Customer
from app.schemas.health import APIEnvelope

router = APIRouter()
customer_bearer = HTTPBearer(auto_error=False)


class GoogleAuthRequest(BaseModel):
    credential: Optional[str] = Field(None, min_length=10, description="Google Sign-In ID token (JWT)")
    access_token: Optional[str] = Field(None, min_length=10, description="Google OAuth2 access token")
    dealership_id: str = Field(default="apex-kerala-01", min_length=1, max_length=50)
    preferred_language: Literal["en", "ml"] = "en"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(val: str) -> bytes:
    padding = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode(val + padding)


def create_customer_session_token(payload: Dict[str, Any]) -> str:
    """Create an HMAC-SHA256 signed customer session token."""
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def decode_customer_session_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiration of a customer session token."""
    if not token or "." not in token:
        return None
    try:
        body, sig_b64 = token.split(".", 1)
        expected = hmac.new(settings.SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
        provided = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected, provided):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)) or exp <= time.time():
            return None
        return payload
    except Exception:
        return None


async def verify_google_identity(
    credential: Optional[str] = None,
    access_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify a Google ID token or OAuth access token with Google endpoints."""
    expected_client_id = (settings.GOOGLE_CLIENT_ID or "").strip() or None
    if not expected_client_id:
        raise HTTPException(
            status_code=503,
            detail="Google Sign-In is not configured on this server.",
        )

    async with httpx.AsyncClient(timeout=8.0) as client:
        if credential:
            res = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": credential},
            )
            if res.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid or expired Google credential.")
            claims = res.json()
            if claims.get("aud") != expected_client_id:
                raise HTTPException(status_code=401, detail="Google credential audience mismatch.")
            if str(claims.get("email_verified")).lower() != "true" or not claims.get("email"):
                raise HTTPException(status_code=401, detail="Verified Google email is required.")
            return {
                "sub": claims.get("sub"),
                "email": claims["email"].strip().lower(),
                "name": (claims.get("name") or claims["email"].split("@")[0]).strip(),
                "picture": claims.get("picture"),
            }

        if access_token:
            token_info = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"access_token": access_token},
            )
            if token_info.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid or expired Google access token.")
            info = token_info.json()
            aud = info.get("aud") or info.get("azp")
            if aud != expected_client_id:
                raise HTTPException(status_code=401, detail="Google access token client mismatch.")

            user_res = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if user_res.status_code != 200:
                raise HTTPException(status_code=401, detail="Unable to fetch verified Google profile.")
            profile = user_res.json()
            if not profile.get("email") or profile.get("email_verified") is False:
                raise HTTPException(status_code=401, detail="Verified Google email is required.")
            return {
                "sub": profile.get("sub"),
                "email": profile["email"].strip().lower(),
                "name": (profile.get("name") or profile["email"].split("@")[0]).strip(),
                "picture": profile.get("picture"),
            }

    raise HTTPException(status_code=422, detail="Provide a Google credential or access_token.")


@router.get("/config", response_model=APIEnvelope[Dict[str, Any]])
async def get_auth_config():
    """Return public OAuth configuration (never exposes secrets)."""
    client_id = (settings.GOOGLE_CLIENT_ID or "").strip() or None
    return APIEnvelope[Dict[str, Any]](
        data={
            "google_enabled": bool(client_id),
            "google_client_id": client_id,
        }
    )


@router.post("/google", response_model=APIEnvelope[Dict[str, Any]])
async def google_sign_in(
    payload: GoogleAuthRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Verify Google account identity, link/create customer profile, and issue signed session token."""
    if not payload.credential and not payload.access_token:
        raise HTTPException(status_code=422, detail="Provide a Google credential or access_token.")

    try:
        identity = await verify_google_identity(
            credential=payload.credential,
            access_token=payload.access_token,
        )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        logger.warning("auth.google.upstream_error kind=%s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Unable to verify Google identity right now.") from exc

    email = identity["email"]
    name = identity["name"][:120] or "AWY Customer"

    customer = await db.scalar(
        select(Customer).where(
            Customer.dealership_id == payload.dealership_id,
            Customer.email == email,
        )
    )
    if customer is None:
        customer = Customer(
            dealership_id=payload.dealership_id,
            name=name,
            email=email,
            preferred_language=payload.preferred_language,
        )
        db.add(customer)
        await db.commit()
        await db.refresh(customer)
    elif name and customer.name != name:
        customer.name = name
        await db.commit()
        await db.refresh(customer)

    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.AUTH_SESSION_HOURS)
    token = create_customer_session_token(
        {
            "sub": str(customer.id),
            "dealership_id": customer.dealership_id,
            "email": customer.email,
            "name": customer.name,
            "picture": identity.get("picture"),
            "provider": "google",
            "exp": int(expires_at.timestamp()),
        }
    )
    response.headers["Cache-Control"] = "private, no-store"

    return APIEnvelope[Dict[str, Any]](
        data={
            "token": token,
            "expires_at": expires_at.isoformat(),
            "customer": {
                "id": str(customer.id),
                "dealership_id": customer.dealership_id,
                "name": customer.name,
                "email": customer.email,
                "picture": identity.get("picture"),
                "preferred_language": customer.preferred_language,
                "auth_provider": "google",
            },
        }
    )


@router.get("/me", response_model=APIEnvelope[Dict[str, Any]])
async def get_current_customer(
    response: Response,
    auth: HTTPAuthorizationCredentials | None = Depends(customer_bearer),
    db: AsyncSession = Depends(get_db),
):
    """Return the authenticated customer profile from a signed customer session token."""
    if not auth or not auth.credentials:
        raise HTTPException(status_code=401, detail="Customer authentication required.")

    claims = decode_customer_session_token(auth.credentials)
    if not claims or not claims.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid or expired customer session.")

    try:
        cid = uuid.UUID(str(claims["sub"]))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid customer session.") from exc

    customer = await db.scalar(select(Customer).where(Customer.id == cid))
    if customer is None:
        raise HTTPException(status_code=401, detail="Customer account not found.")

    response.headers["Cache-Control"] = "private, no-store"
    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(customer.id),
            "dealership_id": customer.dealership_id,
            "name": customer.name,
            "email": customer.email,
            "picture": claims.get("picture"),
            "preferred_language": customer.preferred_language,
            "auth_provider": claims.get("provider", "google"),
        }
    )


@router.post("/logout", response_model=APIEnvelope[Dict[str, bool]])
async def logout_customer():
    """Acknowledge client session sign-out."""
    return APIEnvelope[Dict[str, bool]](data={"logged_out": True})

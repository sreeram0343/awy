import uuid
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.customer import ConsentRecord, Customer
from app.models.lead import Lead
from app.models.operations import Appointment
from app.schemas.health import APIEnvelope
from app.services.memory_service import memory_service

router = APIRouter()


class CustomerCreateOrLookup(BaseModel):
    dealership_id: str = "apex-kerala-01"
    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = None
    email: Optional[str] = None
    preferred_language: str = "en"


class ConsentUpdateRequest(BaseModel):
    customer_id: str
    dealership_id: str = "apex-kerala-01"
    purpose: Literal["lead_contact", "persistent_memory", "appointment_booking", "marketing"]
    granted: bool
    source_channel: str = "api"


class PreferenceUpdateRequest(BaseModel):
    dealership_id: str = "apex-kerala-01"
    key: str = Field(min_length=1, max_length=80)
    value: Any
    source: Literal["confirmed", "inferred"] = "confirmed"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    retention_days: Optional[int] = Field(default=180, ge=1, le=3650)


@router.post("/customers", response_model=APIEnvelope[Dict[str, Any]])
async def create_or_get_customer(
    payload: CustomerCreateOrLookup,
    db: AsyncSession = Depends(get_db),
):
    customer: Optional[Customer] = None
    contacts = []
    if payload.phone:
        contacts.append(Customer.phone == payload.phone)
    if payload.email:
        contacts.append(Customer.email == payload.email)
    if contacts:
        matches = (await db.scalars(
            select(Customer).where(Customer.dealership_id == payload.dealership_id, or_(*contacts)).limit(2)
        )).all()
        if len(matches) > 1:
            raise HTTPException(409, "Contact details do not identify a single profile.")
        if matches:
            customer = matches[0]
            if (payload.phone and customer.phone and payload.phone != customer.phone) or (
                payload.email and customer.email and payload.email != customer.email
            ):
                raise HTTPException(409, "Contact details do not identify a single profile.")
    if customer is None:
        customer = Customer(
            dealership_id=payload.dealership_id,
            name=payload.name,
            phone=payload.phone,
            email=payload.email,
            preferred_language=payload.preferred_language,
        )
        db.add(customer)
        await db.commit()
        await db.refresh(customer)

    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(customer.id),
            "dealership_id": customer.dealership_id,
            "name": customer.name,
            "preferred_language": customer.preferred_language,
        }
    )


@router.post("/consent", response_model=APIEnvelope[Dict[str, Any]])
async def update_consent(
    payload: ConsentUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        cid = uuid.UUID(payload.customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc

    customer = await db.scalar(
        select(Customer).where(
            Customer.id == cid, Customer.dealership_id == payload.dealership_id
        )
    )
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    rec = await memory_service.set_consent(
        db=db,
        customer_id=cid,
        dealership_id=payload.dealership_id,
        purpose=payload.purpose,
        granted=payload.granted,
        source_channel=payload.source_channel,
    )
    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(rec.id),
            "customer_id": str(rec.customer_id),
            "purpose": rec.purpose,
            "granted": rec.granted,
            "withdrawn_at": rec.withdrawn_at.isoformat() if rec.withdrawn_at else None,
        }
    )


@router.get("/customers/{customer_id}", response_model=APIEnvelope[Dict[str, Any]])
async def get_customer_memory(
    customer_id: str,
    dealership_id: str = Query("apex-kerala-01"),
    include_inferred: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc

    prefs = await memory_service.get_customer_preferences(
        db=db, customer_id=cid, dealership_id=dealership_id, include_inferred=include_inferred
    )
    episodic = await memory_service.get_episodic_and_task_context(
        db=db, customer_id=cid, dealership_id=dealership_id
    )
    return APIEnvelope[Dict[str, Any]](
        data={
            "customer_id": customer_id,
            "dealership_id": dealership_id,
            "consent_active": prefs["consent_active"],
            "preferences": prefs["preferences"],
            "episodic": episodic,
        }
    )


@router.put("/customers/{customer_id}/preferences", response_model=APIEnvelope[Dict[str, Any]])
async def upsert_customer_preference(
    customer_id: str,
    payload: PreferenceUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc

    pref = await memory_service.upsert_customer_preference(
        db=db,
        customer_id=cid,
        dealership_id=payload.dealership_id,
        key=payload.key,
        value=payload.value,
        source=payload.source,
        confidence=payload.confidence,
        retention_days=payload.retention_days,
    )
    if pref is None:
        raise HTTPException(
            status_code=403,
            detail="Persistent memory consent is required before storing preferences.",
        )
    return APIEnvelope[Dict[str, Any]](
        data={"key": pref.key, "value": pref.value_json, "source": pref.source}
    )


@router.delete("/customers/{customer_id}", response_model=APIEnvelope[Dict[str, int]])
async def delete_customer_memory(
    customer_id: str,
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc

    res = await memory_service.delete_customer_memory(db, cid, dealership_id)
    return APIEnvelope[Dict[str, int]](data=res)


@router.get("/customers/{customer_id}/export", response_model=APIEnvelope[Dict[str, Any]])
async def export_customer_data(
    customer_id: str,
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    try:
        cid = uuid.UUID(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Customer not found") from exc

    customer = await db.scalar(
        select(Customer).where(Customer.id == cid, Customer.dealership_id == dealership_id)
    )
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    consents = (
        await db.execute(
            select(ConsentRecord).where(
                ConsentRecord.customer_id == cid, ConsentRecord.dealership_id == dealership_id
            )
        )
    ).scalars().all()
    leads = (
        await db.execute(
            select(Lead).where(Lead.customer_id == cid, Lead.dealership_id == dealership_id)
        )
    ).scalars().all()
    apts = (
        await db.execute(
            select(Appointment).where(
                Appointment.customer_id == cid, Appointment.dealership_id == dealership_id
            )
        )
    ).scalars().all()
    prefs = await memory_service.get_customer_preferences(db, cid, dealership_id)

    return APIEnvelope[Dict[str, Any]](
        data={
            "profile": {
                "id": str(customer.id),
                "name": customer.name,
                "email": customer.email,
                "phone": customer.phone,
                "preferred_language": customer.preferred_language,
            },
            "consents": [
                {"purpose": c.purpose, "granted": c.granted, "created_at": c.created_at.isoformat()}
                for c in consents
            ],
            "preferences": prefs["preferences"],
            "leads": [{"id": str(l.id), "status": l.status} for l in leads],
            "appointments": [{"id": str(a.id), "status": a.status, "date": a.preferred_date} for a in apts],
        }
    )

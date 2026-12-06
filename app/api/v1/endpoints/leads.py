from datetime import date
from uuid import UUID
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.schemas.lead import LeadCreate, LeadResponse
from app.services.crm_service import crm_service

router = APIRouter()


class AppointmentCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=100)
    customer_phone: str = Field(min_length=10, max_length=15)
    customer_email: Optional[str] = None
    vehicle_model: str
    dealership_location: str = "Apex Motors Kochi Central"
    dealership_id: str = "apex-kerala-01"
    preferred_date: str
    preferred_time_slot: str
    notes: Optional[str] = None
    consent_given: bool = Field(False, strict=True)
    lead_contact: bool = Field(False, strict=True)
    variant_id: Optional[UUID] = None


class AppointmentStatusUpdate(BaseModel):
    status: Literal["requested", "pending_confirmation", "confirmed", "completed", "cancelled", "rejected"]
    notes: Optional[str] = Field(None, max_length=2000)
    preferred_date: Optional[str] = None
    preferred_time_slot: Optional[str] = None


class LeadStatusUpdate(BaseModel):
    status: Literal["new", "sent", "contacted", "test_drive_booked", "won", "lost"]
    notes: Optional[str] = Field(None, max_length=2000)


class StaffAccess(BaseModel):
    dealership_id: str
    role: Literal["viewer", "manager"]


@router.get("/access", response_model=APIEnvelope[StaffAccess])
async def staff_access(staff: StaffCredential = Depends(require_staff)):
    return APIEnvelope(data=StaffAccess(dealership_id=staff.dealership_id, role=staff.role))


@router.post("/dispatch", response_model=APIEnvelope[LeadResponse])
async def dispatch_lead(
    req: LeadCreate,
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Dispatch qualified lead to durable CRM storage with explicit PII consent validation.
    """
    resp = await crm_service.dispatch_lead(
        db=db,
        req=req,
        idempotency_key=x_idempotency_key,
    )
    return APIEnvelope[LeadResponse](data=resp)


@router.get("", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_leads(
    staff: StaffCredential = Depends(require_staff),
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = None,
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    List CRM leads scoped to the authenticated staff member's dealership.
    """
    results = await crm_service.list_leads(
        db=db,
        dealership_id=staff.dealership_id,
        status_filter=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=results)


@router.patch("/{lead_id}/status", response_model=APIEnvelope[Dict[str, Any]])
async def update_lead_status(
    lead_id: str,
    update: LeadStatusUpdate,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Update lead status and executive notes with validated state transitions.
    """
    updated = await crm_service.update_lead_status(
        db=db,
        lead_id=lead_id,
        dealership_id=staff.dealership_id,
        new_status=update.status,
        notes=update.notes,
        staff_id=staff.staff_id,
    )
    return APIEnvelope[Dict[str, Any]](data=updated)


@router.get("/appointments/availability", response_model=APIEnvelope[Dict[str, Any]])
async def check_appointment_availability(
    vehicle_model: str,
    preferred_date: str,
    preferred_time_slot: str,
    dealership_id: str = "apex-kerala-01",
    dealership_location: str = "Apex Motors Kochi Central",
    db: AsyncSession = Depends(get_db),
):
    """Check whether a specific test-drive slot is open."""
    available = await crm_service.check_slot_availability(
        db=db,
        dealership_id=dealership_id,
        dealership_location=dealership_location,
        preferred_date=preferred_date,
        preferred_time_slot=preferred_time_slot,
        vehicle_label=vehicle_model,
    )
    return APIEnvelope[Dict[str, Any]](
        data={
            "available": available,
            "dealership_id": dealership_id,
            "dealership_location": dealership_location,
            "preferred_date": preferred_date,
            "preferred_time_slot": preferred_time_slot,
            "vehicle_model": vehicle_model,
        }
    )


@router.post("/appointments/request", response_model=APIEnvelope[Dict[str, Any]])
async def request_appointment_customer(
    apt: AppointmentCreate,
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Customer-initiated test-drive request (requires explicit consent; never auto-confirms).
    """
    if not apt.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test drive request requires explicit customer consent.",
        )
    try:
        requested = date.fromisoformat(apt.preferred_date)
    except ValueError:
        raise HTTPException(422, "Invalid appointment date") from None
    if requested < date.today() or requested.isoformat() != apt.preferred_date:
        raise HTTPException(422, "Choose today or a future date")
    if apt.lead_contact and not apt.variant_id:
        raise HTTPException(422, "Please choose a catalog variant")
    created = await crm_service.create_appointment(
        db=db,
        dealership_id=apt.dealership_id,
        customer_name=apt.customer_name,
        customer_phone=apt.customer_phone,
        customer_email=apt.customer_email,
        vehicle_model=apt.vehicle_model,
        dealership_location=apt.dealership_location,
        preferred_date=apt.preferred_date,
        preferred_time_slot=apt.preferred_time_slot,
        notes=apt.notes,
        actor_id="web-customer",
        variant_id=apt.variant_id,
        lead_contact=apt.lead_contact,
        actor_type="customer",
        idempotency_key=x_idempotency_key,
    )
    return APIEnvelope[Dict[str, Any]](data=created)


@router.post("/appointments", response_model=APIEnvelope[Dict[str, Any]])
async def create_appointment(
    apt: AppointmentCreate,
    staff: StaffCredential = Depends(require_manager),
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key", min_length=1, max_length=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Schedule a test drive appointment (manager-authenticated endpoint).
    """
    created = await crm_service.create_appointment(
        db=db,
        dealership_id=staff.dealership_id,
        customer_name=apt.customer_name,
        customer_phone=apt.customer_phone,
        customer_email=apt.customer_email,
        vehicle_model=apt.vehicle_model,
        dealership_location=apt.dealership_location,
        preferred_date=apt.preferred_date,
        preferred_time_slot=apt.preferred_time_slot,
        notes=apt.notes,
        actor_id=staff.staff_id,
        actor_type="staff",
        idempotency_key=x_idempotency_key,
    )
    return APIEnvelope[Dict[str, Any]](data=created)


@router.get("/appointments", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_appointments(
    staff: StaffCredential = Depends(require_staff),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    List test drive appointments scoped to the authenticated staff member's dealership.
    """
    rows = await crm_service.list_appointments(
        db=db,
        dealership_id=staff.dealership_id,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.patch("/appointments/{appointment_id}/status", response_model=APIEnvelope[Dict[str, Any]])
async def update_appointment_status(
    appointment_id: str,
    update: AppointmentStatusUpdate,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Transition appointment state (requested -> pending_confirmation -> confirmed -> completed, or cancel/reject).
    """
    updated = await crm_service.transition_appointment(
        db=db,
        appointment_id=appointment_id,
        dealership_id=staff.dealership_id,
        target_status=update.status,
        staff_id=staff.staff_id,
        notes=update.notes,
        new_date=update.preferred_date,
        new_time_slot=update.preferred_time_slot,
    )
    return APIEnvelope[Dict[str, Any]](data=updated)

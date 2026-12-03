from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.customer import Customer
from app.models.ownership import CustomerComplaint, OwnedVehicle
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.services.ownership_service import ownership_service

router = APIRouter()


class OwnedVehicleCreate(BaseModel):
    customer_id: str
    dealership_id: str = "apex-kerala-01"
    make: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    variant: str = Field("Standard", max_length=140)
    category: Literal["4W", "2W"] = "4W"
    fuel_type: str = Field("Petrol", max_length=30)
    registration_number: Optional[str] = Field(None, max_length=32)
    vin_masked: Optional[str] = Field(None, max_length=32)
    purchase_date: Optional[str] = Field(None, max_length=20)
    odometer_km: int = Field(0, ge=0, le=2000000)
    last_service_date: Optional[str] = Field(None, max_length=20)
    last_service_km: Optional[int] = Field(None, ge=0, le=2000000)
    extended_warranty_years: int = Field(0, ge=0, le=10)
    notes: Optional[str] = Field(None, max_length=1000)


class OdometerUpdate(BaseModel):
    dealership_id: str = "apex-kerala-01"
    odometer_km: int = Field(ge=0, le=2000000)
    last_service_date: Optional[str] = Field(None, max_length=20)
    last_service_km: Optional[int] = Field(None, ge=0, le=2000000)


class ServiceAppointmentCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=25)
    customer_email: Optional[str] = None
    customer_id: Optional[str] = None
    owned_vehicle_id: Optional[str] = None
    vehicle_label: str = Field(min_length=2, max_length=160)
    dealership_id: str = "apex-kerala-01"
    dealership_location: str = "Apex Motors Kochi Service Center"
    service_type: Literal["routine_service", "warranty_claim", "repair", "recall_inspection", "diagnostic"] = "routine_service"
    reported_issue: Optional[str] = Field(None, max_length=1500)
    odometer_km: Optional[int] = Field(None, ge=0, le=2000000)
    preferred_date: str
    preferred_time_slot: str
    consent_given: bool = True


class ServiceAppointmentStatusUpdate(BaseModel):
    status: Literal["pending_confirmation", "confirmed", "in_service", "completed", "cancelled", "rejected"]
    notes: Optional[str] = Field(None, max_length=2000)


@router.post("/vehicles", response_model=APIEnvelope[Dict[str, Any]])
async def register_owned_vehicle(
    payload: OwnedVehicleCreate,
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.register_owned_vehicle(
        db=db,
        dealership_id=payload.dealership_id,
        customer_id=payload.customer_id,
        make=payload.make,
        model=payload.model,
        variant=payload.variant,
        category=payload.category,
        fuel_type=payload.fuel_type,
        registration_number=payload.registration_number,
        vin_masked=payload.vin_masked,
        purchase_date=payload.purchase_date,
        odometer_km=payload.odometer_km,
        last_service_date=payload.last_service_date,
        last_service_km=payload.last_service_km,
        extended_warranty_years=payload.extended_warranty_years,
        notes=payload.notes,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/vehicles", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_customer_owned_vehicles(
    customer_id: str = Query(...),
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    rows = await ownership_service.list_owned_vehicles(
        db=db,
        dealership_id=dealership_id,
        customer_id=customer_id,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.get("/staff/vehicles", response_model=APIEnvelope[List[Dict[str, Any]]])
async def staff_list_owned_vehicles(
    staff: StaffCredential = Depends(require_staff),
    customer_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    rows = await ownership_service.list_owned_vehicles(
        db=db,
        dealership_id=staff.dealership_id,
        customer_id=customer_id,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.patch("/vehicles/{owned_vehicle_id}/odometer", response_model=APIEnvelope[Dict[str, Any]])
async def update_vehicle_odometer(
    owned_vehicle_id: str,
    payload: OdometerUpdate,
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.update_odometer(
        db=db,
        owned_vehicle_id=owned_vehicle_id,
        dealership_id=payload.dealership_id,
        odometer_km=payload.odometer_km,
        last_service_date=payload.last_service_date,
        last_service_km=payload.last_service_km,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/service-schedule", response_model=APIEnvelope[Dict[str, Any]])
async def get_vehicle_service_schedule(
    customer_id: Optional[str] = Query(None),
    vehicle_label: Optional[str] = Query(None),
    category: str = Query("4W"),
    fuel_type: str = Query("Petrol"),
    odometer_km: Optional[int] = Query(None, ge=0),
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.get_service_schedule(
        db=db,
        dealership_id=dealership_id,
        customer_id=customer_id,
        vehicle_label=vehicle_label,
        category=category,
        fuel_type=fuel_type,
        odometer_km=odometer_km,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/warranty", response_model=APIEnvelope[Dict[str, Any]])
async def get_vehicle_warranty(
    customer_id: Optional[str] = Query(None),
    vehicle_label: Optional[str] = Query(None),
    category: str = Query("4W"),
    fuel_type: str = Query("Petrol"),
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.get_warranty_information(
        db=db,
        dealership_id=dealership_id,
        customer_id=customer_id,
        vehicle_label=vehicle_label,
        category=category,
        fuel_type=fuel_type,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.post("/service-appointments/request", response_model=APIEnvelope[Dict[str, Any]])
async def request_service_appointment(
    payload: ServiceAppointmentCreate,
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.request_service_appointment(
        db=db,
        dealership_id=payload.dealership_id,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email,
        customer_id=payload.customer_id,
        owned_vehicle_id=payload.owned_vehicle_id,
        vehicle_label=payload.vehicle_label,
        dealership_location=payload.dealership_location,
        service_type=payload.service_type,
        reported_issue=payload.reported_issue,
        odometer_km=payload.odometer_km,
        preferred_date=payload.preferred_date,
        preferred_time_slot=payload.preferred_time_slot,
        consent_given=payload.consent_given,
        idempotency_key=x_idempotency_key,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/service-appointments/customer", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_customer_service_appointments(
    customer_id: Optional[str] = Query(None),
    customer_phone: Optional[str] = Query(None),
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    if not customer_id and not customer_phone:
        return APIEnvelope[List[Dict[str, Any]]](data=[])
    rows = await ownership_service.list_service_appointments(
        db=db,
        dealership_id=dealership_id,
        customer_id=customer_id,
        customer_phone=customer_phone,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.get("/service-appointments", response_model=APIEnvelope[List[Dict[str, Any]]])
async def staff_list_service_appointments(
    staff: StaffCredential = Depends(require_staff),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
):
    rows = await ownership_service.list_service_appointments(
        db=db,
        dealership_id=staff.dealership_id,
        status_filter=status_filter,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.patch("/service-appointments/{appointment_id}/status", response_model=APIEnvelope[Dict[str, Any]])
async def staff_update_service_appointment(
    appointment_id: str,
    payload: ServiceAppointmentStatusUpdate,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.transition_service_appointment(
        db=db,
        appointment_id=appointment_id,
        dealership_id=staff.dealership_id,
        target_status=payload.status,
        staff_id=staff.staff_id,
        notes=payload.notes,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/staff/customers", response_model=APIEnvelope[List[Dict[str, Any]]])
async def staff_list_customers(
    staff: StaffCredential = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """List verified customers scoped to dealership with owned-vehicle and complaint counts."""
    customers = (
        await db.execute(
            select(Customer)
            .where(Customer.dealership_id == staff.dealership_id)
            .order_by(Customer.created_at.desc())
            .limit(200)
        )
    ).scalars().all()
    ov_rows = (
        await db.execute(
            select(OwnedVehicle.customer_id, func.count(OwnedVehicle.id))
            .where(OwnedVehicle.dealership_id == staff.dealership_id)
            .group_by(OwnedVehicle.customer_id)
        )
    ).all()
    ov_counts = {str(cid): cnt for cid, cnt in ov_rows if cid}
    comp_rows = (
        await db.execute(
            select(CustomerComplaint.customer_id, func.count(CustomerComplaint.id))
            .where(
                CustomerComplaint.dealership_id == staff.dealership_id,
                CustomerComplaint.status.in_(["open", "acknowledged", "investigating", "escalated"]),
            )
            .group_by(CustomerComplaint.customer_id)
        )
    ).all()
    comp_counts = {str(cid): cnt for cid, cnt in comp_rows if cid}
    return APIEnvelope[List[Dict[str, Any]]](
        data=[
            {
                "id": str(c.id),
                "name": c.name,
                "phone": c.phone,
                "email": c.email,
                "preferred_language": c.preferred_language,
                "owned_vehicles_count": ov_counts.get(str(c.id), 0),
                "open_complaints_count": comp_counts.get(str(c.id), 0),
                "created_at": c.created_at.isoformat(),
            }
            for c in customers
        ]
    )

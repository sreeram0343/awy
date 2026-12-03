from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.services.ownership_service import ownership_service

router = APIRouter()


class ComplaintCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=25)
    customer_email: Optional[str] = None
    customer_id: Optional[str] = None
    owned_vehicle_id: Optional[str] = None
    vehicle_label: Optional[str] = Field(None, max_length=160)
    dealership_id: str = "apex-kerala-01"
    category: Literal[
        "service_quality",
        "warranty_dispute",
        "billing",
        "delivery_delay",
        "vehicle_defect",
        "staff_behavior",
        "other",
    ] = "service_quality"
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=8, max_length=3000)


class ComplaintStatusUpdate(BaseModel):
    status: Literal["acknowledged", "investigating", "escalated", "resolved", "closed"]
    resolution_summary: Optional[str] = Field(None, max_length=2500)


@router.post("", response_model=APIEnvelope[Dict[str, Any]])
async def create_customer_complaint(
    payload: ComplaintCreate,
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.create_complaint(
        db=db,
        dealership_id=payload.dealership_id,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email,
        customer_id=payload.customer_id,
        owned_vehicle_id=payload.owned_vehicle_id,
        vehicle_label=payload.vehicle_label,
        category=payload.category,
        severity=payload.severity,
        title=payload.title,
        description=payload.description,
        idempotency_key=x_idempotency_key,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.get("/customer", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_customer_complaints(
    customer_id: Optional[str] = Query(None),
    customer_phone: Optional[str] = Query(None),
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    if not customer_id and not customer_phone:
        return APIEnvelope[List[Dict[str, Any]]](data=[])
    rows = await ownership_service.list_complaints(
        db=db,
        dealership_id=dealership_id,
        customer_id=customer_id,
        customer_phone=customer_phone,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.get("", response_model=APIEnvelope[List[Dict[str, Any]]])
async def staff_list_complaints(
    staff: StaffCredential = Depends(require_staff),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
):
    rows = await ownership_service.list_complaints(
        db=db,
        dealership_id=staff.dealership_id,
        status_filter=status_filter,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=rows)


@router.get("/{complaint_id}", response_model=APIEnvelope[Dict[str, Any]])
async def get_complaint_by_id(
    complaint_id: str,
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.get_complaint(
        db=db,
        complaint_id=complaint_id,
        dealership_id=dealership_id,
    )
    return APIEnvelope[Dict[str, Any]](data=data)


@router.patch("/{complaint_id}/status", response_model=APIEnvelope[Dict[str, Any]])
async def staff_update_complaint_status(
    complaint_id: str,
    payload: ComplaintStatusUpdate,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    data = await ownership_service.transition_complaint(
        db=db,
        complaint_id=complaint_id,
        dealership_id=staff.dealership_id,
        target_status=payload.status,
        staff_id=staff.staff_id,
        resolution_summary=payload.resolution_summary,
    )
    return APIEnvelope[Dict[str, Any]](data=data)

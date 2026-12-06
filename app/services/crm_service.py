import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.agent_ops import AuditLog
from app.models.customer import ConsentRecord, Customer
from app.models.lead import Lead
from app.models.operations import Appointment, FollowUpTask, LeadVehicle
from app.models.variant import Variant
from app.services.catalog_service import catalog_service
from app.services.financial.on_road_price_engine import on_road_price_engine
from app.schemas.lead import LeadCreate, LeadResponse

VALID_LEAD_TRANSITIONS: Dict[str, set[str]] = {
    "created": {"sent", "contacted", "test_drive_booked", "won", "lost"},
    "sent": {"contacted", "test_drive_booked", "won", "lost"},
    "new": {"sent", "contacted", "test_drive_booked", "won", "lost"},
    "contacted": {"test_drive_booked", "won", "lost"},
    "test_drive_booked": {"contacted", "won", "lost"},
    "won": set(),
    "lost": {"contacted"},
}

VALID_APPOINTMENT_TRANSITIONS: Dict[str, set[str]] = {
    "requested": {"pending_confirmation", "confirmed", "cancelled", "rejected"},
    "pending_confirmation": {"confirmed", "cancelled", "rejected"},
    "confirmed": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
    "rejected": set(),
}


class CRMService:
    """Durable, tenant-isolated database service for customers, consent, leads, and appointments."""

    async def _get_or_create_customer(
        self,
        db: AsyncSession,
        dealership_id: str,
        name: str,
        phone: Optional[str],
        email: Optional[str],
        language: str = "en",
    ) -> Customer:
        customer: Optional[Customer] = None
        if phone:
            customer = await db.scalar(
                select(Customer).where(
                    Customer.dealership_id == dealership_id,
                    Customer.phone == phone,
                )
            )
        if customer is None and email:
            customer = await db.scalar(
                select(Customer).where(
                    Customer.dealership_id == dealership_id,
                    Customer.email == email,
                )
            )
        if customer is None:
            customer = Customer(
                dealership_id=dealership_id,
                name=name,
                phone=phone,
                email=email,
                preferred_language=language,
            )
            db.add(customer)
            await db.flush()
        return customer

    @staticmethod
    def _serialize_lead(lead: Lead) -> Dict[str, Any]:
        return {
            "id": str(lead.id),
            "variant_id": str(lead.variant_id or lead.requested_variant_id or uuid.UUID(int=0)),
            "vehicle_name": lead.vehicle_name or "Customer Selected Vehicle",
            "user_name": lead.user_name,
            "user_email": lead.user_email,
            "user_phone": lead.user_phone,
            "state_code": lead.state_code,
            "dealership_id": lead.dealership_id,
            "computed_on_road_price": float(lead.computed_on_road_price),
            "status": lead.status,
            "notes": lead.notes,
            "qualification_score": lead.qualification_score,
            "qualification_reason": lead.qualification_reason,
            "purchase_timeline": lead.purchase_timeline,
            "budget_inr": float(lead.budget_inr) if lead.budget_inr is not None else None,
            "assigned_staff_id": lead.assigned_staff_id,
            "consent_given": lead.consent_given,
            "consent_timestamp": lead.consent_timestamp.isoformat() if lead.consent_timestamp else None,
            "created_at": lead.created_at.isoformat(),
            "updated_at": lead.updated_at.isoformat(),
        }

    @staticmethod
    def _serialize_appointment(apt: Appointment) -> Dict[str, Any]:
        return {
            "id": str(apt.id),
            "dealership_id": apt.dealership_id,
            "lead_id": str(apt.lead_id) if apt.lead_id else None,
            "variant_id": str(apt.variant_id) if apt.variant_id else None,
            "customer_name": apt.customer_name,
            "phone": apt.customer_phone,
            "email": apt.customer_email,
            "vehicle": apt.vehicle_label,
            "dealership": apt.dealership_location,
            "date": apt.preferred_date,
            "time_slot": apt.preferred_time_slot,
            "status": apt.status,
            "notes": apt.notes,
            "sales_executive": apt.assigned_staff_id,
            "created_at": apt.created_at.isoformat(),
            "updated_at": apt.updated_at.isoformat(),
        }

    async def dispatch_lead(
        self,
        db: AsyncSession,
        req: LeadCreate,
        vehicle_name: Optional[str] = None,
        notes: Optional[str] = None,
        qualification_score: Optional[int] = None,
        qualification_reason: Optional[str] = None,
        purchase_timeline: Optional[str] = None,
        budget_inr: Optional[float] = None,
        idempotency_key: Optional[str] = None,
    ) -> LeadResponse:
        if not req.consent_given:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lead dispatch requires explicit user consent (consent_given must be true)",
            )

        if idempotency_key:
            existing = await db.scalar(select(Lead).where(Lead.idempotency_key == idempotency_key))
            if existing is not None:
                if (existing.dealership_id, existing.user_phone, existing.user_email, existing.requested_variant_id) != (
                    req.dealership_id, req.user_phone, req.user_email, req.variant_id
                ):
                    raise HTTPException(409, "Idempotency key already used")
                return LeadResponse(
                    id=existing.id,
                    variant_id=existing.variant_id or existing.requested_variant_id or req.variant_id,
                    user_name=existing.user_name,
                    user_email=existing.user_email,
                    user_phone=existing.user_phone,
                    state_code=existing.state_code,
                    dealership_id=existing.dealership_id,
                    computed_on_road_price=float(existing.computed_on_road_price),
                    status=existing.status,
                    consent_given=existing.consent_given,
                    consent_timestamp=existing.consent_timestamp,
                    created_at=existing.created_at,
                    updated_at=existing.updated_at,
                )

        now = datetime.now(timezone.utc)
        customer = await self._get_or_create_customer(
            db,
            dealership_id=req.dealership_id,
            name=req.user_name,
            phone=req.user_phone,
            email=req.user_email,
        )
        db.add(
            ConsentRecord(
                customer_id=customer.id,
                dealership_id=req.dealership_id,
                purpose="lead_contact",
                granted=True,
                granted_at=now,
                source_channel="api",
            )
        )

        variant = await db.get(Variant, req.variant_id)
        resolved_vehicle_name = vehicle_name
        if variant is not None and not resolved_vehicle_name:
            await db.refresh(variant, attribute_names=["vehicle"])
            resolved_vehicle_name = f"{variant.vehicle.make} {variant.vehicle.model} {variant.name}".strip()

        lead = Lead(
            variant_id=variant.id if variant else None,
            requested_variant_id=req.variant_id,
            customer_id=customer.id,
            vehicle_name=resolved_vehicle_name or "Customer Selected Vehicle",
            user_name=req.user_name,
            user_email=req.user_email,
            user_phone=req.user_phone,
            state_code=req.state_code,
            dealership_id=req.dealership_id,
            computed_on_road_price=req.computed_on_road_price,
            status="sent",
            notes=notes or f"Online inquiry via AWY Voice Agent for State {req.state_code}",
            qualification_score=qualification_score,
            qualification_reason=qualification_reason,
            purchase_timeline=purchase_timeline,
            budget_inr=budget_inr,
            idempotency_key=idempotency_key,
            consent_given=True,
            consent_timestamp=now,
            created_at=now,
            updated_at=now,
        )
        db.add(lead)
        await db.flush()

        if variant is not None:
            db.add(LeadVehicle(lead_id=lead.id, variant_id=variant.id, interest_level="primary"))

        db.add(
            AuditLog(
                dealership_id=req.dealership_id,
                actor_id=str(customer.id),
                actor_type="customer",
                action="lead.dispatched",
                resource_type="lead",
                resource_id=str(lead.id),
                details_json={"state_code": req.state_code, "consent_given": True},
            )
        )
        await db.commit()
        await db.refresh(lead)

        return LeadResponse(
            id=lead.id,
            variant_id=lead.variant_id or lead.requested_variant_id or req.variant_id,
            user_name=lead.user_name,
            user_email=lead.user_email,
            user_phone=lead.user_phone,
            state_code=lead.state_code,
            dealership_id=lead.dealership_id,
            computed_on_road_price=float(lead.computed_on_road_price),
            status=lead.status,
            consent_given=lead.consent_given,
            consent_timestamp=lead.consent_timestamp,
            created_at=lead.created_at,
            updated_at=lead.updated_at,
        )

    async def list_leads(
        self,
        db: AsyncSession,
        dealership_id: str,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        stmt = (
            select(Lead)
            .where(Lead.dealership_id == dealership_id)
            .order_by(Lead.created_at.desc())
        )
        if status_filter:
            stmt = stmt.where(Lead.status == status_filter)
        leads = (await db.execute(stmt)).scalars().all()
        serialized = [self._serialize_lead(l) for l in leads]
        if search:
            s_lower = search.lower()
            serialized = [
                l
                for l in serialized
                if s_lower in l["user_name"].lower()
                or s_lower in l["user_phone"].lower()
                or s_lower in (l.get("vehicle_name") or "").lower()
            ]
        return serialized[offset : offset + limit]

    async def update_lead_status(
        self,
        db: AsyncSession,
        lead_id: str,
        dealership_id: str,
        new_status: str,
        notes: Optional[str],
        staff_id: str,
    ) -> Dict[str, Any]:
        try:
            parsed = uuid.UUID(lead_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Lead not found") from exc

        lead = await db.scalar(
            select(Lead).where(Lead.id == parsed, Lead.dealership_id == dealership_id)
        )
        if lead is None:
            raise HTTPException(status_code=404, detail="Lead not found")

        allowed = VALID_LEAD_TRANSITIONS.get(lead.status, set())
        if new_status != lead.status and new_status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invalid lead status transition from '{lead.status}' to '{new_status}'",
            )

        lead.status = new_status
        if notes is not None:
            lead.notes = notes
        lead.updated_at = datetime.now(timezone.utc)

        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=staff_id,
                actor_type="staff",
                action="lead.status_updated",
                resource_type="lead",
                resource_id=str(lead.id),
                details_json={"status": new_status},
            )
        )
        await db.commit()
        await db.refresh(lead)
        logger.info("crm.lead.updated staff=%s dealership=%s lead=%s", staff_id, dealership_id, lead_id)
        return self._serialize_lead(lead)

    async def check_slot_availability(
        self,
        db: AsyncSession,
        dealership_id: str,
        dealership_location: str,
        preferred_date: str,
        preferred_time_slot: str,
        vehicle_label: str,
    ) -> bool:
        existing = await db.scalar(
            select(Appointment.id).where(
                Appointment.dealership_id == dealership_id,
                Appointment.dealership_location == dealership_location,
                Appointment.preferred_date == preferred_date,
                Appointment.preferred_time_slot == preferred_time_slot,
                Appointment.vehicle_label == vehicle_label,
                Appointment.status.in_(["requested", "pending_confirmation", "confirmed"]),
            )
        )
        return existing is None

    async def create_appointment(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_name: str,
        customer_phone: str,
        customer_email: Optional[str],
        vehicle_model: str,
        dealership_location: str,
        preferred_date: str,
        preferred_time_slot: str,
        notes: Optional[str],
        actor_id: str,
        actor_type: str = "staff",
        lead_id: Optional[uuid.UUID] = None,
        variant_id: Optional[uuid.UUID] = None,
        lead_contact: bool = False,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        if idempotency_key:
            existing = await db.scalar(
                select(Appointment).where(Appointment.idempotency_key == idempotency_key)
            )
            if existing is not None:
                if (existing.dealership_id, existing.customer_phone, existing.customer_email, existing.customer_name,
                    existing.variant_id, existing.preferred_date, existing.preferred_time_slot, existing.dealership_location,
                    existing.vehicle_label, bool(existing.lead_id)) != (
                    dealership_id, customer_phone, customer_email, customer_name, variant_id, preferred_date,
                    preferred_time_slot, dealership_location, vehicle_model, bool(lead_contact or lead_id)
                ):
                    raise HTTPException(409, "Idempotency key already used")
                return self._serialize_appointment(existing)

        if variant_id and actor_type == "customer":
            vehicle = await catalog_service.get_vehicle_by_id(db, str(variant_id), dealership_id)
            if not vehicle or not vehicle["is_active"] or vehicle["id"] != str(variant_id):
                raise HTTPException(422, "Unknown catalog variant")
            vehicle_model = f"{vehicle['make']} {vehicle['model']} {vehicle['variant']}".strip()
        available = await self.check_slot_availability(
            db, dealership_id, dealership_location, preferred_date, preferred_time_slot, vehicle_model
        )
        if not available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Requested test drive slot is already reserved for this vehicle.",
            )

        now = datetime.now(timezone.utc)
        customer = await self._get_or_create_customer(
            db,
            dealership_id=dealership_id,
            name=customer_name,
            phone=customer_phone,
            email=customer_email,
        )
        db.add(
            ConsentRecord(
                customer_id=customer.id,
                dealership_id=dealership_id,
                purpose="appointment_booking",
                granted=True,
                granted_at=now,
                source_channel=actor_type,
            )
        )

        # Appointment consent alone never authorizes a sales follow-up.
        if lead_contact:
            if actor_type != "customer" or not variant_id or not vehicle["ex_showroom_price"]:
                raise HTTPException(422, "A priced catalog variant is required")
            estimate = on_road_price_engine.calculate_on_road_price(
                state_code="KL", category=vehicle["category"], fuel_type="EV" if vehicle["fuel_type"] == "Electric" else vehicle["fuel_type"],
                ex_showroom_price=vehicle["ex_showroom_price"],
            )
            lead_id = uuid.uuid4()
            db.add(ConsentRecord(customer_id=customer.id, dealership_id=dealership_id, purpose="lead_contact",
                                 granted=True, granted_at=now, source_channel=actor_type))
            db.add(Lead(
                id=lead_id, customer_id=customer.id, dealership_id=dealership_id,
                variant_id=variant_id, requested_variant_id=variant_id, vehicle_name=vehicle_model,
                user_name=customer_name, user_email=customer_email or "", user_phone=customer_phone,
                state_code="KL", computed_on_road_price=estimate["total_on_road_price"],
                status="new", consent_given=True, consent_timestamp=now, notes="Requested sales contact with test drive",
            ))
            await db.flush()
            db.add(LeadVehicle(lead_id=lead_id, variant_id=variant_id, interest_level="primary"))

        apt = Appointment(
            dealership_id=dealership_id,
            lead_id=lead_id,
            customer_id=customer.id,
            variant_id=variant_id,
            vehicle_label=vehicle_model,
            customer_name=customer_name,
            customer_phone=customer_phone,
            customer_email=customer_email,
            dealership_location=dealership_location,
            preferred_date=preferred_date,
            preferred_time_slot=preferred_time_slot,
            status="requested",
            notes=notes or "Scheduled via AWY Digital Concierge",
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )
        db.add(apt)

        try:
            await db.flush()
            db.add(
                FollowUpTask(
                    dealership_id=dealership_id,
                    lead_id=lead_id,
                    appointment_id=apt.id,
                    title=f"Confirm test drive for {customer_name} ({vehicle_model})",
                    channel="internal",
                    status="pending",
                    payload_json={
                        "preferred_date": preferred_date,
                        "preferred_time_slot": preferred_time_slot,
                        "vehicle": vehicle_model,
                    },
                )
            )
            db.add(
                AuditLog(
                    dealership_id=dealership_id,
                    actor_id=actor_id,
                    actor_type=actor_type,
                    action="appointment.requested",
                    resource_type="appointment",
                    resource_id=str(apt.id),
                    details_json={
                        "date": preferred_date,
                        "time_slot": preferred_time_slot,
                        "vehicle": vehicle_model,
                    },
                )
            )
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Requested test drive slot is already reserved for this vehicle.",
            ) from exc

        await db.refresh(apt)
        logger.info("crm.appointment.requested actor=%s dealership=%s", actor_id, dealership_id)
        return self._serialize_appointment(apt)

    async def transition_appointment(
        self,
        db: AsyncSession,
        appointment_id: str,
        dealership_id: str,
        target_status: str,
        staff_id: str,
        notes: Optional[str] = None,
        new_date: Optional[str] = None,
        new_time_slot: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            parsed = uuid.UUID(appointment_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Appointment not found") from exc

        apt = await db.scalar(
            select(Appointment).where(
                Appointment.id == parsed, Appointment.dealership_id == dealership_id
            )
        )
        if apt is None:
            raise HTTPException(status_code=404, detail="Appointment not found")

        allowed = VALID_APPOINTMENT_TRANSITIONS.get(apt.status, set())
        if target_status != apt.status and target_status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invalid appointment transition from '{apt.status}' to '{target_status}'",
            )

        if new_date:
            apt.preferred_date = new_date
        if new_time_slot:
            apt.preferred_time_slot = new_time_slot
        apt.status = target_status
        apt.assigned_staff_id = staff_id
        if notes is not None:
            apt.notes = notes
        apt.updated_at = datetime.now(timezone.utc)

        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=staff_id,
                actor_type="staff",
                action=f"appointment.{target_status}",
                resource_type="appointment",
                resource_id=str(apt.id),
                details_json={"status": target_status},
            )
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Rescheduled slot conflicts with an existing active booking.",
            ) from exc
        await db.refresh(apt)
        return self._serialize_appointment(apt)

    async def list_appointments(
        self,
        db: AsyncSession,
        dealership_id: str,
        status_filter: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        stmt = (
            select(Appointment)
            .where(Appointment.dealership_id == dealership_id)
            .order_by(Appointment.created_at.desc())
        )
        if status_filter:
            stmt = stmt.where(Appointment.status == status_filter)
        rows = (await db.execute(stmt)).scalars().all()
        return [self._serialize_appointment(r) for r in rows[offset : offset + limit]]


crm_service = CRMService()

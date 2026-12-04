import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.agent_ops import AuditLog
from app.models.customer import Customer
from app.models.operations import FollowUpTask
from app.models.ownership import CustomerComplaint, OwnedVehicle, ServiceAppointment

VALID_SERVICE_APT_TRANSITIONS: Dict[str, set[str]] = {
    "requested": {"pending_confirmation", "confirmed", "cancelled", "rejected"},
    "pending_confirmation": {"confirmed", "cancelled", "rejected"},
    "confirmed": {"in_service", "completed", "cancelled"},
    "in_service": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
    "rejected": set(),
}

VALID_COMPLAINT_TRANSITIONS: Dict[str, set[str]] = {
    "open": {"acknowledged", "investigating", "escalated", "resolved", "closed"},
    "acknowledged": {"investigating", "escalated", "resolved", "closed"},
    "investigating": {"escalated", "resolved", "closed"},
    "escalated": {"investigating", "resolved", "closed"},
    "resolved": {"closed", "escalated"},
    "closed": set(),
}

SAFETY_CRITICAL_KEYWORDS = (
    "brake fail",
    "brakes failed",
    "no brakes",
    "steering lock",
    "steering fail",
    "airbag warning",
    "smoke from",
    "burning smell",
    "battery fire",
    "thermal",
    "fuel leak",
    "petrol leak",
    "hv warning",
    "high voltage fault",
)

SERVICE_SCHEDULES: Dict[str, Dict[str, Any]] = {
    "4W_ICE": {
        "segment": "Passenger Car (Petrol / Diesel / Hybrid / CNG)",
        "interval_km": 10000,
        "interval_months": 12,
        "first_inspection_km": 1500,
        "first_inspection_months": 2,
        "milestones": [
            {"km": 1500, "months": 2, "label": "1st Free Check-up", "tasks": ["Fluid level check", "Brake & suspension torque inspection", "OBD diagnostic scan"]},
            {"km": 10000, "months": 12, "label": "10,000 km / 1 Year Service", "tasks": ["Engine oil & oil filter replacement", "Air & cabin filter inspection", "Brake pad thickness & tyre rotation"]},
            {"km": 20000, "months": 24, "label": "20,000 km / 2 Year Major Service", "tasks": ["Engine oil & filters", "Wheel alignment & balancing", "Coolant & brake fluid inspection"]},
            {"km": 40000, "months": 48, "label": "40,000 km / 4 Year Periodic Service", "tasks": ["Engine oil, air/cabin/fuel filters", "Spark plug / transmission oil check", "Full suspension & underbody check"]},
        ],
        "source": "AWY Standardized Indian OEM 4W ICE Maintenance Reference (verify owner's manual for trim-specific intervals)",
    },
    "4W_EV": {
        "segment": "Electric Passenger Vehicle (BEV)",
        "interval_km": 15000,
        "interval_months": 12,
        "first_inspection_km": 1500,
        "first_inspection_months": 2,
        "milestones": [
            {"km": 1500, "months": 2, "label": "Initial EV Health Inspection", "tasks": ["BMS diagnostic check", "HV harness visual check", "12V auxiliary battery check"]},
            {"km": 15000, "months": 12, "label": "15,000 km / 1 Year EV Service", "tasks": ["Cabin HEPA/pollen filter", "Battery thermal coolant check", "Regenerative brake pad & caliper cleaning"]},
            {"km": 30000, "months": 24, "label": "30,000 km / 2 Year EV Service", "tasks": ["Reduction gearbox oil check", "HV insulation resistance test", "Brake fluid replacement & wheel alignment"]},
        ],
        "source": "AWY Standardized Indian OEM 4W EV Maintenance Reference (verify OEM EV owner's manual)",
    },
    "2W": {
        "segment": "Motorcycle / Two-Wheeler",
        "interval_km": 5000,
        "interval_months": 6,
        "first_inspection_km": 750,
        "first_inspection_months": 1,
        "milestones": [
            {"km": 750, "months": 1, "label": "1st Running-in Service (750–1,000 km)", "tasks": ["Running-in engine oil & filter change", "Chain slack & lubrication", "Brake & clutch free-play adjustment"]},
            {"km": 5000, "months": 6, "label": "5,000 km / 6 Month Periodic Service", "tasks": ["Engine oil & oil filter", "Chain tension, sprocket & brake pad check", "Air filter & spark plug cleaning"]},
            {"km": 10000, "months": 12, "label": "10,000 km / 12 Month Service", "tasks": ["Oil change, air filter replacement", "Valve clearance inspection", "Fork oil & ABS sensor check"]},
        ],
        "source": "AWY Standardized Indian OEM 2W Maintenance Reference (verify OEM service booklet)",
    },
}

WARRANTY_TERMS: Dict[str, Dict[str, Any]] = {
    "4W_ICE": {
        "standard_warranty_years": 3,
        "standard_warranty_km": 100000,
        "coverage": [
            "Engine & powertrain assembly manufacturing defects",
            "Transmission, differential, and factory ECU hardware",
            "Factory-fitted electricals and HVAC compressor",
        ],
        "exclusions": [
            "Normal wear-and-tear consumables (clutch plates, brake pads, tyres, wiper blades, bulbs)",
            "Damage due to skipped scheduled services, fuel adulteration, or accident/flood water ingress",
            "Unauthorized aftermarket wiring or ECU tampering",
        ],
        "source": "Indian 4W Standard OEM Warranty Framework (typically 3 years / 1,00,000 km)",
    },
    "4W_EV": {
        "standard_warranty_years": 3,
        "standard_warranty_km": 125000,
        "hv_battery_warranty_years": 8,
        "hv_battery_warranty_km": 160000,
        "coverage": [
            "High-voltage lithium battery pack & traction motor (typically 8 years / 1,60,000 km per OEM terms)",
            "On-board charger, BMS controller, and DC-DC converter",
            "Vehicle body electricals & drivetrain (typically 3 years / 1,25,000 km)",
        ],
        "exclusions": [
            "12V auxiliary battery past prorated term, tyres, brake pads, and wiper consumables",
            "Submersion damage beyond IP rating or use of uncertified high-voltage adapters",
        ],
        "source": "Indian 4W EV Standard OEM Warranty Framework (verify exact OEM certificate)",
    },
    "2W": {
        "standard_warranty_years": 3,
        "standard_warranty_km": 30000,
        "coverage": [
            "Engine block, gearbox internals, fuel injector, and ABS modulator",
            "Frame chassis structural welds and OEM digital cluster",
        ],
        "exclusions": [
            "Drive chain/sprocket kit, clutch plates, brake pads, tyres, and battery past OEM prorata period",
            "Competition use or skipped running-in/periodic oil changes",
        ],
        "source": "Indian 2W Standard OEM Warranty Framework (verify OEM booklet; some OEMs offer 5 yr / 75,000 km)",
    },
}


class OwnershipService:
    """Persistent customer vehicle ownership, maintenance, warranty, service booking, and complaint service."""

    @staticmethod
    def _segment_key(category: str, fuel_type: str) -> str:
        if (category or "").upper() == "2W" or "motorcycle" in (category or "").lower():
            return "2W"
        if (fuel_type or "").lower() in {"ev", "electric"}:
            return "4W_EV"
        return "4W_ICE"

    @staticmethod
    def is_safety_critical(text: str) -> bool:
        low = (text or "").lower()
        return any(kw in low for kw in SAFETY_CRITICAL_KEYWORDS)

    @staticmethod
    def _parse_iso_date(raw: Optional[str]) -> Optional[date]:
        if not raw:
            return None
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None

    def compute_next_service(
        self,
        category: str,
        fuel_type: str,
        odometer_km: int,
        last_service_date: Optional[str],
        last_service_km: Optional[int],
        purchase_date: Optional[str],
    ) -> Dict[str, Any]:
        seg = self._segment_key(category, fuel_type)
        sched = SERVICE_SCHEDULES[seg]
        interval_km = sched["interval_km"]
        interval_months = sched["interval_months"]
        first_km = sched["first_inspection_km"]
        first_months = sched["first_inspection_months"]

        if last_service_km is None and odometer_km < first_km:
            next_km = first_km
            base_date = self._parse_iso_date(purchase_date) or date.today()
            next_date = (base_date + timedelta(days=first_months * 30)).isoformat()
            reason = f"First running-in / initial inspection due at {first_km:,} km or {first_months} months from purchase."
        else:
            if last_service_km is not None and last_service_km <= first_km and odometer_km < interval_km:
                next_km = interval_km
            else:
                anchor_km = last_service_km if last_service_km is not None else (odometer_km // interval_km) * interval_km
                next_km = max(anchor_km + interval_km, ((odometer_km // interval_km) + 1) * interval_km)
            base_date = self._parse_iso_date(last_service_date) or self._parse_iso_date(purchase_date) or date.today()
            next_date = (base_date + timedelta(days=interval_months * 30)).isoformat()
            reason = f"Periodic service every {interval_km:,} km or {interval_months} months."

        remaining_km = next_km - odometer_km
        overdue = remaining_km <= 0
        return {
            "segment": seg,
            "next_service_due_km": next_km,
            "next_service_due_date": next_date,
            "remaining_km": remaining_km,
            "is_overdue": overdue,
            "guidance": reason,
        }

    @staticmethod
    def _serialize_owned_vehicle(v: OwnedVehicle) -> Dict[str, Any]:
        return {
            "id": str(v.id),
            "dealership_id": v.dealership_id,
            "customer_id": str(v.customer_id),
            "make": v.make,
            "model": v.model,
            "variant": v.variant,
            "category": v.category,
            "fuel_type": v.fuel_type,
            "registration_number": v.registration_number,
            "vin_masked": v.vin_masked,
            "purchase_date": v.purchase_date,
            "odometer_km": v.odometer_km,
            "last_service_date": v.last_service_date,
            "last_service_km": v.last_service_km,
            "next_service_due_km": v.next_service_due_km,
            "next_service_due_date": v.next_service_due_date,
            "warranty_expiry_date": v.warranty_expiry_date,
            "warranty_km_limit": v.warranty_km_limit,
            "extended_warranty_years": v.extended_warranty_years,
            "notes": v.notes,
            "created_at": v.created_at.isoformat(),
        }

    @staticmethod
    def _serialize_service_appointment(a: ServiceAppointment) -> Dict[str, Any]:
        return {
            "id": str(a.id),
            "dealership_id": a.dealership_id,
            "customer_id": str(a.customer_id) if a.customer_id else None,
            "owned_vehicle_id": str(a.owned_vehicle_id) if a.owned_vehicle_id else None,
            "vehicle_label": a.vehicle_label,
            "customer_name": a.customer_name,
            "customer_phone": a.customer_phone,
            "customer_email": a.customer_email,
            "dealership_location": a.dealership_location,
            "service_type": a.service_type,
            "reported_issue": a.reported_issue,
            "odometer_km": a.odometer_km,
            "preferred_date": a.preferred_date,
            "preferred_time_slot": a.preferred_time_slot,
            "status": a.status,
            "notes": a.notes,
            "created_at": a.created_at.isoformat(),
        }

    @staticmethod
    def _serialize_complaint(c: CustomerComplaint) -> Dict[str, Any]:
        return {
            "id": str(c.id),
            "dealership_id": c.dealership_id,
            "customer_id": str(c.customer_id) if c.customer_id else None,
            "owned_vehicle_id": str(c.owned_vehicle_id) if c.owned_vehicle_id else None,
            "customer_name": c.customer_name,
            "customer_phone": c.customer_phone,
            "vehicle_label": c.vehicle_label,
            "category": c.category,
            "severity": c.severity,
            "title": c.title,
            "description": c.description,
            "status": c.status,
            "resolution_summary": c.resolution_summary,
            "escalated_to_manager": c.escalated_to_manager,
            "created_at": c.created_at.isoformat(),
            "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        }

    async def _resolve_customer(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str],
        name: str,
        phone: Optional[str],
        email: Optional[str],
    ) -> Customer:
        customer: Optional[Customer] = None
        if customer_id:
            try:
                parsed = uuid.UUID(customer_id)
                customer = await db.scalar(
                    select(Customer).where(Customer.id == parsed, Customer.dealership_id == dealership_id)
                )
            except ValueError:
                customer = None
        if customer is None and phone:
            customer = await db.scalar(
                select(Customer).where(Customer.dealership_id == dealership_id, Customer.phone == phone)
            )
        if customer is None and email:
            customer = await db.scalar(
                select(Customer).where(Customer.dealership_id == dealership_id, Customer.email == email)
            )
        if customer is None:
            customer = Customer(
                dealership_id=dealership_id,
                name=name,
                phone=phone,
                email=email,
            )
            db.add(customer)
            await db.flush()
        return customer

    async def register_owned_vehicle(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: str,
        make: str,
        model: str,
        variant: str = "Standard",
        category: str = "4W",
        fuel_type: str = "Petrol",
        registration_number: Optional[str] = None,
        vin_masked: Optional[str] = None,
        purchase_date: Optional[str] = None,
        odometer_km: int = 0,
        last_service_date: Optional[str] = None,
        last_service_km: Optional[int] = None,
        extended_warranty_years: int = 0,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            cust_uuid = uuid.UUID(customer_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Valid customer_id UUID is required.") from exc

        customer = await db.scalar(
            select(Customer).where(Customer.id == cust_uuid, Customer.dealership_id == dealership_id)
        )
        if customer is None:
            raise HTTPException(status_code=404, detail="Verified customer profile not found.")

        calc = self.compute_next_service(
            category=category,
            fuel_type=fuel_type,
            odometer_km=odometer_km,
            last_service_date=last_service_date,
            last_service_km=last_service_km,
            purchase_date=purchase_date,
        )
        seg = calc["segment"]
        w_terms = WARRANTY_TERMS[seg]
        total_warranty_years = w_terms["standard_warranty_years"] + max(0, extended_warranty_years)
        p_date = self._parse_iso_date(purchase_date) or date.today()
        warranty_expiry = (p_date + timedelta(days=total_warranty_years * 365)).isoformat()

        owned = OwnedVehicle(
            dealership_id=dealership_id,
            customer_id=customer.id,
            make=make.strip(),
            model=model.strip(),
            variant=variant.strip() or "Standard",
            category="2W" if category.upper() == "2W" else "4W",
            fuel_type=fuel_type.strip() or "Petrol",
            registration_number=registration_number.strip().upper() if registration_number else None,
            vin_masked=vin_masked.strip() if vin_masked else None,
            purchase_date=p_date.isoformat(),
            odometer_km=max(0, odometer_km),
            last_service_date=last_service_date,
            last_service_km=last_service_km,
            next_service_due_km=calc["next_service_due_km"],
            next_service_due_date=calc["next_service_due_date"],
            warranty_expiry_date=warranty_expiry,
            warranty_km_limit=w_terms["standard_warranty_km"],
            extended_warranty_years=max(0, extended_warranty_years),
            notes=notes,
        )
        db.add(owned)
        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=str(customer.id),
                actor_type="customer",
                action="owned_vehicle.register",
                resource_type="owned_vehicle",
                resource_id=f"{make} {model}",
                details_json={"odometer_km": odometer_km, "category": owned.category},
            )
        )
        await db.commit()
        await db.refresh(owned)
        return self._serialize_owned_vehicle(owned)

    async def list_owned_vehicles(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        stmt = select(OwnedVehicle).where(OwnedVehicle.dealership_id == dealership_id)
        if customer_id:
            try:
                cust_uuid = uuid.UUID(customer_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid customer_id UUID.") from exc
            stmt = stmt.where(OwnedVehicle.customer_id == cust_uuid)
        stmt = stmt.order_by(OwnedVehicle.created_at.desc())
        rows = (await db.execute(stmt)).scalars().all()
        return [self._serialize_owned_vehicle(r) for r in rows]

    async def update_odometer(
        self,
        db: AsyncSession,
        owned_vehicle_id: str,
        dealership_id: str,
        odometer_km: int,
        last_service_date: Optional[str] = None,
        last_service_km: Optional[int] = None,
    ) -> Dict[str, Any]:
        try:
            ov_uuid = uuid.UUID(owned_vehicle_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Owned vehicle not found.") from exc

        ov = await db.scalar(
            select(OwnedVehicle).where(OwnedVehicle.id == ov_uuid, OwnedVehicle.dealership_id == dealership_id)
        )
        if ov is None:
            raise HTTPException(status_code=404, detail="Owned vehicle not found.")

        ov.odometer_km = max(ov.odometer_km, odometer_km)
        if last_service_date:
            ov.last_service_date = last_service_date
        if last_service_km is not None:
            ov.last_service_km = last_service_km

        calc = self.compute_next_service(
            category=ov.category,
            fuel_type=ov.fuel_type,
            odometer_km=ov.odometer_km,
            last_service_date=ov.last_service_date,
            last_service_km=ov.last_service_km,
            purchase_date=ov.purchase_date,
        )
        ov.next_service_due_km = calc["next_service_due_km"]
        ov.next_service_due_date = calc["next_service_due_date"]
        ov.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(ov)
        return self._serialize_owned_vehicle(ov)

    async def get_service_schedule(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str] = None,
        vehicle_label: Optional[str] = None,
        category: str = "4W",
        fuel_type: str = "Petrol",
        odometer_km: Optional[int] = None,
    ) -> Dict[str, Any]:
        owned: Optional[OwnedVehicle] = None
        if customer_id:
            try:
                cust_uuid = uuid.UUID(customer_id)
                owned = await db.scalar(
                    select(OwnedVehicle)
                    .where(OwnedVehicle.customer_id == cust_uuid, OwnedVehicle.dealership_id == dealership_id)
                    .order_by(OwnedVehicle.created_at.desc())
                    .limit(1)
                )
            except ValueError:
                owned = None

        eff_cat = owned.category if owned else category
        eff_fuel = owned.fuel_type if owned else fuel_type
        eff_odo = odometer_km if odometer_km is not None else (owned.odometer_km if owned else 0)
        eff_label = (
            f"{owned.make} {owned.model} {owned.variant}".strip()
            if owned
            else (vehicle_label or f"{eff_cat} ({eff_fuel})")
        )

        calc = self.compute_next_service(
            category=eff_cat,
            fuel_type=eff_fuel,
            odometer_km=eff_odo,
            last_service_date=owned.last_service_date if owned else None,
            last_service_km=owned.last_service_km if owned else None,
            purchase_date=owned.purchase_date if owned else None,
        )
        sched = SERVICE_SCHEDULES[calc["segment"]]
        return {
            "vehicle_label": eff_label,
            "owned_vehicle_id": str(owned.id) if owned else None,
            "odometer_km": eff_odo,
            "segment": sched["segment"],
            "next_service_due_km": calc["next_service_due_km"],
            "next_service_due_date": calc["next_service_due_date"],
            "remaining_km": calc["remaining_km"],
            "is_overdue": calc["is_overdue"],
            "guidance": calc["guidance"],
            "milestones": sched["milestones"],
            "recall_notice": "No active recall campaign stored locally for this record; verify live OEM VIN recall bulletins with your authorized service center.",
            "verified_source": sched["source"],
        }

    async def get_warranty_information(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str] = None,
        vehicle_label: Optional[str] = None,
        category: str = "4W",
        fuel_type: str = "Petrol",
    ) -> Dict[str, Any]:
        owned: Optional[OwnedVehicle] = None
        if customer_id:
            try:
                cust_uuid = uuid.UUID(customer_id)
                owned = await db.scalar(
                    select(OwnedVehicle)
                    .where(OwnedVehicle.customer_id == cust_uuid, OwnedVehicle.dealership_id == dealership_id)
                    .order_by(OwnedVehicle.created_at.desc())
                    .limit(1)
                )
            except ValueError:
                owned = None

        eff_cat = owned.category if owned else category
        eff_fuel = owned.fuel_type if owned else fuel_type
        seg = self._segment_key(eff_cat, eff_fuel)
        terms = WARRANTY_TERMS[seg]
        return {
            "vehicle_label": (
                f"{owned.make} {owned.model} {owned.variant}".strip()
                if owned
                else (vehicle_label or f"{eff_cat} ({eff_fuel})")
            ),
            "owned_vehicle_id": str(owned.id) if owned else None,
            "warranty_expiry_date": owned.warranty_expiry_date if owned else None,
            "warranty_km_limit": owned.warranty_km_limit if owned else terms["standard_warranty_km"],
            "extended_warranty_years": owned.extended_warranty_years if owned else 0,
            "standard_warranty_years": terms["standard_warranty_years"],
            "hv_battery_warranty_years": terms.get("hv_battery_warranty_years"),
            "hv_battery_warranty_km": terms.get("hv_battery_warranty_km"),
            "coverage": terms["coverage"],
            "exclusions": terms["exclusions"],
            "verified_source": terms["source"],
        }

    async def request_service_appointment(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_name: str,
        customer_phone: str,
        vehicle_label: str,
        preferred_date: str,
        preferred_time_slot: str,
        service_type: str = "routine_service",
        reported_issue: Optional[str] = None,
        odometer_km: Optional[int] = None,
        dealership_location: str = "Apex Motors Kochi Service Center",
        customer_email: Optional[str] = None,
        customer_id: Optional[str] = None,
        owned_vehicle_id: Optional[str] = None,
        consent_given: bool = True,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not consent_given:
            raise HTTPException(
                status_code=400,
                detail="Customer consent is required to coordinate a dealership service request.",
            )
        if idempotency_key:
            existing = await db.scalar(
                select(ServiceAppointment).where(ServiceAppointment.idempotency_key == idempotency_key)
            )
            if existing is not None:
                return self._serialize_service_appointment(existing)

        customer = await self._resolve_customer(
            db=db,
            dealership_id=dealership_id,
            customer_id=customer_id,
            name=customer_name,
            phone=customer_phone,
            email=customer_email,
        )

        ov_uuid: Optional[uuid.UUID] = None
        if owned_vehicle_id:
            try:
                ov_uuid = uuid.UUID(owned_vehicle_id)
            except ValueError:
                ov_uuid = None

        safety_alert = self.is_safety_critical(reported_issue or "")
        initial_status = "pending_confirmation"
        notes = (
            "URGENT SAFETY ESCALATION: Customer reported safety-critical symptoms; prioritize service engineer inspection before driving."
            if safety_alert
            else None
        )

        apt = ServiceAppointment(
            dealership_id=dealership_id,
            customer_id=customer.id,
            owned_vehicle_id=ov_uuid,
            vehicle_label=vehicle_label.strip(),
            customer_name=customer_name.strip(),
            customer_phone=customer_phone.strip(),
            customer_email=customer_email.strip() if customer_email else None,
            dealership_location=dealership_location.strip(),
            service_type=service_type,
            reported_issue=reported_issue,
            odometer_km=odometer_km,
            preferred_date=preferred_date,
            preferred_time_slot=preferred_time_slot,
            status=initial_status,
            notes=notes,
            idempotency_key=idempotency_key,
        )
        db.add(apt)
        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=customer_phone,
                actor_type="customer",
                action="service_appointment.request",
                resource_type="service_appointment",
                resource_id=f"{preferred_date}:{preferred_time_slot}",
                details_json={"service_type": service_type, "safety_alert": safety_alert},
            )
        )
        try:
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active service request already exists for this vehicle and time slot.",
            ) from exc

        await db.refresh(apt)
        res = self._serialize_service_appointment(apt)
        res["safety_escalation"] = safety_alert
        return res

    async def list_service_appointments(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str] = None,
        customer_phone: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        stmt = select(ServiceAppointment).where(ServiceAppointment.dealership_id == dealership_id)
        if customer_id:
            try:
                stmt = stmt.where(ServiceAppointment.customer_id == uuid.UUID(customer_id))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid customer_id UUID.") from exc
        if customer_phone:
            stmt = stmt.where(ServiceAppointment.customer_phone == customer_phone)
        if status_filter:
            stmt = stmt.where(ServiceAppointment.status == status_filter)
        stmt = stmt.order_by(ServiceAppointment.created_at.desc())
        rows = (await db.execute(stmt)).scalars().all()
        return [self._serialize_service_appointment(r) for r in rows]

    async def transition_service_appointment(
        self,
        db: AsyncSession,
        appointment_id: str,
        dealership_id: str,
        target_status: str,
        staff_id: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            apt_uuid = uuid.UUID(appointment_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Service appointment not found.") from exc

        apt = await db.scalar(
            select(ServiceAppointment).where(
                ServiceAppointment.id == apt_uuid,
                ServiceAppointment.dealership_id == dealership_id,
            )
        )
        if apt is None:
            raise HTTPException(status_code=404, detail="Service appointment not found.")

        allowed = VALID_SERVICE_APT_TRANSITIONS.get(apt.status, set())
        if target_status != apt.status and target_status not in allowed:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot transition service appointment from '{apt.status}' to '{target_status}'.",
            )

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
                action=f"service_appointment.{target_status}",
                resource_type="service_appointment",
                resource_id=str(apt.id),
            )
        )
        await db.commit()
        await db.refresh(apt)
        return self._serialize_service_appointment(apt)

    async def create_complaint(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_name: str,
        customer_phone: str,
        title: str,
        description: str,
        category: str = "service_quality",
        severity: str = "medium",
        vehicle_label: Optional[str] = None,
        customer_email: Optional[str] = None,
        customer_id: Optional[str] = None,
        owned_vehicle_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        if idempotency_key:
            existing = await db.scalar(
                select(CustomerComplaint).where(CustomerComplaint.idempotency_key == idempotency_key)
            )
            if existing is not None:
                return self._serialize_complaint(existing)

        customer = await self._resolve_customer(
            db=db,
            dealership_id=dealership_id,
            customer_id=customer_id,
            name=customer_name,
            phone=customer_phone,
            email=customer_email,
        )

        ov_uuid: Optional[uuid.UUID] = None
        if owned_vehicle_id:
            try:
                ov_uuid = uuid.UUID(owned_vehicle_id)
            except ValueError:
                ov_uuid = None

        eff_severity = severity if severity in {"low", "medium", "high", "critical"} else "medium"
        if self.is_safety_critical(description):
            eff_severity = "critical"

        escalated = eff_severity in {"high", "critical"}
        initial_status = "escalated" if escalated else "open"

        complaint = CustomerComplaint(
            dealership_id=dealership_id,
            customer_id=customer.id,
            owned_vehicle_id=ov_uuid,
            customer_name=customer_name.strip(),
            customer_phone=customer_phone.strip(),
            customer_email=customer_email.strip() if customer_email else None,
            vehicle_label=vehicle_label.strip() if vehicle_label else None,
            category=category,
            severity=eff_severity,
            title=title.strip(),
            description=description.strip(),
            status=initial_status,
            escalated_to_manager=escalated,
            idempotency_key=idempotency_key,
        )
        db.add(complaint)
        await db.flush()

        # Notify authorized dealership staff via persistent internal follow-up task
        db.add(
            FollowUpTask(
                dealership_id=dealership_id,
                channel="internal",
                title=f"[{eff_severity.upper()}] Customer Complaint: {title.strip()[:120]}",
                payload_json={
                    "task_type": "complaint_resolution",
                    "customer_id": str(customer.id),
                    "complaint_id": str(complaint.id),
                    "customer_name": customer_name.strip(),
                    "customer_phone": customer_phone.strip(),
                    "category": category,
                    "severity": eff_severity,
                    "escalated_to_manager": escalated,
                },
                status="pending",
            )
        )
        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=customer_phone,
                actor_type="customer",
                action="complaint.created",
                resource_type="customer_complaint",
                resource_id=str(complaint.id),
                details_json={"category": category, "severity": eff_severity, "escalated": escalated},
            )
        )
        await db.commit()
        await db.refresh(complaint)
        logger.info("Persisted complaint %s (severity=%s, status=%s)", complaint.id, eff_severity, initial_status)
        return self._serialize_complaint(complaint)

    async def list_complaints(
        self,
        db: AsyncSession,
        dealership_id: str,
        customer_id: Optional[str] = None,
        customer_phone: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        stmt = select(CustomerComplaint).where(CustomerComplaint.dealership_id == dealership_id)
        if customer_id:
            try:
                stmt = stmt.where(CustomerComplaint.customer_id == uuid.UUID(customer_id))
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Invalid customer_id UUID.") from exc
        if customer_phone:
            stmt = stmt.where(CustomerComplaint.customer_phone == customer_phone)
        if status_filter:
            stmt = stmt.where(CustomerComplaint.status == status_filter)
        stmt = stmt.order_by(CustomerComplaint.created_at.desc())
        rows = (await db.execute(stmt)).scalars().all()
        return [self._serialize_complaint(r) for r in rows]

    async def get_complaint(
        self,
        db: AsyncSession,
        complaint_id: str,
        dealership_id: str,
    ) -> Dict[str, Any]:
        try:
            cid = uuid.UUID(complaint_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Complaint not found.") from exc
        c = await db.scalar(
            select(CustomerComplaint).where(
                CustomerComplaint.id == cid,
                CustomerComplaint.dealership_id == dealership_id,
            )
        )
        if c is None:
            raise HTTPException(status_code=404, detail="Complaint not found.")
        return self._serialize_complaint(c)

    async def transition_complaint(
        self,
        db: AsyncSession,
        complaint_id: str,
        dealership_id: str,
        target_status: str,
        staff_id: str,
        resolution_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            cid = uuid.UUID(complaint_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Complaint not found.") from exc
        c = await db.scalar(
            select(CustomerComplaint).where(
                CustomerComplaint.id == cid,
                CustomerComplaint.dealership_id == dealership_id,
            )
        )
        if c is None:
            raise HTTPException(status_code=404, detail="Complaint not found.")

        allowed = VALID_COMPLAINT_TRANSITIONS.get(c.status, set())
        if target_status != c.status and target_status not in allowed:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot transition complaint from '{c.status}' to '{target_status}'.",
            )

        c.status = target_status
        c.assigned_staff_id = staff_id
        if target_status == "escalated":
            c.escalated_to_manager = True
        if resolution_summary is not None:
            c.resolution_summary = resolution_summary
        if target_status in {"resolved", "closed"}:
            c.resolved_at = datetime.now(timezone.utc)
        c.updated_at = datetime.now(timezone.utc)

        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=staff_id,
                actor_type="staff",
                action=f"complaint.{target_status}",
                resource_type="customer_complaint",
                resource_id=str(c.id),
            )
        )
        await db.commit()
        await db.refresh(c)
        return self._serialize_complaint(c)


ownership_service = OwnershipService()

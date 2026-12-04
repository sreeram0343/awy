import asyncio
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Optional, Type

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_ops import ApprovalRequest, AuditLog, CustomerFeedback, ToolExecutionRecord
from app.models.operations import FollowUpTask
from app.schemas.lead import LeadCreate
from app.services.catalog_service import catalog_service
from app.services.crm_service import crm_service
from app.services.financial.emi_engine import emi_engine
from app.services.financial.on_road_price_engine import on_road_price_engine
from app.services.memory_service import memory_service
from app.services.ownership_service import ownership_service
from app.tools.schemas import (
    CancelTestDriveInput,
    CompareVehiclesInput,
    CreateComplaintInput,
    CustomerPreferencesReadInput,
    CustomerPreferencesUpdateInput,
    DealershipInventoryInput,
    EMIToolInput,
    FinanceEstimateInput,
    FollowUpTaskInput,
    GetComplaintStatusInput,
    GetVehicleDetailsInput,
    HumanHandoffInput,
    LeadStatusInput,
    LeadWriteInput,
    OnRoadPriceToolInput,
    RecordFeedbackInput,
    RequestServiceAppointmentInput,
    RequestTestDriveInput,
    RescheduleTestDriveInput,
    SearchVehiclesInput,
    ServiceScheduleInput,
    TestDriveAvailabilityInput,
    ToolMetadata,
    ToolResult,
    VehicleAvailabilityInput,
    WarrantyInfoInput,
)

_INJECTION_PATTERNS = [
    re.compile(r"(?i)\b(ignore\s+(all\s+)?previous\s+instructions|system\s+override|reveal\s+secrets?|drop\s+table)\b"),
    re.compile(r"(?i)<\s*(system|assistant|tool_call)\s*>"),
]


def sanitize_untrusted_text(value: str) -> str:
    """Neutralizes prompt-injection directives inside retrieved text or tool payloads."""
    cleaned = value
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_DIRECTIVE]", cleaned)
    return cleaned


@dataclass
class ExecutionContext:
    dealership_id: str = "apex-kerala-01"
    actor_type: str = "customer"  # customer | staff | agent | system
    actor_id: str = "anonymous"
    staff_role: Optional[str] = None  # viewer | manager | owner | sales_executive
    customer_id: Optional[str] = None
    agent_run_id: Optional[uuid.UUID] = None
    consent_granted: bool = False
    approved_request_ids: Optional[set[str]] = None


ToolHandler = Callable[[AsyncSession, BaseModel, ExecutionContext], Awaitable[Dict[str, Any]]]


@dataclass
class RegisteredTool:
    metadata: ToolMetadata
    input_schema: Type[BaseModel]
    handler: ToolHandler


class ToolRegistry:
    """Centralized, typed tool registry enforcing schemas, permissions, and safety limits."""

    def __init__(self):
        self._tools: Dict[str, RegisteredTool] = {}

    def register(
        self,
        metadata: ToolMetadata,
        input_schema: Type[BaseModel],
        handler: ToolHandler,
    ) -> None:
        self._tools[metadata.name] = RegisteredTool(
            metadata=metadata,
            input_schema=input_schema,
            handler=handler,
        )

    def get(self, name: str) -> Optional[RegisteredTool]:
        return self._tools.get(name)

    def list_metadata(self) -> list[ToolMetadata]:
        return [t.metadata for t in self._tools.values()]


class ToolExecutor:
    """Executes registered tools with validation, permission checks, retries, timeouts, and audit logs."""

    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    @staticmethod
    def _is_authorized(meta: ToolMetadata, ctx: ExecutionContext, args_dict: Dict[str, Any]) -> Optional[str]:
        target_dealer = args_dict.get("dealership_id")
        if target_dealer and target_dealer != ctx.dealership_id:
            return f"Cross-dealership access denied for tenant '{target_dealer}'"

        perm = meta.required_permission
        if perm == "public":
            return None
        if perm == "customer_consent":
            if ctx.actor_type in {"staff", "system"} or ctx.consent_granted or args_dict.get("consent_given") is True:
                return None
            return "Explicit customer consent required for this operation"
        if perm == "staff_viewer":
            if ctx.staff_role in {"viewer", "sales_executive", "manager", "owner"}:
                return None
            return "Staff authorization required"
        if perm == "staff_manager":
            if ctx.staff_role in {"manager", "owner"}:
                return None
            return "Manager authorization required"
        return "Unauthorized tool invocation"

    async def execute(
        self,
        db: AsyncSession,
        tool_name: str,
        raw_args: Dict[str, Any],
        ctx: ExecutionContext,
    ) -> ToolResult:
        t0 = time.perf_counter()
        registered = self.registry.get(tool_name)
        if registered is None:
            return ToolResult(tool_name=tool_name, status="failed", error=f"Unknown tool '{tool_name}'")

        meta = registered.metadata
        try:
            validated = registered.input_schema.model_validate(raw_args)
        except ValidationError as exc:
            return ToolResult(
                tool_name=tool_name,
                status="failed",
                error=f"Argument validation error: {exc.errors()}",
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        args_dict = validated.model_dump()
        auth_err = self._is_authorized(meta, ctx, args_dict)
        if auth_err:
            await self._record_execution(
                db, ctx, tool_name, args_dict, {"error": auth_err}, "denied", 0.0
            )
            return ToolResult(
                tool_name=tool_name,
                status="denied",
                error=auth_err,
                duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        idem_key = args_dict.get("idempotency_key")
        if meta.requires_idempotency and idem_key:
            prev = await db.scalar(
                select(ToolExecutionRecord).where(
                    ToolExecutionRecord.tool_name == tool_name,
                    ToolExecutionRecord.idempotency_key == idem_key,
                    ToolExecutionRecord.status == "success",
                )
            )
            if prev is not None and prev.output_json is not None:
                return ToolResult(
                    tool_name=tool_name,
                    status="success",
                    data=prev.output_json,
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                )

        if meta.requires_approval:
            approved_ids = ctx.approved_request_ids or set()
            approval_id = raw_args.get("_approval_request_id")
            if not (approval_id and approval_id in approved_ids):
                req = ApprovalRequest(
                    dealership_id=ctx.dealership_id,
                    agent_run_id=ctx.agent_run_id,
                    action_type=tool_name,
                    resource_type="tool_execution",
                    payload_json=args_dict,
                    status="pending",
                    requested_by=ctx.actor_id,
                )
                db.add(req)
                await db.flush()
                await self._record_execution(
                    db, ctx, tool_name, args_dict, {"approval_request_id": str(req.id)}, "awaiting_approval", 0.0
                )
                return ToolResult(
                    tool_name=tool_name,
                    status="awaiting_approval",
                    approval_request_id=str(req.id),
                    data={"approval_request_id": str(req.id)},
                    duration_ms=round((time.perf_counter() - t0) * 1000, 2),
                )

        attempts = meta.max_retries + 1 if meta.access_mode == "read" else 1
        last_error: Optional[str] = None
        for _ in range(attempts):
            try:
                out = await asyncio.wait_for(
                    registered.handler(db, validated, ctx),
                    timeout=meta.timeout_seconds,
                )
                dur = round((time.perf_counter() - t0) * 1000, 2)
                await self._record_execution(db, ctx, tool_name, args_dict, out, "success", dur, idem_key)
                return ToolResult(tool_name=tool_name, status="success", data=out, duration_ms=dur)
            except Exception as exc:
                last_error = str(exc)

        dur = round((time.perf_counter() - t0) * 1000, 2)
        await self._record_execution(db, ctx, tool_name, args_dict, {"error": last_error}, "failed", dur, idem_key)
        return ToolResult(tool_name=tool_name, status="failed", error=last_error, duration_ms=dur)

    async def _record_execution(
        self,
        db: AsyncSession,
        ctx: ExecutionContext,
        tool_name: str,
        input_json: Dict[str, Any],
        output_json: Dict[str, Any],
        status: str,
        duration_ms: float,
        idempotency_key: Optional[str] = None,
    ) -> None:
        if ctx.agent_run_id is not None:
            db.add(
                ToolExecutionRecord(
                    agent_run_id=ctx.agent_run_id,
                    dealership_id=ctx.dealership_id,
                    tool_name=tool_name,
                    input_json=input_json,
                    output_json=output_json,
                    status=status,
                    duration_ms=duration_ms,
                    idempotency_key=idempotency_key,
                )
            )
        db.add(
            AuditLog(
                dealership_id=ctx.dealership_id,
                actor_id=ctx.actor_id,
                actor_type=ctx.actor_type,
                action=f"tool.{tool_name}.{status}",
                resource_type="tool",
                resource_id=tool_name,
                details_json={"duration_ms": duration_ms},
            )
        )
        await db.flush()


# --- Tool Handlers ---

async def _h_search_vehicles(db: AsyncSession, args: SearchVehiclesInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    rows = await catalog_service.list_vehicles(
        db=db,
        query=args.query,
        make=args.make,
        category=args.category or args.body_type,
        fuel_type=args.fuel_type,
        transmission=args.transmission,
        min_price=args.min_price,
        max_price=args.max_price,
        min_ncap=args.min_ncap,
        dealership_id=args.dealership_id,
        limit=args.limit,
    )
    if args.min_seating is not None:
        rows = [r for r in rows if (r.get("seating_capacity") or 0) >= args.min_seating]
    return {"count": len(rows), "vehicles": rows}


async def _h_get_vehicle_details(db: AsyncSession, args: GetVehicleDetailsInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    row = await catalog_service.get_vehicle_by_id(db, args.vehicle_id, dealership_id=args.dealership_id)
    if row is None:
        raise ValueError(f"Vehicle '{args.vehicle_id}' not found")
    return {"vehicle": row}


async def _h_compare_vehicles(db: AsyncSession, args: CompareVehiclesInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    rows = await catalog_service.compare_vehicles(db, args.vehicle_ids, dealership_id=args.dealership_id)
    return {"count": len(rows), "vehicles": rows}


async def _h_get_dealership_inventory(db: AsyncSession, args: DealershipInventoryInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    rows = await catalog_service.list_vehicles(
        db=db, dealership_id=args.dealership_id, fuel_type=args.fuel_type, limit=args.limit
    )
    return {"dealership_id": args.dealership_id, "count": len(rows), "inventory": rows}


async def _h_get_vehicle_availability(db: AsyncSession, args: VehicleAvailabilityInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    row = await catalog_service.get_vehicle_by_id(db, args.vehicle_id, dealership_id=args.dealership_id)
    if row is None:
        raise ValueError(f"Vehicle '{args.vehicle_id}' not found")
    return {
        "vehicle_id": row["id"],
        "stock_count": row.get("stock_count", 0),
        "availability_status": row.get("availability_status", "unknown"),
    }


async def _h_calc_on_road_price(_db: AsyncSession, args: OnRoadPriceToolInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    return on_road_price_engine.calculate_on_road_price(
        state_code=args.state_code,
        category=args.category,
        fuel_type=args.fuel_type,
        ex_showroom_price=args.ex_showroom_price,
        engine_capacity_cc=args.engine_capacity_cc,
        motor_power_kw=args.motor_power_kw,
    )


async def _h_calc_emi(_db: AsyncSession, args: EMIToolInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    return emi_engine.calculate_emi(
        total_price=args.total_price,
        down_payment=args.down_payment,
        tenure_months=args.tenure_months,
        annual_interest_rate=args.annual_interest_rate,
        include_schedule=args.include_schedule,
    )


async def _h_generate_finance_estimate(db: AsyncSession, args: FinanceEstimateInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    ex_price = args.ex_showroom_price
    category = args.category
    fuel_type = args.fuel_type
    vehicle_label = "Selected Vehicle"

    if args.vehicle_id:
        veh = await catalog_service.get_vehicle_by_id(db, args.vehicle_id, dealership_id=args.dealership_id)
        if veh:
            ex_price = veh["ex_showroom_price"]
            category = "2W" if veh.get("category") == "2W" else "4W"
            fuel_type = "EV" if veh.get("fuel_type") in {"Electric", "EV"} else veh.get("fuel_type", "Petrol")
            vehicle_label = f"{veh['make']} {veh['model']} ({veh['variant']})"

    if not ex_price:
        raise ValueError("Either valid vehicle_id or ex_showroom_price is required")

    on_road = on_road_price_engine.calculate_on_road_price(
        state_code=args.state_code,
        category=category,
        fuel_type=fuel_type,
        ex_showroom_price=ex_price,
    )
    total_on_road = on_road["total_on_road_price"]
    emi = emi_engine.calculate_emi(
        total_price=total_on_road,
        down_payment=min(args.down_payment, total_on_road),
        tenure_months=args.tenure_months,
        annual_interest_rate=args.annual_interest_rate,
        include_schedule=False,
    )
    return {
        "vehicle": vehicle_label,
        "indicative_only": True,
        "on_road_breakdown": on_road,
        "emi_summary": emi,
    }


async def _h_get_customer_preferences(db: AsyncSession, args: CustomerPreferencesReadInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    return await memory_service.get_customer_preferences(
        db=db,
        customer_id=uuid.UUID(args.customer_id),
        dealership_id=args.dealership_id,
        include_inferred=args.include_inferred,
    )


async def _h_update_customer_preferences(db: AsyncSession, args: CustomerPreferencesUpdateInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    pref = await memory_service.upsert_customer_preference(
        db=db,
        customer_id=uuid.UUID(args.customer_id),
        dealership_id=args.dealership_id,
        key=args.key,
        value=args.value,
        source=args.source,
        confidence=args.confidence,
    )
    if pref is None:
        return {"updated": False, "reason": "persistent_memory consent not granted"}
    return {"updated": True, "key": pref.key, "source": pref.source}


async def _h_create_or_update_lead(db: AsyncSession, args: LeadWriteInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    req = LeadCreate(
        variant_id=uuid.UUID(args.variant_id),
        user_name=args.user_name,
        user_email=args.user_email,
        user_phone=args.user_phone,
        state_code=args.state_code,
        dealership_id=args.dealership_id,
        computed_on_road_price=args.computed_on_road_price,
        consent_given=args.consent_given,
    )
    resp = await crm_service.dispatch_lead(
        db=db,
        req=req,
        vehicle_name=args.vehicle_name,
        qualification_score=args.qualification_score,
        qualification_reason=args.qualification_reason,
        purchase_timeline=args.purchase_timeline,
        budget_inr=args.budget_inr,
        idempotency_key=args.idempotency_key,
    )
    return {"lead_id": str(resp.id), "status": resp.status}


async def _h_get_lead_status(db: AsyncSession, args: LeadStatusInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    rows = await crm_service.list_leads(
        db=db,
        dealership_id=args.dealership_id,
        status_filter=args.status_filter,
        search=args.search,
    )
    return {"count": len(rows), "leads": rows}


async def _h_check_test_drive_availability(db: AsyncSession, args: TestDriveAvailabilityInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    available = await crm_service.check_slot_availability(
        db=db,
        dealership_id=args.dealership_id,
        dealership_location=args.dealership_location,
        preferred_date=args.preferred_date,
        preferred_time_slot=args.preferred_time_slot,
        vehicle_label=args.vehicle_model,
    )
    return {"available": available, "preferred_date": args.preferred_date, "preferred_time_slot": args.preferred_time_slot}


async def _h_request_test_drive(db: AsyncSession, args: RequestTestDriveInput, ctx: ExecutionContext) -> Dict[str, Any]:
    if not args.consent_given:
        raise ValueError("Explicit customer consent is required to submit a test-drive request")
    apt = await crm_service.create_appointment(
        db=db,
        dealership_id=args.dealership_id,
        customer_name=args.customer_name,
        customer_phone=args.customer_phone,
        customer_email=args.customer_email,
        vehicle_model=args.vehicle_model,
        dealership_location=args.dealership_location,
        preferred_date=args.preferred_date,
        preferred_time_slot=args.preferred_time_slot,
        notes=args.notes,
        actor_id=ctx.actor_id,
        actor_type=ctx.actor_type,
        idempotency_key=args.idempotency_key,
    )
    return {"appointment": apt}


async def _h_cancel_test_drive(db: AsyncSession, args: CancelTestDriveInput, ctx: ExecutionContext) -> Dict[str, Any]:
    apt = await crm_service.transition_appointment(
        db=db,
        appointment_id=args.appointment_id,
        dealership_id=args.dealership_id,
        target_status="cancelled",
        staff_id=ctx.actor_id,
        notes=args.reason,
    )
    return {"appointment": apt}


async def _h_reschedule_test_drive(db: AsyncSession, args: RescheduleTestDriveInput, ctx: ExecutionContext) -> Dict[str, Any]:
    apt = await crm_service.transition_appointment(
        db=db,
        appointment_id=args.appointment_id,
        dealership_id=args.dealership_id,
        target_status="pending_confirmation",
        staff_id=ctx.actor_id,
        notes=args.notes,
        new_date=args.new_date,
        new_time_slot=args.new_time_slot,
    )
    return {"appointment": apt}


async def _h_request_human_handoff(db: AsyncSession, args: HumanHandoffInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    task = FollowUpTask(
        dealership_id=args.dealership_id,
        title=f"Human Handoff Requested: {args.reason[:120]}",
        channel="internal",
        status="pending",
        payload_json={
            "conversation_id": args.conversation_id,
            "reason": args.reason,
            "customer_name": args.customer_name,
            "customer_phone": args.customer_phone,
        },
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return {"handoff_task_id": str(task.id), "status": task.status}


async def _h_create_follow_up_task(db: AsyncSession, args: FollowUpTaskInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    task = FollowUpTask(
        dealership_id=args.dealership_id,
        lead_id=uuid.UUID(args.lead_id) if args.lead_id else None,
        appointment_id=uuid.UUID(args.appointment_id) if args.appointment_id else None,
        title=args.title,
        channel=args.channel,
        status="pending",
        payload_json=args.payload,
        idempotency_key=args.idempotency_key,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return {"task_id": str(task.id), "status": task.status}


async def _h_record_customer_feedback(db: AsyncSession, args: RecordFeedbackInput, ctx: ExecutionContext) -> Dict[str, Any]:
    fb = CustomerFeedback(
        dealership_id=args.dealership_id,
        conversation_id=args.conversation_id,
        agent_run_id=ctx.agent_run_id,
        query=args.query,
        response_text=args.response_text,
        rating=args.rating,
        category=args.category,
        notes=args.notes,
        language=args.language,
    )
    db.add(fb)
    await db.commit()
    await db.refresh(fb)
    return {"feedback_id": str(fb.id), "rating": fb.rating}


async def _h_get_vehicle_service_schedule(db: AsyncSession, args: ServiceScheduleInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    return await ownership_service.get_service_schedule(
        db=db,
        dealership_id=args.dealership_id,
        customer_id=args.customer_id,
        vehicle_label=args.vehicle_label,
        category=args.category,
        fuel_type=args.fuel_type,
        odometer_km=args.odometer_km,
    )


async def _h_get_warranty_information(db: AsyncSession, args: WarrantyInfoInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    return await ownership_service.get_warranty_information(
        db=db,
        dealership_id=args.dealership_id,
        customer_id=args.customer_id,
        vehicle_label=args.vehicle_label,
        category=args.category,
        fuel_type=args.fuel_type,
    )


async def _h_request_service_appointment(db: AsyncSession, args: RequestServiceAppointmentInput, ctx: ExecutionContext) -> Dict[str, Any]:
    if not (args.consent_given and ctx.consent_granted):
        raise ValueError("Explicit customer consent is required to request a service appointment.")
    apt = await ownership_service.request_service_appointment(
        db=db,
        dealership_id=args.dealership_id,
        customer_name=args.customer_name,
        customer_phone=args.customer_phone,
        customer_email=args.customer_email,
        customer_id=args.customer_id,
        owned_vehicle_id=args.owned_vehicle_id,
        vehicle_label=args.vehicle_label,
        dealership_location=args.dealership_location,
        service_type=args.service_type,
        reported_issue=args.reported_issue,
        odometer_km=args.odometer_km,
        preferred_date=args.preferred_date,
        preferred_time_slot=args.preferred_time_slot,
        consent_given=True,
        idempotency_key=args.idempotency_key,
    )
    return {"service_appointment": apt}


async def _h_create_customer_complaint(db: AsyncSession, args: CreateComplaintInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    complaint = await ownership_service.create_complaint(
        db=db,
        dealership_id=args.dealership_id,
        customer_name=args.customer_name,
        customer_phone=args.customer_phone,
        customer_email=args.customer_email,
        customer_id=args.customer_id,
        owned_vehicle_id=args.owned_vehicle_id,
        vehicle_label=args.vehicle_label,
        category=args.category,
        severity=args.severity,
        title=args.title,
        description=args.description,
        idempotency_key=args.idempotency_key,
    )
    return {"complaint": complaint}


async def _h_get_complaint_status(db: AsyncSession, args: GetComplaintStatusInput, _ctx: ExecutionContext) -> Dict[str, Any]:
    if args.complaint_id:
        c = await ownership_service.get_complaint(
            db=db,
            complaint_id=args.complaint_id,
            dealership_id=args.dealership_id,
        )
        return {"complaints": [c]}
    if args.customer_id or args.customer_phone:
        rows = await ownership_service.list_complaints(
            db=db,
            dealership_id=args.dealership_id,
            customer_id=args.customer_id,
            customer_phone=args.customer_phone,
        )
        return {"complaints": rows}
    return {"complaints": []}


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()
    specs = [
        (ToolMetadata(name="search_vehicles", description="Deterministic filter & search over verified catalog", required_permission="public", access_mode="read", max_retries=1), SearchVehiclesInput, _h_search_vehicles),
        (ToolMetadata(name="get_vehicle_details", description="Retrieve full specs for a vehicle/variant", required_permission="public", access_mode="read", max_retries=1), GetVehicleDetailsInput, _h_get_vehicle_details),
        (ToolMetadata(name="compare_vehicles", description="Compare two or more vehicles side-by-side", required_permission="public", access_mode="read", max_retries=1), CompareVehiclesInput, _h_compare_vehicles),
        (ToolMetadata(name="get_dealership_inventory", description="Inspect dealership-scoped stock and catalog", required_permission="public", access_mode="read", max_retries=1), DealershipInventoryInput, _h_get_dealership_inventory),
        (ToolMetadata(name="check_inventory", description="Check dealership-scoped stock and catalog availability", required_permission="public", access_mode="read", max_retries=1), DealershipInventoryInput, _h_get_dealership_inventory),
        (ToolMetadata(name="get_vehicle_availability", description="Check stock status for a vehicle variant", required_permission="public", access_mode="read", max_retries=1), VehicleAvailabilityInput, _h_get_vehicle_availability),
        (ToolMetadata(name="calculate_on_road_price", description="Deterministic state-wise on-road price breakdown", required_permission="public", access_mode="read"), OnRoadPriceToolInput, _h_calc_on_road_price),
        (ToolMetadata(name="calculate_emi", description="Deterministic reducing-balance EMI calculation", required_permission="public", access_mode="read"), EMIToolInput, _h_calc_emi),
        (ToolMetadata(name="generate_finance_estimate", description="Combined indicative on-road + EMI estimate", required_permission="public", access_mode="read"), FinanceEstimateInput, _h_generate_finance_estimate),
        (ToolMetadata(name="get_customer_preferences", description="Read consent-governed semantic customer memory", required_permission="customer_consent", access_mode="read"), CustomerPreferencesReadInput, _h_get_customer_preferences),
        (ToolMetadata(name="update_customer_preferences", description="Persist consent-governed semantic preference", required_permission="customer_consent", access_mode="write"), CustomerPreferencesUpdateInput, _h_update_customer_preferences),
        (ToolMetadata(name="create_or_update_lead", description="Persist consented qualified sales lead", required_permission="customer_consent", access_mode="write", requires_idempotency=True), LeadWriteInput, _h_create_or_update_lead),
        (ToolMetadata(name="create_lead", description="Create consented qualified customer lead", required_permission="customer_consent", access_mode="write", requires_idempotency=True), LeadWriteInput, _h_create_or_update_lead),
        (ToolMetadata(name="get_lead_status", description="Read dealership-scoped CRM leads", required_permission="staff_viewer", access_mode="read"), LeadStatusInput, _h_get_lead_status),
        (ToolMetadata(name="check_test_drive_availability", description="Verify open test-drive appointment slot", required_permission="public", access_mode="read"), TestDriveAvailabilityInput, _h_check_test_drive_availability),
        (ToolMetadata(name="request_test_drive", description="Submit consented test-drive reservation request", required_permission="customer_consent", access_mode="write", requires_idempotency=True), RequestTestDriveInput, _h_request_test_drive),
        (ToolMetadata(name="cancel_test_drive", description="Cancel an existing test-drive appointment", required_permission="staff_manager", access_mode="write"), CancelTestDriveInput, _h_cancel_test_drive),
        (ToolMetadata(name="reschedule_test_drive", description="Reschedule an existing test-drive appointment", required_permission="staff_manager", access_mode="write"), RescheduleTestDriveInput, _h_reschedule_test_drive),
        (ToolMetadata(name="get_vehicle_service_schedule", description="Retrieve verified manufacturer maintenance interval & next service due", required_permission="public", access_mode="read"), ServiceScheduleInput, _h_get_vehicle_service_schedule),
        (ToolMetadata(name="get_warranty_information", description="Retrieve verified vehicle warranty coverage and exclusions", required_permission="public", access_mode="read"), WarrantyInfoInput, _h_get_warranty_information),
        (ToolMetadata(name="request_service_appointment", description="Submit consented workshop service appointment request", required_permission="customer_consent", access_mode="write", requires_idempotency=True), RequestServiceAppointmentInput, _h_request_service_appointment),
        (ToolMetadata(name="create_customer_complaint", description="Create persistent complaint record and escalate to staff", required_permission="public", access_mode="write", requires_idempotency=True), CreateComplaintInput, _h_create_customer_complaint),
        (ToolMetadata(name="get_complaint_status", description="Retrieve customer complaint status and resolution updates", required_permission="public", access_mode="read"), GetComplaintStatusInput, _h_get_complaint_status),
        (ToolMetadata(name="request_human_handoff", description="Escalate conversation to authorized dealership staff", required_permission="public", access_mode="write"), HumanHandoffInput, _h_request_human_handoff),
        (ToolMetadata(name="create_follow_up_task", description="Queue durable dealership follow-up task", required_permission="staff_manager", access_mode="write", requires_approval=True, requires_idempotency=True), FollowUpTaskInput, _h_create_follow_up_task),
        (ToolMetadata(name="record_customer_feedback", description="Persist customer feedback linked to agent run", required_permission="public", access_mode="write"), RecordFeedbackInput, _h_record_customer_feedback),
    ]
    for meta, schema, handler in specs:
        reg.register(meta, schema, handler)
    return reg


tool_registry = build_default_registry()
tool_executor = ToolExecutor(tool_registry)

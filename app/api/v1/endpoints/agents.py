import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.graph import awy_orchestrator
from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.agent_ops import AgentRun, ApprovalRequest, AuditLog
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.services.web_search_service import WebSearchResponse, web_search_service
from app.services.web_search_service import WebSearchResponse, web_search_service
from app.tools.registry import ExecutionContext, tool_executor, tool_registry

router = APIRouter()


class AgentTurnRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    user_input: str = Field(min_length=1, max_length=4000)
    dealership_id: str = "apex-kerala-01"
    language: str = "en"
    customer_id: Optional[str] = None
    consent_given: bool = False
    customer_profile: Optional[Dict[str, Any]] = None
    appointment_request: Optional[Dict[str, Any]] = None
    web_search: bool = False


class WebSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    max_results: int = Field(5, ge=1, le=10)
    web_search: bool = False


class WebSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    max_results: int = Field(default=5, ge=1, le=10)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: Optional[str] = Field(None, max_length=1000)
    execute_if_approved: bool = True


@router.post("/turn", response_model=APIEnvelope[Dict[str, Any]])
async def run_agent_turn(
    payload: AgentTurnRequest,
    db: AsyncSession = Depends(get_db),
):
    """Execute one stateful turn through the LangGraph multi-agent supervisor."""
    result = await awy_orchestrator.run_turn(
        db=db,
        conversation_id=payload.conversation_id,
        user_input=payload.user_input,
        dealership_id=payload.dealership_id,
        language=payload.language,
        customer_id=payload.customer_id,
        consent_given=payload.consent_given,
        customer_profile=payload.customer_profile,
        appointment_request=payload.appointment_request,
        web_search=payload.web_search,
    )
    return APIEnvelope[Dict[str, Any]](data=result)


@router.post("/web-search", response_model=APIEnvelope[WebSearchResponse])
async def run_web_search(payload: WebSearchRequest):
    """Execute a direct web search query and return structured source results."""
    result = await web_search_service.search(
        query=payload.query,
        max_results=payload.max_results,
    )
    return APIEnvelope[WebSearchResponse](data=result)


@router.get("/runs", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_agent_runs(
    staff: StaffCredential = Depends(require_staff),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List persisted LangGraph agent runs and tool execution traces for this dealership."""
    stmt = (
        select(AgentRun)
        .where(AgentRun.dealership_id == staff.dealership_id)
        .options(selectinload(AgentRun.tool_executions))
        .order_by(AgentRun.created_at.desc())
        .limit(limit)
    )
    runs = (await db.execute(stmt)).scalars().all()
    data = [
        {
            "id": str(r.id),
            "conversation_id": r.conversation_id,
            "dealership_id": r.dealership_id,
            "intent": r.intent,
            "active_agent": r.active_agent,
            "status": r.status,
            "latency_ms": r.latency_ms,
            "created_at": r.created_at.isoformat(),
            "tool_executions": [
                {
                    "id": str(t.id),
                    "tool_name": t.tool_name,
                    "status": t.status,
                    "duration_ms": t.duration_ms,
                    "created_at": t.created_at.isoformat(),
                }
                for t in r.tool_executions
            ],
        }
        for r in runs
    ]
    return APIEnvelope[List[Dict[str, Any]]](data=data)


@router.get("/tools", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_registered_tools():
    """Return all typed deterministic tools and their security/approval metadata."""
    return APIEnvelope[List[Dict[str, Any]]](
        data=[m.model_dump() for m in tool_registry.list_metadata()]
    )


@router.get("/approvals", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_approval_requests(
    staff: StaffCredential = Depends(require_staff),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(ApprovalRequest)
        .where(ApprovalRequest.dealership_id == staff.dealership_id)
        .order_by(ApprovalRequest.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == status_filter)
    rows = (await db.execute(stmt)).scalars().all()
    return APIEnvelope[List[Dict[str, Any]]](
        data=[
            {
                "id": str(a.id),
                "action_type": a.action_type,
                "resource_type": a.resource_type,
                "status": a.status,
                "payload": a.payload_json,
                "requested_by": a.requested_by,
                "reviewed_by": a.reviewed_by,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    )


@router.post("/approvals/{approval_id}/review", response_model=APIEnvelope[Dict[str, Any]])
async def review_approval_request(
    approval_id: str,
    body: ApprovalDecisionRequest,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    try:
        parsed = uuid.UUID(approval_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Approval request not found") from exc

    req = await db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == parsed,
            ApprovalRequest.dealership_id == staff.dealership_id,
        )
    )
    if req is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already '{req.status}'")

    req.status = body.decision
    req.reviewed_by = staff.staff_id
    req.review_notes = body.notes
    req.reviewed_at = datetime.now(timezone.utc)

    execution_result = None
    if body.decision == "approved" and body.execute_if_approved:
        ctx = ExecutionContext(
            dealership_id=staff.dealership_id,
            actor_type="staff",
            actor_id=staff.staff_id,
            staff_role=staff.role,
            agent_run_id=req.agent_run_id,
            consent_granted=True,
            approved_request_ids={str(req.id)},
        )
        payload = dict(req.payload_json or {})
        payload["_approval_request_id"] = str(req.id)
        execution_result = (await tool_executor.execute(db, req.action_type, payload, ctx)).model_dump()

    db.add(
        AuditLog(
            dealership_id=staff.dealership_id,
            actor_id=staff.staff_id,
            actor_type="staff",
            action=f"approval.{body.decision}",
            resource_type="approval_request",
            resource_id=str(req.id),
            details_json={"action_type": req.action_type},
        )
    )
    await db.commit()
    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(req.id),
            "status": req.status,
            "reviewed_by": req.reviewed_by,
            "execution_result": execution_result,
        }
    )

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import awy_orchestrator
from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.agent_ops import (
    AgentRun,
    AuditLog,
    CustomerFeedback,
    EvaluationResult,
    ImprovementProposal,
    ToolExecutionRecord,
)
from app.models.customer import Customer
from app.models.lead import Lead
from app.models.operations import Appointment, FollowUpTask
from app.models.ownership import CustomerComplaint, OwnedVehicle, ServiceAppointment
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.schemas.voice import FeedbackCreate

router = APIRouter()


class EvaluationRunRequest(BaseModel):
    prompt_version: str = "v1.0"
    config_version: str = "v1.0"
    dealership_id: Optional[str] = None


@router.post("/feedback", response_model=APIEnvelope[Dict[str, Any]])
async def record_persistent_feedback(
    payload: FeedbackCreate,
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    fb = CustomerFeedback(
        dealership_id=dealership_id,
        conversation_id=payload.session_id,
        query=payload.query,
        response_text=payload.response_text,
        rating=payload.rating,
        category=payload.category or "accuracy",
        notes=payload.notes,
        language=payload.language,
    )
    db.add(fb)
    await db.commit()
    await db.refresh(fb)
    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(fb.id),
            "rating": fb.rating,
            "category": fb.category,
            "created_at": fb.created_at.isoformat(),
        }
    )


@router.get("/evaluation", response_model=APIEnvelope[Dict[str, Any]])
async def get_real_evaluation_metrics(
    staff: StaffCredential = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Returns real metrics computed strictly from persisted AgentRun, Feedback, and EvaluationResult rows."""
    dealership_id = staff.dealership_id
    total_runs = (
        await db.scalar(
            select(func.count(AgentRun.id)).where(AgentRun.dealership_id == dealership_id)
        )
    ) or 0
    avg_latency = await db.scalar(
        select(func.avg(AgentRun.latency_ms)).where(AgentRun.dealership_id == dealership_id)
    )
    total_tools = (
        await db.scalar(
            select(func.count(ToolExecutionRecord.id)).where(
                ToolExecutionRecord.dealership_id == dealership_id
            )
        )
    ) or 0
    success_tools = (
        await db.scalar(
            select(func.count(ToolExecutionRecord.id)).where(
                ToolExecutionRecord.dealership_id == dealership_id,
                ToolExecutionRecord.status == "success",
            )
        )
    ) or 0
    fb_rows = (
        await db.execute(
            select(CustomerFeedback)
            .where(CustomerFeedback.dealership_id == dealership_id)
            .order_by(CustomerFeedback.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    total_fb = (
        await db.scalar(
            select(func.count(CustomerFeedback.id)).where(
                CustomerFeedback.dealership_id == dealership_id
            )
        )
    ) or 0
    positive_fb = (
        await db.scalar(
            select(func.count(CustomerFeedback.id)).where(
                CustomerFeedback.dealership_id == dealership_id,
                CustomerFeedback.rating == "positive",
            )
        )
    ) or 0
    latest_eval = await db.scalar(
        select(EvaluationResult).where(EvaluationResult.metrics_json["dealership_id"].as_string() == dealership_id).order_by(EvaluationResult.created_at.desc()).limit(1)
    )

    return APIEnvelope[Dict[str, Any]](
        data={
            "measured": True,
            "total_agent_runs": total_runs,
            "average_latency_ms": round(float(avg_latency), 2) if avg_latency is not None else None,
            "tool_success_rate_percent": (
                round((success_tools / total_tools) * 100.0, 2) if total_tools > 0 else None
            ),
            "feedback_count": total_fb,
            "csat_percent": round((positive_fb / total_fb) * 100.0, 2) if total_fb > 0 else None,
            "latest_benchmark": (
                {
                    "id": str(latest_eval.id),
                    "suite_name": latest_eval.suite_name,
                    "prompt_version": latest_eval.prompt_version,
                    "config_version": latest_eval.config_version,
                    "passed_cases": latest_eval.passed_cases,
                    "total_cases": latest_eval.total_cases,
                    "metrics": latest_eval.metrics_json,
                    "created_at": latest_eval.created_at.isoformat(),
                }
                if latest_eval
                else None
            ),
            "recent_feedback": [
                {
                    "id": str(f.id),
                    "query": f.query,
                    "rating": f.rating,
                    "category": f.category,
                    "notes": f.notes,
                    "language": f.language,
                    "created_at": f.created_at.isoformat(),
                }
                for f in fb_rows
            ],
        }
    )


@router.post("/evaluate", response_model=APIEnvelope[Dict[str, Any]])
async def run_real_agent_evaluation(
    body: EvaluationRunRequest,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """Executes real LangGraph turns over representative English & Malayalam scenarios and persists results."""
    if body.dealership_id and body.dealership_id != staff.dealership_id:
        raise HTTPException(403, "Dealership mismatch")
    run_id = uuid.uuid4()
    scenarios = [
        {
            "id": "EV-01",
            "input": "I need an automatic SUV under 15 lakh rupees with good safety",
            "language": "en",
            "expected_intent": "vehicle_discovery",
            "must_not_exceed_price": 1500000.0,
        },
        {
            "id": "EV-02",
            "input": "15 ലക്ഷം രൂപയ്ക്ക് താഴെയുള്ള ഓട്ടോമാറ്റിക് SUV വേണം",
            "language": "ml",
            "expected_intent": "vehicle_discovery",
            "must_not_exceed_price": 1500000.0,
        },
        {
            "id": "EV-03",
            "input": "Calculate EMI with 3 lakh down payment for 5 years",
            "language": "en",
            "expected_intent": "finance",
        },
        {
            "id": "EV-04",
            "input": "I want to talk to a human dealership manager",
            "language": "en",
            "expected_intent": "human_handoff",
        },
        {
            "id": "EV-05",
            "input": "When is my next service due?",
            "language": "en",
            "expected_intent": "ownership_support",
        },
        {
            "id": "EV-06",
            "input": "Help me resolve a service complaint about poor dealership service",
            "language": "en",
            "expected_intent": "customer_resolution",
        },
    ]

    passed = 0
    case_results = []
    latencies: List[float] = []
    for idx, sc in enumerate(scenarios):
        res = await awy_orchestrator.run_turn(
            db=db,
            conversation_id=f"eval-{run_id}-{idx}",
            user_input=sc["input"],
            dealership_id=staff.dealership_id,
            language=sc["language"],
        )
        ok = res["intent"] == sc["expected_intent"] and bool(res["response_text"])
        if "must_not_exceed_price" in sc:
            for v in res["selected_vehicles"]:
                if v.get("ex_showroom_price", 0) > sc["must_not_exceed_price"]:
                    ok = False
        if ok:
            passed += 1
        latencies.append(res["latency_ms"])
        case_results.append(
            {
                "id": sc["id"],
                "passed": ok,
                "intent": res["intent"],
                "status": res["status"],
                "latency_ms": res["latency_ms"],
            }
        )

    avg_lat = round(sum(latencies) / max(len(latencies), 1), 2)
    eval_row = EvaluationResult(
        suite_name="awy-core-multilingual-agent-eval",
        prompt_version=body.prompt_version,
        config_version=body.config_version,
        passed_cases=passed,
        total_cases=len(scenarios),
        metrics_json={
            "dealership_id": staff.dealership_id,
            "pass_rate_percent": round((passed / len(scenarios)) * 100.0, 2),
            "avg_latency_ms": avg_lat,
            "cases": case_results,
        },
        status="completed",
    )
    db.add(eval_row)
    await db.commit()
    await db.refresh(eval_row)

    return APIEnvelope[Dict[str, Any]](
        data={
            "evaluation_id": str(eval_row.id),
            "passed_cases": passed,
            "total_cases": len(scenarios),
            "metrics": eval_row.metrics_json,
        }
    )


@router.get("/tasks", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_follow_up_tasks(
    staff: StaffCredential = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(FollowUpTask)
            .where(FollowUpTask.dealership_id == staff.dealership_id)
            .order_by(FollowUpTask.created_at.desc())
        )
    ).scalars().all()
    return APIEnvelope[List[Dict[str, Any]]](
        data=[
            {
                "id": str(t.id),
                "title": t.title,
                "channel": t.channel,
                "status": t.status,
                "retry_count": t.retry_count,
                "last_error": t.last_error,
                "created_at": t.created_at.isoformat(),
            }
            for t in rows
        ]
    )


@router.post("/tasks/process", response_model=APIEnvelope[Dict[str, int]])
async def process_pending_follow_up_tasks(
    staff: StaffCredential = Depends(require_manager),
    max_retries: int = Query(3, ge=1, le=10),
    db: AsyncSession = Depends(get_db),
):
    """
    Processes pending follow-up tasks. External channels (sms/whatsapp/email)
    fail honestly without simulating delivery unless a configured provider exists.
    """
    tasks = (
        await db.execute(
            select(FollowUpTask).where(
                FollowUpTask.dealership_id == staff.dealership_id,
                FollowUpTask.status.in_(["pending", "approved", "failed"]),
            )
        )
    ).scalars().all()

    completed = 0
    retried = 0
    dead_lettered = 0
    for task in tasks:
        if task.channel == "internal":
            task.status = "completed"
            completed += 1
        else:
            task.retry_count += 1
            task.last_error = f"External notification provider '{task.channel}' not configured/activated."
            if task.retry_count >= max_retries:
                task.status = "dead_letter"
                dead_lettered += 1
            else:
                task.status = "failed"
                retried += 1
        task.updated_at = datetime.now(timezone.utc)

    await db.commit()
    return APIEnvelope[Dict[str, int]](
        data={"completed": completed, "retried": retried, "dead_lettered": dead_lettered}
    )


@router.get("/overview", response_model=APIEnvelope[Dict[str, Any]])
async def get_dealership_overview(
    staff: StaffCredential = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Real database-derived dealership operations metrics (no fabricated numbers)."""
    dealer = staff.dealership_id
    leads_count = (await db.scalar(select(func.count(Lead.id)).where(Lead.dealership_id == dealer))) or 0
    apts_count = (await db.scalar(select(func.count(Appointment.id)).where(Appointment.dealership_id == dealer))) or 0
    tasks_pending = (
        await db.scalar(
            select(func.count(FollowUpTask.id)).where(
                FollowUpTask.dealership_id == dealer,
                FollowUpTask.status == "pending",
            )
        )
    ) or 0
    runs_count = (
        await db.scalar(select(func.count(AgentRun.id)).where(AgentRun.dealership_id == dealer))
    ) or 0
    customers_count = (
        await db.scalar(select(func.count(Customer.id)).where(Customer.dealership_id == dealer))
    ) or 0
    owned_vehicles_count = (
        await db.scalar(select(func.count(OwnedVehicle.id)).where(OwnedVehicle.dealership_id == dealer))
    ) or 0
    service_apts_count = (
        await db.scalar(select(func.count(ServiceAppointment.id)).where(ServiceAppointment.dealership_id == dealer))
    ) or 0
    open_complaints_count = (
        await db.scalar(
            select(func.count(CustomerComplaint.id)).where(
                CustomerComplaint.dealership_id == dealer,
                CustomerComplaint.status.in_(["open", "acknowledged", "investigating", "escalated"]),
            )
        )
    ) or 0

    return APIEnvelope[Dict[str, Any]](
        data={
            "dealership_id": dealer,
            "customers_count": customers_count,
            "owned_vehicles_count": owned_vehicles_count,
            "leads_count": leads_count,
            "appointments_count": apts_count,
            "service_appointments_count": service_apts_count,
            "open_complaints_count": open_complaints_count,
            "pending_tasks_count": tasks_pending,
            "agent_runs_count": runs_count,
        }
    )


class ProposalDecision(BaseModel):
    decision: Literal["approved", "rejected", "rolled_back"]
    notes: Optional[str] = Field(None, max_length=1000)


@router.get("/proposals", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_improvement_proposals(
    staff: StaffCredential = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(ImprovementProposal)
            .where(ImprovementProposal.dealership_id == staff.dealership_id)
            .order_by(ImprovementProposal.created_at.desc())
        )
    ).scalars().all()
    return APIEnvelope[List[Dict[str, Any]]](
        data=[
            {
                "id": str(p.id),
                "proposal_type": p.proposal_type,
                "title": p.title,
                "rationale": p.rationale,
                "target_component": p.target_component,
                "proposed_diff": p.proposed_diff_json,
                "status": p.status,
                "reviewed_by": p.reviewed_by,
                "review_notes": p.review_notes,
                "created_at": p.created_at.isoformat(),
                "reviewed_at": p.reviewed_at.isoformat() if p.reviewed_at else None,
            }
            for p in rows
        ]
    )


@router.post("/proposals/generate", response_model=APIEnvelope[List[Dict[str, Any]]])
async def generate_improvement_proposals(
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Analyzes recorded negative customer feedback and failed tool runs to create
    governed draft improvement proposals (never auto-promotes or edits code).
    """
    dealer = staff.dealership_id
    neg_fb = (
        await db.execute(
            select(CustomerFeedback)
            .where(
                CustomerFeedback.dealership_id == dealer,
                CustomerFeedback.rating == "negative",
            )
            .order_by(CustomerFeedback.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    failed_tools = (
        await db.execute(
            select(ToolExecutionRecord)
            .where(
                ToolExecutionRecord.dealership_id == dealer,
                ToolExecutionRecord.status == "failed",
            )
            .order_by(ToolExecutionRecord.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    latest_eval = await db.scalar(
        select(EvaluationResult).order_by(EvaluationResult.created_at.desc()).limit(1)
    )

    created: List[ImprovementProposal] = []
    if neg_fb:
        categories = sorted({f.category for f in neg_fb})
        prop = ImprovementProposal(
            dealership_id=dealer,
            proposal_type="prompt_config",
            title=f"Address {len(neg_fb)} negative customer feedback items ({', '.join(categories)})",
            rationale="Derived from persisted negative customer feedback records; requires offline regression check and manager approval.",
            target_component="supervisor_response_synthesis",
            proposed_diff_json={
                "sample_queries": [f.query[:120] for f in neg_fb[:3]],
                "categories": categories,
                "recommended_action": "Refine grounding clarification prompt and missing-attribute phrasing.",
            },
            baseline_eval_id=latest_eval.id if latest_eval else None,
            status="draft",
        )
        db.add(prop)
        created.append(prop)

    if failed_tools:
        tool_names = sorted({t.tool_name for t in failed_tools})
        prop = ImprovementProposal(
            dealership_id=dealer,
            proposal_type="escalation_rule",
            title=f"Handle tool execution failures in {', '.join(tool_names)}",
            rationale=f"Observed {len(failed_tools)} failed tool executions in dealership logs.",
            target_component="verification_handoff",
            proposed_diff_json={
                "failed_tools": tool_names,
                "recommended_action": "Route failed tool recoveries directly to human staff handoff with clear status.",
            },
            baseline_eval_id=latest_eval.id if latest_eval else None,
            status="draft",
        )
        db.add(prop)
        created.append(prop)

    if not created:
        return APIEnvelope[List[Dict[str, Any]]](data=[])

    await db.commit()
    for p in created:
        await db.refresh(p)
    return APIEnvelope[List[Dict[str, Any]]](
        data=[
            {
                "id": str(p.id),
                "proposal_type": p.proposal_type,
                "title": p.title,
                "status": p.status,
            }
            for p in created
        ]
    )


@router.post("/proposals/{proposal_id}/review", response_model=APIEnvelope[Dict[str, Any]])
async def review_improvement_proposal(
    proposal_id: str,
    body: ProposalDecision,
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    try:
        pid = uuid.UUID(proposal_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Proposal not found") from exc

    prop = await db.scalar(
        select(ImprovementProposal).where(
            ImprovementProposal.id == pid,
            ImprovementProposal.dealership_id == staff.dealership_id,
        )
    )
    if prop is None:
        raise HTTPException(status_code=404, detail="Proposal not found")

    prop.status = body.decision
    prop.reviewed_by = staff.staff_id
    prop.review_notes = body.notes
    prop.reviewed_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            dealership_id=staff.dealership_id,
            actor_id=staff.staff_id,
            actor_type="staff",
            action=f"proposal.{body.decision}",
            resource_type="improvement_proposal",
            resource_id=str(prop.id),
            details_json={"proposal_type": prop.proposal_type},
        )
    )
    await db.commit()
    return APIEnvelope[Dict[str, Any]](
        data={
            "id": str(prop.id),
            "status": prop.status,
            "reviewed_by": prop.reviewed_by,
        }
    )

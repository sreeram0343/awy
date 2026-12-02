from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import awy_orchestrator
from app.core.staff import require_manager, require_staff
from app.db.session import get_db
from app.models.agent_ops import AgentRun, CustomerFeedback, EvaluationResult, ToolExecutionRecord
from app.models.lead import Lead
from app.models.operations import Appointment, FollowUpTask
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.schemas.voice import FeedbackCreate

router = APIRouter()


class EvaluationRunRequest(BaseModel):
    prompt_version: str = "v1.0"
    config_version: str = "v1.0"
    dealership_id: str = "apex-kerala-01"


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
    dealership_id: str = Query("apex-kerala-01"),
    db: AsyncSession = Depends(get_db),
):
    """Returns real metrics computed strictly from persisted AgentRun, Feedback, and EvaluationResult rows."""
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
        select(EvaluationResult).order_by(EvaluationResult.created_at.desc()).limit(1)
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
                    "rating": f.rating,
                    "category": f.category,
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
    db: AsyncSession = Depends(get_db),
):
    """Executes real LangGraph turns over representative English & Malayalam scenarios and persists results."""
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
    ]

    passed = 0
    case_results = []
    latencies: List[float] = []
    for idx, sc in enumerate(scenarios):
        res = await awy_orchestrator.run_turn(
            db=db,
            conversation_id=f"eval-{body.prompt_version}-{idx}",
            user_input=sc["input"],
            dealership_id=body.dealership_id,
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

    return APIEnvelope[Dict[str, Any]](
        data={
            "dealership_id": dealer,
            "leads_count": leads_count,
            "appointments_count": apts_count,
            "pending_tasks_count": tasks_pending,
            "agent_runs_count": runs_count,
        }
    )

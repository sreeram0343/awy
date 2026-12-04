import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    String,
    Integer,
    Float,
    Text,
    JSON,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class AgentRun(Base):
    """Observable execution record for a LangGraph supervisor turn."""

    __tablename__ = "agent_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running','completed','failed','escalated','awaiting_approval')",
            name="ck_agent_run_status",
        ),
        Index("idx_agent_runs_dealer_created", "dealership_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    intent: Mapped[str] = mapped_column(String(60), nullable=False, default="general")
    active_agent: Mapped[str] = mapped_column(String(60), nullable=False, default="supervisor")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="running", index=True)
    input_text: Mapped[str] = mapped_column(Text, nullable=False)
    output_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    token_usage_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    tool_executions: Mapped[List["ToolExecutionRecord"]] = relationship(
        "ToolExecutionRecord", back_populates="agent_run", cascade="all, delete-orphan"
    )


class ToolExecutionRecord(Base):
    """Auditable tool invocation trace correlated with an AgentRun."""

    __tablename__ = "tool_execution_records"
    __table_args__ = (
        CheckConstraint(
            "status IN ('success','failed','denied','awaiting_approval')",
            name="ck_tool_exec_status",
        ),
        Index("idx_tool_exec_run_created", "agent_run_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    agent_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    input_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="success")
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    agent_run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="tool_executions")


class ApprovalRequest(Base):
    """Human-in-the-loop approval record for consequential agent or CRM actions."""

    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','approved','rejected','expired')",
            name="ck_approval_status",
        ),
        Index("idx_approval_dealer_status", "dealership_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    agent_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    requested_by: Mapped[str] = mapped_column(String(100), nullable=False, default="agent")
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerFeedback(Base):
    """Persistent customer rating and failure-classification record."""

    __tablename__ = "customer_feedback"
    __table_args__ = (
        CheckConstraint("rating IN ('positive','negative')", name="ck_feedback_rating"),
        Index("idx_feedback_dealer_created", "dealership_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    conversation_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    agent_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    query: Mapped[str] = mapped_column(Text, nullable=False)
    response_text: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="accuracy")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class EvaluationResult(Base):
    """Versioned offline/regression evaluation benchmark result."""

    __tablename__ = "evaluation_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    suite_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False, default="v1.0")
    config_version: Mapped[str] = mapped_column(String(40), nullable=False, default="v1.0")
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    passed_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AuditLog(Base):
    """Append-only security and operations audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_dealer_created", "dealership_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(100), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(25), nullable=False, default="staff")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    details_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class ImprovementProposal(Base):
    """Governed agent improvement proposal requiring human review before promotion."""

    __tablename__ = "improvement_proposals"
    __table_args__ = (
        CheckConstraint(
            "proposal_type IN ('prompt_config','agent_routing','retrieval_config','kb_update','escalation_rule')",
            name="ck_improvement_proposal_type",
        ),
        CheckConstraint(
            "status IN ('draft','evaluated','approved','rejected','rolled_back')",
            name="ck_improvement_proposal_status",
        ),
        Index("idx_proposals_dealer_status", "dealership_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    proposal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    target_component: Mapped[str] = mapped_column(String(80), nullable=False)
    proposed_diff_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    baseline_eval_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("evaluation_results.id", ondelete="SET NULL"), nullable=True
    )
    candidate_eval_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("evaluation_results.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="draft", index=True)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

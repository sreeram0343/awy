import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class InteractionTrace(Base):
    """Structured trace of a completed chat turn or live voice call turn."""

    __tablename__ = "interaction_traces"
    __table_args__ = (
        CheckConstraint("source IN ('text','voice')", name="ck_trace_source"),
        Index("idx_traces_dealer_created", "dealership_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    session_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    assistant_text: Mapped[str] = mapped_column(Text, nullable=False)
    spoken_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tool_calls_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    used_web_search: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    budget_max_inr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    interrupt_events_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    scores_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    failure_tags_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class ReflectiveLesson(Base):
    """Reflexion-pattern memory buffer storing actionable lessons from past failures."""

    __tablename__ = "reflective_lessons"
    __table_args__ = (
        CheckConstraint(
            "category IN ('web_search','tts_format','sales_pitch','turn_taking','budget_filter')",
            name="ck_lesson_category",
        ),
        Index("idx_lessons_dealer_active", "dealership_id", "active", "occurrence_count"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    failure_tag: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lesson_text: Mapped[str] = mapped_column(Text, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_trace_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("interaction_traces.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class PromptVersion(Base):
    """Bounded, versioned system prompt patches with sanity-check results and rollback pointer."""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active','candidate','rolled_back','rejected')",
            name="ck_prompt_version_status",
        ),
        Index("idx_prompt_versions_dealer_status", "dealership_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    dealership_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True, default="apex-kerala-01")
    version_tag: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_component: Mapped[str] = mapped_column(String(64), nullable=False, default="voice_advisor")
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    failure_tag: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    before_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    after_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sanity_results_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="candidate")
    is_rollback_pointer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    promoted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

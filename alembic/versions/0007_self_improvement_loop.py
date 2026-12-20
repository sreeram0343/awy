"""Add interaction_traces, reflective_lessons, and prompt_versions tables."""

from alembic import op
import sqlalchemy as sa

revision = "0007_self_improvement_loop"
down_revision = "0006_transmission_length"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "interaction_traces",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dealership_id", sa.String(length=50), nullable=False),
        sa.Column("session_id", sa.String(length=120), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=False),
        sa.Column("user_input", sa.Text(), nullable=False),
        sa.Column("assistant_text", sa.Text(), nullable=False),
        sa.Column("spoken_text", sa.Text(), nullable=False),
        sa.Column("tool_calls_json", sa.JSON(), nullable=False),
        sa.Column("used_web_search", sa.Boolean(), nullable=False),
        sa.Column("budget_max_inr", sa.Float(), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("interrupt_events_json", sa.JSON(), nullable=False),
        sa.Column("scores_json", sa.JSON(), nullable=True),
        sa.Column("failure_tags_json", sa.JSON(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source IN ('text','voice')", name="ck_trace_source"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_interaction_traces_dealership_id", "interaction_traces", ["dealership_id"])
    op.create_index("ix_interaction_traces_session_id", "interaction_traces", ["session_id"])
    op.create_index("idx_traces_dealer_created", "interaction_traces", ["dealership_id", "created_at"])

    op.create_table(
        "reflective_lessons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dealership_id", sa.String(length=50), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("failure_tag", sa.String(length=64), nullable=False),
        sa.Column("lesson_text", sa.Text(), nullable=False),
        sa.Column("occurrence_count", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("last_trace_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('web_search','tts_format','sales_pitch','turn_taking','budget_filter')",
            name="ck_lesson_category",
        ),
        sa.ForeignKeyConstraint(["last_trace_id"], ["interaction_traces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reflective_lessons_dealership_id", "reflective_lessons", ["dealership_id"])
    op.create_index("ix_reflective_lessons_category", "reflective_lessons", ["category"])
    op.create_index("ix_reflective_lessons_failure_tag", "reflective_lessons", ["failure_tag"])
    op.create_index(
        "idx_lessons_dealer_active",
        "reflective_lessons",
        ["dealership_id", "active", "occurrence_count"],
    )

    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dealership_id", sa.String(length=50), nullable=False),
        sa.Column("version_tag", sa.String(length=32), nullable=False),
        sa.Column("target_component", sa.String(length=64), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("failure_tag", sa.String(length=64), nullable=True),
        sa.Column("before_score", sa.Float(), nullable=True),
        sa.Column("after_score", sa.Float(), nullable=True),
        sa.Column("sanity_results_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("is_rollback_pointer", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("promoted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('active','candidate','rolled_back','rejected')",
            name="ck_prompt_version_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_prompt_versions_dealership_id", "prompt_versions", ["dealership_id"])
    op.create_index("ix_prompt_versions_version_tag", "prompt_versions", ["version_tag"])
    op.create_index("idx_prompt_versions_dealer_status", "prompt_versions", ["dealership_id", "status"])


def downgrade():
    op.drop_table("prompt_versions")
    op.drop_table("reflective_lessons")
    op.drop_table("interaction_traces")

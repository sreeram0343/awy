"""Add governed agent improvement proposals table."""

from alembic import op
import sqlalchemy as sa

revision = "0004_improvement_proposals"
down_revision = "0003_production_domain_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "improvement_proposals",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("proposal_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("target_component", sa.String(80), nullable=False),
        sa.Column("proposed_diff_json", sa.JSON(), nullable=False),
        sa.Column("baseline_eval_id", sa.UUID(), sa.ForeignKey("evaluation_results.id", ondelete="SET NULL"), nullable=True),
        sa.Column("candidate_eval_id", sa.UUID(), sa.ForeignKey("evaluation_results.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(25), nullable=False, server_default="draft"),
        sa.Column("reviewed_by", sa.String(100), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "proposal_type IN ('prompt_config','agent_routing','retrieval_config','kb_update','escalation_rule')",
            name="ck_improvement_proposal_type",
        ),
        sa.CheckConstraint(
            "status IN ('draft','evaluated','approved','rejected','rolled_back')",
            name="ck_improvement_proposal_status",
        ),
    )
    op.create_index("ix_improvement_proposals_dealership_id", "improvement_proposals", ["dealership_id"])
    op.create_index("ix_improvement_proposals_status", "improvement_proposals", ["status"])
    op.create_index("idx_proposals_dealer_status", "improvement_proposals", ["dealership_id", "status"])


def downgrade() -> None:
    op.drop_table("improvement_proposals")

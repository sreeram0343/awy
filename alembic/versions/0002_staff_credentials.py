"""Add dealership-scoped staff credentials."""

from alembic import op
import sqlalchemy as sa

revision = "0002_staff_credentials"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "staff_credentials",
        sa.Column("staff_id", sa.String(100), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("token_digest", sa.String(64), unique=True, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('viewer','manager')", name="ck_staff_role"),
    )


def downgrade():
    op.drop_table("staff_credentials")

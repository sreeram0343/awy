"""Allow descriptive transmission labels in the vehicle catalog."""

from alembic import op
import sqlalchemy as sa

revision = "0006_transmission_length"
down_revision = "0005_ownership_and_complaints"
branch_labels = None
depends_on = None


def upgrade():
    # SQLite stores VARCHAR as text without a length limit.
    if op.get_bind().dialect.name != "sqlite":
        op.alter_column("variants", "transmission", existing_type=sa.String(20), type_=sa.String(80))


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        if op.get_bind().scalar(sa.text("SELECT count(*) FROM variants WHERE length(transmission) > 20")):
            raise RuntimeError("Downgrade requires transmission labels of at most 20 characters.")
        op.alter_column("variants", "transmission", existing_type=sa.String(80), type_=sa.String(20))

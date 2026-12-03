"""Add owned_vehicles, service_appointments, and customer_complaints tables."""

from alembic import op
import sqlalchemy as sa

revision = "0005_ownership_and_complaints"
down_revision = "0004_improvement_proposals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "owned_vehicles",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_id", sa.UUID(), sa.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("variant_id", sa.UUID(), sa.ForeignKey("variants.id", ondelete="SET NULL"), nullable=True),
        sa.Column("make", sa.String(80), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("variant", sa.String(140), nullable=False, server_default="Standard"),
        sa.Column("category", sa.String(10), nullable=False, server_default="4W"),
        sa.Column("fuel_type", sa.String(30), nullable=False, server_default="Petrol"),
        sa.Column("registration_number", sa.String(32), nullable=True),
        sa.Column("vin_masked", sa.String(32), nullable=True),
        sa.Column("purchase_date", sa.String(20), nullable=True),
        sa.Column("odometer_km", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_service_date", sa.String(20), nullable=True),
        sa.Column("last_service_km", sa.Integer(), nullable=True),
        sa.Column("next_service_due_km", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("next_service_due_date", sa.String(20), nullable=True),
        sa.Column("warranty_expiry_date", sa.String(20), nullable=True),
        sa.Column("warranty_km_limit", sa.Integer(), nullable=False, server_default="100000"),
        sa.Column("extended_warranty_years", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('4W','2W')", name="ck_owned_vehicle_category"),
    )
    op.create_index("ix_owned_vehicles_dealership_id", "owned_vehicles", ["dealership_id"])
    op.create_index("ix_owned_vehicles_customer_id", "owned_vehicles", ["customer_id"])
    op.create_index("idx_owned_vehicles_dealer_customer", "owned_vehicles", ["dealership_id", "customer_id"])
    op.create_index("idx_owned_vehicles_dealer_reg", "owned_vehicles", ["dealership_id", "registration_number"])

    op.create_table(
        "service_appointments",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("owned_vehicle_id", sa.UUID(), sa.ForeignKey("owned_vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("vehicle_label", sa.String(160), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(25), nullable=False),
        sa.Column("customer_email", sa.String(120), nullable=True),
        sa.Column("dealership_location", sa.String(150), nullable=False, server_default="Apex Motors Kochi Service Center"),
        sa.Column("service_type", sa.String(30), nullable=False, server_default="routine_service"),
        sa.Column("reported_issue", sa.Text(), nullable=True),
        sa.Column("odometer_km", sa.Integer(), nullable=True),
        sa.Column("preferred_date", sa.String(20), nullable=False),
        sa.Column("preferred_time_slot", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="requested"),
        sa.Column("assigned_staff_id", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "service_type IN ('routine_service','warranty_claim','repair','recall_inspection','diagnostic')",
            name="ck_service_apt_type",
        ),
        sa.CheckConstraint(
            "status IN ('requested','pending_confirmation','confirmed','in_service','completed','cancelled','rejected')",
            name="ck_service_apt_status",
        ),
    )
    op.create_index("ix_service_appointments_dealership_id", "service_appointments", ["dealership_id"])
    op.create_index("ix_service_appointments_status", "service_appointments", ["status"])
    op.create_index("idx_service_apt_dealer_date", "service_appointments", ["dealership_id", "preferred_date"])
    op.create_index(
        "uq_active_service_slot",
        "service_appointments",
        ["dealership_id", "dealership_location", "preferred_date", "preferred_time_slot", "customer_phone", "vehicle_label"],
        unique=True,
        postgresql_where=sa.text("status IN ('requested','pending_confirmation','confirmed','in_service')"),
        sqlite_where=sa.text("status IN ('requested','pending_confirmation','confirmed','in_service')"),
    )

    op.create_table(
        "customer_complaints",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("owned_vehicle_id", sa.UUID(), sa.ForeignKey("owned_vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(25), nullable=False),
        sa.Column("customer_email", sa.String(120), nullable=True),
        sa.Column("vehicle_label", sa.String(160), nullable=True),
        sa.Column("category", sa.String(40), nullable=False, server_default="service_quality"),
        sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(25), nullable=False, server_default="open"),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("assigned_staff_id", sa.String(100), nullable=True),
        sa.Column("escalated_to_manager", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("idempotency_key", sa.String(100), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "category IN ('service_quality','warranty_dispute','billing','delivery_delay','vehicle_defect','staff_behavior','other')",
            name="ck_complaint_category",
        ),
        sa.CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_complaint_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open','acknowledged','investigating','escalated','resolved','closed')",
            name="ck_complaint_status",
        ),
    )
    op.create_index("ix_customer_complaints_dealership_id", "customer_complaints", ["dealership_id"])
    op.create_index("ix_customer_complaints_status", "customer_complaints", ["status"])
    op.create_index("idx_complaints_dealer_status", "customer_complaints", ["dealership_id", "status"])


def downgrade() -> None:
    op.drop_table("customer_complaints")
    op.drop_table("service_appointments")
    op.drop_table("owned_vehicles")

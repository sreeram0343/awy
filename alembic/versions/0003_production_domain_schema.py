"""Add production domain schema for dealerships, customers, CRM operations, and agent observability."""

from alembic import op
import sqlalchemy as sa

revision = "0003_production_domain_schema"
down_revision = "0002_staff_credentials"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dealerships",
        sa.Column("id", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("state_code", sa.String(5), nullable=False, server_default="KL"),
        sa.Column("city", sa.String(80), nullable=False, server_default="Kochi"),
        sa.Column("address", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(25), nullable=True),
        sa.Column("email", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_dealerships_state_code", "dealerships", ["state_code"])

    op.create_table(
        "staff_users",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(120), nullable=True, unique=True),
        sa.Column("phone", sa.String(25), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "staff_memberships",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("staff_id", sa.String(100), sa.ForeignKey("staff_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dealership_id", sa.String(50), sa.ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(25), nullable=False, server_default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("staff_id", "dealership_id", name="uq_staff_dealership_membership"),
        sa.CheckConstraint("role IN ('owner','manager','sales_executive','viewer')", name="ck_staff_membership_role"),
    )
    op.create_index("ix_staff_memberships_staff_id", "staff_memberships", ["staff_id"])
    op.create_index("ix_staff_memberships_dealership_id", "staff_memberships", ["dealership_id"])

    op.create_table(
        "dealership_inventory",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), sa.ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False),
        sa.Column("variant_id", sa.UUID(), sa.ForeignKey("variants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stock_count", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("availability_status", sa.String(25), nullable=False, server_default="in_stock"),
        sa.Column("image_url", sa.String(255), nullable=True),
        sa.Column("verified_source", sa.String(120), nullable=False, server_default="Apex Motors Verified Catalog 2026"),
        sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dealership_id", "variant_id", name="uq_dealership_variant_inventory"),
        sa.CheckConstraint(
            "availability_status IN ('in_stock','low_stock','backorder','discontinued')",
            name="ck_inventory_availability_status",
        ),
    )
    op.create_index("ix_dealership_inventory_dealership_id", "dealership_inventory", ["dealership_id"])
    op.create_index("ix_dealership_inventory_variant_id", "dealership_inventory", ["variant_id"])
    op.create_index("idx_inventory_dealer_status", "dealership_inventory", ["dealership_id", "availability_status"])

    op.create_table(
        "customers",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(120), nullable=True),
        sa.Column("phone", sa.String(25), nullable=True),
        sa.Column("preferred_language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_customers_dealership_id", "customers", ["dealership_id"])
    op.create_index("idx_customers_dealer_phone", "customers", ["dealership_id", "phone"])
    op.create_index("idx_customers_dealer_email", "customers", ["dealership_id", "email"])

    op.create_table(
        "customer_preferences",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False, server_default="confirmed"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("customer_id", "key", name="uq_customer_preference_key"),
        sa.CheckConstraint("source IN ('confirmed','inferred')", name="ck_preference_source"),
    )
    op.create_index("ix_customer_preferences_customer_id", "customer_preferences", ["customer_id"])
    op.create_index("ix_customer_preferences_dealership_id", "customer_preferences", ["dealership_id"])
    op.create_index("idx_preferences_dealer_customer", "customer_preferences", ["dealership_id", "customer_id"])

    op.create_table(
        "consent_records",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("purpose", sa.String(40), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_channel", sa.String(30), nullable=False, server_default="api"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "purpose IN ('lead_contact','persistent_memory','appointment_booking','marketing')",
            name="ck_consent_purpose",
        ),
    )
    op.create_index("ix_consent_records_customer_id", "consent_records", ["customer_id"])
    op.create_index("ix_consent_records_dealership_id", "consent_records", ["dealership_id"])
    op.create_index("idx_consent_customer_purpose", "consent_records", ["customer_id", "purpose"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("channel", sa.String(20), nullable=False, server_default="voice"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_dealership_id", "conversations", ["dealership_id"])
    op.create_index("ix_conversations_customer_id", "conversations", ["customer_id"])
    op.create_index("idx_conversations_dealer_updated", "conversations", ["dealership_id", "updated_at"])

    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("conversation_id", sa.String(100), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('user','assistant','system','tool')", name="ck_conv_msg_role"),
    )
    op.create_index("ix_conversation_messages_conversation_id", "conversation_messages", ["conversation_id"])
    op.create_index("ix_conversation_messages_dealership_id", "conversation_messages", ["dealership_id"])
    op.create_index("idx_conv_messages_conv_created", "conversation_messages", ["conversation_id", "created_at"])

    # Extend leads table using batch mode for SQLite + PostgreSQL compatibility
    with op.batch_alter_table("leads") as batch_op:
        batch_op.alter_column("variant_id", existing_type=sa.UUID(), nullable=True)
        batch_op.add_column(sa.Column("requested_variant_id", sa.UUID(), nullable=True))
        batch_op.add_column(sa.Column("customer_id", sa.UUID(), nullable=True))
        batch_op.add_column(sa.Column("vehicle_name", sa.String(160), nullable=True))
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("qualification_score", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("qualification_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("purchase_timeline", sa.String(50), nullable=True))
        batch_op.add_column(sa.Column("budget_inr", sa.Numeric(12, 2), nullable=True))
        batch_op.add_column(sa.Column("assigned_staff_id", sa.String(100), nullable=True))
        batch_op.add_column(sa.Column("idempotency_key", sa.String(100), nullable=True))
        batch_op.create_foreign_key("fk_leads_customer_id", "customers", ["customer_id"], ["id"], ondelete="SET NULL")
        batch_op.create_unique_constraint("uq_leads_idempotency_key", ["idempotency_key"])
        batch_op.create_index("ix_leads_customer_id", ["customer_id"])
        batch_op.create_index("ix_leads_dealership_id", ["dealership_id"])
        batch_op.create_index("idx_leads_dealer_status", ["dealership_id", "status"])

    op.create_table(
        "lead_vehicles",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("lead_id", sa.UUID(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("variant_id", sa.UUID(), sa.ForeignKey("variants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interest_level", sa.String(20), nullable=False, server_default="primary"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_lead_vehicles_lead", "lead_vehicles", ["lead_id"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("lead_id", sa.UUID(), sa.ForeignKey("leads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("variant_id", sa.UUID(), sa.ForeignKey("variants.id", ondelete="SET NULL"), nullable=True),
        sa.Column("vehicle_label", sa.String(160), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(25), nullable=False),
        sa.Column("customer_email", sa.String(120), nullable=True),
        sa.Column("dealership_location", sa.String(150), nullable=False, server_default="Apex Motors Kochi Central"),
        sa.Column("preferred_date", sa.String(20), nullable=False),
        sa.Column("preferred_time_slot", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="requested"),
        sa.Column("assigned_staff_id", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('requested','pending_confirmation','confirmed','completed','cancelled','rejected')",
            name="ck_appointment_status",
        ),
    )
    op.create_index("ix_appointments_dealership_id", "appointments", ["dealership_id"])
    op.create_index("ix_appointments_status", "appointments", ["status"])
    op.create_index("idx_appointments_dealer_date", "appointments", ["dealership_id", "preferred_date"])
    op.create_index(
        "uq_active_appointment_slot",
        "appointments",
        ["dealership_id", "dealership_location", "preferred_date", "preferred_time_slot", "vehicle_label"],
        unique=True,
        postgresql_where=sa.text("status IN ('requested','pending_confirmation','confirmed')"),
        sqlite_where=sa.text("status IN ('requested','pending_confirmation','confirmed')"),
    )

    op.create_table(
        "follow_up_tasks",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("lead_id", sa.UUID(), sa.ForeignKey("leads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("appointment_id", sa.UUID(), sa.ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("assigned_staff_id", sa.String(100), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("channel", sa.String(30), nullable=False, server_default="internal"),
        sa.Column("status", sa.String(25), nullable=False, server_default="pending"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(100), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending','approved','sent','completed','cancelled','failed','dead_letter')",
            name="ck_followup_status",
        ),
    )
    op.create_index("ix_follow_up_tasks_dealership_id", "follow_up_tasks", ["dealership_id"])
    op.create_index("ix_follow_up_tasks_status", "follow_up_tasks", ["status"])
    op.create_index("idx_followup_dealer_status", "follow_up_tasks", ["dealership_id", "status"])

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("conversation_id", sa.String(100), nullable=False),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("customer_id", sa.UUID(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("intent", sa.String(60), nullable=False, server_default="general"),
        sa.Column("active_agent", sa.String(60), nullable=False, server_default="supervisor"),
        sa.Column("status", sa.String(25), nullable=False, server_default="running"),
        sa.Column("input_text", sa.Text(), nullable=False),
        sa.Column("output_text", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("token_usage_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('running','completed','failed','escalated','awaiting_approval')",
            name="ck_agent_run_status",
        ),
    )
    op.create_index("ix_agent_runs_conversation_id", "agent_runs", ["conversation_id"])
    op.create_index("ix_agent_runs_dealership_id", "agent_runs", ["dealership_id"])
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])
    op.create_index("idx_agent_runs_dealer_created", "agent_runs", ["dealership_id", "created_at"])

    op.create_table(
        "tool_execution_records",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("agent_run_id", sa.UUID(), sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("tool_name", sa.String(80), nullable=False),
        sa.Column("input_json", sa.JSON(), nullable=False),
        sa.Column("output_json", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(25), nullable=False, server_default="success"),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("idempotency_key", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('success','failed','denied','awaiting_approval')",
            name="ck_tool_exec_status",
        ),
    )
    op.create_index("ix_tool_execution_records_agent_run_id", "tool_execution_records", ["agent_run_id"])
    op.create_index("ix_tool_execution_records_dealership_id", "tool_execution_records", ["dealership_id"])
    op.create_index("ix_tool_execution_records_tool_name", "tool_execution_records", ["tool_name"])
    op.create_index("idx_tool_exec_run_created", "tool_execution_records", ["agent_run_id", "created_at"])

    op.create_table(
        "approval_requests",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("agent_run_id", sa.UUID(), sa.ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action_type", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("requested_by", sa.String(100), nullable=False, server_default="agent"),
        sa.Column("reviewed_by", sa.String(100), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected','expired')",
            name="ck_approval_status",
        ),
    )
    op.create_index("ix_approval_requests_dealership_id", "approval_requests", ["dealership_id"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])
    op.create_index("idx_approval_dealer_status", "approval_requests", ["dealership_id", "status"])

    op.create_table(
        "customer_feedback",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False, server_default="apex-kerala-01"),
        sa.Column("conversation_id", sa.String(100), nullable=True),
        sa.Column("agent_run_id", sa.UUID(), sa.ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=False),
        sa.Column("rating", sa.String(20), nullable=False),
        sa.Column("category", sa.String(40), nullable=False, server_default="accuracy"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating IN ('positive','negative')", name="ck_feedback_rating"),
    )
    op.create_index("ix_customer_feedback_dealership_id", "customer_feedback", ["dealership_id"])
    op.create_index("ix_customer_feedback_conversation_id", "customer_feedback", ["conversation_id"])
    op.create_index("idx_feedback_dealer_created", "customer_feedback", ["dealership_id", "created_at"])

    op.create_table(
        "evaluation_results",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("suite_name", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=False, server_default="v1.0"),
        sa.Column("config_version", sa.String(40), nullable=False, server_default="v1.0"),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("passed_cases", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_cases", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="completed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evaluation_results_suite_name", "evaluation_results", ["suite_name"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("dealership_id", sa.String(50), nullable=False),
        sa.Column("actor_id", sa.String(100), nullable=False),
        sa.Column("actor_type", sa.String(25), nullable=False, server_default="staff"),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_dealership_id", "audit_logs", ["dealership_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("idx_audit_dealer_created", "audit_logs", ["dealership_id", "created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("evaluation_results")
    op.drop_table("customer_feedback")
    op.drop_table("approval_requests")
    op.drop_table("tool_execution_records")
    op.drop_table("agent_runs")
    op.drop_table("follow_up_tasks")
    op.drop_index("uq_active_appointment_slot", table_name="appointments")
    op.drop_table("appointments")
    op.drop_table("lead_vehicles")
    with op.batch_alter_table("leads") as batch_op:
        batch_op.drop_index("idx_leads_dealer_status")
        batch_op.drop_index("ix_leads_dealership_id")
        batch_op.drop_index("ix_leads_customer_id")
        batch_op.drop_constraint("uq_leads_idempotency_key", type_="unique")
        batch_op.drop_constraint("fk_leads_customer_id", type_="foreignkey")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("assigned_staff_id")
        batch_op.drop_column("budget_inr")
        batch_op.drop_column("purchase_timeline")
        batch_op.drop_column("qualification_reason")
        batch_op.drop_column("qualification_score")
        batch_op.drop_column("notes")
        batch_op.drop_column("vehicle_name")
        batch_op.drop_column("customer_id")
        batch_op.drop_column("requested_variant_id")
        batch_op.alter_column("variant_id", existing_type=sa.UUID(), nullable=False)
    op.drop_table("conversation_messages")
    op.drop_table("conversations")
    op.drop_table("consent_records")
    op.drop_table("customer_preferences")
    op.drop_table("customers")
    op.drop_table("dealership_inventory")
    op.drop_table("staff_memberships")
    op.drop_table("staff_users")
    op.drop_table("dealerships")

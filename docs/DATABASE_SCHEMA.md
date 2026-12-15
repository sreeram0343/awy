# AWY Database Schema & Migrations

AWY uses PostgreSQL (`postgresql+asyncpg://...`) as its authoritative production database and supports SQLite (`sqlite+aiosqlite:///./awy_dev.db`) strictly for local development and automated testing.

---

## 1. Alembic Migration Chain

| Revision | Down Revision | Summary |
| --- | --- | --- |
| `0001_initial_schema` | — | Core `vehicles`, `variants`, `specs`, `price_history`, `reviews`, and initial CRM tables |
| `0002_staff_credentials` | `0001_initial_schema` | Hashed expiring dealership bearer tokens (`staff_credentials`) |
| `0003_production_domain_schema` | `0002_staff_credentials` | Multi-tenant dealerships, `dealership_inventory`, `customers`, `customer_preferences`, `consent_records`, `conversations`, `conversation_messages`, `appointments` (slot collision unique index), `follow_up_tasks`, `agent_runs`, `tool_execution_records`, `approval_requests`, `customer_feedback`, `evaluation_results`, `audit_logs` |
| `0004_improvement_proposals` | `0003_production_domain_schema` | Governed `improvement_proposals` table linking baseline/candidate evaluation runs and human review state |
| `0005_ownership_and_complaints` | `0004_improvement_proposals` | Full post-purchase lifecycle tables: `owned_vehicles`, `service_appointments` (with active slot-collision guard), and `customer_complaints` |

---

## 2. Core Lifecycle Tables

Historical migrations retain legacy vehicle tables so upgrades preserve existing data. The runtime has no models or APIs for those tables.

### Customer Identity, Memory & Consent
- `customers` (`dealership_id`, `name`, `phone`, `email`, `preferred_language`)
- `customer_preferences` (`source IN ('confirmed','inferred')`, `confidence`, `expires_at`, `is_active`)
- `consent_records` (`purpose IN ('lead_contact','persistent_memory','appointment_booking','marketing')`, `granted`, `granted_at`, `withdrawn_at`)
- `conversations`, `conversation_messages` (multi-turn checkpoints + message logs)

### Pre-Purchase & Post-Purchase Operations
- `leads`
- `appointments` (test-drive requests with `uq_active_appointment_slot` constraint)
- `owned_vehicles` (`make`, `model`, `variant`, `category`, `fuel_type`, `odometer_km`, `next_service_due_km`, `next_service_due_date`, `warranty_expiry_date`, `warranty_km_limit`)
- `service_appointments` (`service_type`, `reported_issue`, `status`, `uq_active_service_slot` collision guard)
- `customer_complaints` (`category`, `severity`, `status`, `resolution_summary`, `escalated_to_manager`)
- `follow_up_tasks` (durable task queue for internal notifications & explicit unconfigured-channel tracking)

### Agent Observability & Self-Improvement Governance
- `agent_runs`, `tool_execution_records`, `approval_requests`, `customer_feedback`, `evaluation_results`, `improvement_proposals`, `audit_logs`

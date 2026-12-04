# AWY Security & Reliability Controls

AWY implements defense-in-depth across customer consent, dealership tenant isolation, staff authorization, deterministic tool execution, and runtime hardening. AWY does **not** claim external regulatory certifications without independent audit.

---

## 1. Authentication, Authorization & Tenant Isolation

- **Dealership Staff Tokens (`app/core/staff.py`):** Expiring SHA-256 hashed bearer tokens stored in `staff_credentials` with strict dealership scoping and role separation (`viewer` read access vs `manager` mutation access).
- **Frontend Session Handling (`StaffPortal.tsx`):** Staff credentials are verified against `GET /api/v1/leads/access`, kept in browser `sessionStorage` (`awy_staff_token`) only during active staff sign-in, and cleared on sign-out.
- **Customer-Scoped Queries:** Public/customer endpoints require explicit `customer_id`, `customer_phone`, or `dealership_id` scoping; cross-dealership data access is rejected.

## 2. Consent & Privacy Architecture

- **Consent-First Persistent Memory (`app/services/memory_service.py`):** Writing or reading long-term `CustomerPreference` records is denied (`403`) unless active `persistent_memory` consent is granted. Customers can view, edit, withdraw consent, or delete stored preferences at any time.
- **Consent-Gated CRM & Booking Actions:** Qualified lead dispatch, test-drive requests, and service appointments validate explicit customer consent before persisting contact requests. Bookings enter `requested` / `pending_confirmation` status and never auto-confirm.

## 3. Agentic Tool Sandboxing & Prompt Injection Defense

- **Typed Pydantic Registry (`app/tools/registry.py`):** LLMs never execute raw SQL or shell commands. All actions pass through `ToolExecutor` enforcing:
  - Pydantic schema validation (`app/tools/schemas.py`)
  - Backend permission tiers (`public`, `customer_consent`, `staff_viewer`, `staff_manager`)
  - Cross-dealership isolation checks
  - Bounded retries & execution timeouts
  - Idempotency keys and human `ApprovalRequest` queues for approval-gated writes
  - `sanitize_untrusted_text` filtering common prompt-injection markers
  - Full `ToolExecutionRecord` + `AuditLog` audit trails
- **Safety-Critical Escalation (`ownership_service.py`):** Mentions of brake failure, airbag warnings, steering lock, fuel leaks, or battery thermal faults refuse DIY diagnostics and escalate directly for qualified engineer inspection.
- **Governed Self-Improvement:** `ImprovementProposal` records require manager review (`approved` / `rejected` / `rolled_back`); no unreviewed prompt or code self-modification occurs automatically.

## 4. Network & Runtime Hardening

- Explicit `ALLOWED_ORIGINS` CORS configuration (no wildcard `*` when configured via env)
- Security response headers (`X-Content-Type-Options: nosniff`, `X-Request-ID` correlation, WebSocket payload/session caps)
- Secret exclusion enforced via `.gitignore` and non-secret `/api/v1/health/diagnostics` reporting

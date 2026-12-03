# AWY — User & Dealership Operational Journeys

## Journey 1: Buyer Discovery to Post-Purchase Ownership & Resolution (`/assistant`)

1. **Public Entry (`/`)**
   - Buyer opens `/` (*"With you, beyond the purchase."*) and launches **Talk to AWY** (`/assistant`) or **Explore Vehicles** (`/assistant?tab=vehicles`).

2. **Advocacy Discovery, Comparison & Finance (`AI Assistant`, `Explore Vehicles`, `Compare`, `Finance & EMI`)**
   - Buyer asks e.g. *"I need an automatic family car under ₹15 lakh. I drive around 50 kilometres every day."* (or in Malayalam).
   - LangGraph `supervisor` routes through `vehicle_discovery` + daily-commute advocacy analysis + `verification_handoff`, returning catalog-verified vehicles with pros, limitations, and monthly running-cost trade-offs.
   - Buyer compares shortlisted cars/motorcycles side by side and runs deterministic on-road + EMI calculations on `Finance & EMI`.

3. **Consented Test Drive Request (`Test Drives`)**
   - Buyer checks showroom availability and submits `POST /api/v1/leads/appointments/request` with explicit consent; request awaits dealership manager confirmation.

4. **Post-Purchase Vehicle Profile & Service Guidance (`My Vehicles` & `Ownership Support`)**
   - Months later, customer links their verified profile, registers or views their owned vehicle (`POST /api/v1/ownership/vehicles`), updates odometer (`PATCH /api/v1/ownership/vehicles/{id}/odometer`), and asks *"When is my next service due?"* or *"Explain my warranty coverage"*.
   - `ownership_support` returns odometer-grounded service due km/date, milestones, warranty terms/exclusions, and recall disclosure (or escalates immediately on safety-critical faults such as brake failure or airbag warnings).
   - Customer submits a consented service slot request (`POST /api/v1/ownership/service-appointments/request`).

5. **Complaint Resolution (`Ownership Support` or `AI Assistant`)**
   - Customer reports poor dealership service (`POST /api/v1/complaints` or via conversation). Persistent complaint record + internal escalation task (`FollowUpTask`) alert dealership staff while customer tracks resolution status.

6. **Privacy Controls (`Preferences & Privacy`)**
   - Customer inspects, edits, exports, withdraws `persistent_memory` consent, or deletes stored preferences (`/api/v1/memory/*`).

---

## Journey 2: Dealership Staff Operations (`/staff`)

1. **Authenticated Sign In (`GET /api/v1/leads/access`)**
   - Staff enters dealership bearer token stored strictly in `sessionStorage` during active session.
2. **Customers, Leads, Inventory & Test Drives (`Overview`, `Customers`, `Leads`, `Inventory`, `Appointments`)**
   - Staff views live SQL metrics, customer ownership counts, lead pipeline updates, vehicle inventory CRUD (`VehicleAdminModal`), and test-drive approvals.
3. **Service Requests & Complaints (`Service Requests`, `Customer Complaints`, `Follow-ups`)**
   - Service advisors/managers confirm, transition `in_service` -> `completed`, or cancel workshop slots; managers investigate, escalate, resolve, or close customer complaints with resolution summaries.
4. **Customer Intelligence, Regression Benchmarks & Governance (`Customer Intelligence`, `Agent Evaluation`, `Analytics`, `Administration`)**
   - Managers review feedback & CSAT telemetry, run the 6-scenario English/Malayalam evaluation benchmark (`POST /api/v1/operations/evaluate`), generate draft `ImprovementProposal` entries, approve/reject/roll back proposals, and verify `/api/v1/health/diagnostics`.

# AWY — User & Dealership Operational Journeys

## Journey 1: Buyer Automotive Discovery to Consented Test Drive (`/assistant`)

1. **Landing & Entry (`/`)**
   - Buyer visits `/` to understand AWY's bilingual English/Malayalam workflows and DPDP privacy stance.
   - Clicks **Talk to AWY** (`/assistant`) or **Explore Vehicles** (`/assistant?tab=vehicles`).

2. **Voice or Text Discovery (`AI Assistant`)**
   - Buyer types or speaks (e.g., *"Find automatic SUVs under ₹15 lakh"* or Malayalam equivalent).
   - Frontend connects over WebSocket (`/api/v1/voice/stream/{session_id}`) or falls back to `POST /api/v1/voice/text`.
   - Backend syncs vehicle catalog metadata (`vehicle_knowledge.sync_from_db`), executes LangGraph `awy_orchestrator.run_turn`, streams real states (`Processing` -> `Searching vehicles` -> `Speaking`), and returns grounded `VehicleCard` recommendations.

3. **Comparison & Shortlisting (`Compare` & `Saved Vehicles`)**
   - Buyer clicks **Compare** on 2–3 vehicles to inspect differences side by side (price, NCAP rating, fuel/EV range, ground clearance, boot space) and **Save Vehicle** to store shortlisted IDs in browser storage.

4. **Deterministic Pricing (`Finance & EMI`)**
   - Buyer launches EMI calculation from any vehicle card or the **Finance & EMI** tab.
   - Frontend queries `POST /api/v1/calculate/on-road-price` and `POST /api/v1/calculate/emi` using selected state code (`KL`, `KA`, `TN`, `MH`, `DL`), down payment, interest rate, and tenure.

5. **Test Drive Request (`Test Drives` or modal)**
   - Buyer selects showroom location, date, and preferred time slot and checks slot availability via `GET /api/v1/leads/appointments/availability`.
   - After providing name, phone, and explicit consent, buyer submits `POST /api/v1/leads/appointments/request`.
   - Booking starts in `requested` / `pending_confirmation` status and awaits dealership advisor confirmation (never auto-confirmed).

6. **Privacy & Consent Controls (`Settings`)**
   - Buyer registers/links a customer profile, reviews saved preferences, grants or withdraws `persistent_memory` consent (`POST /api/v1/memory/consent`), edits saved preferences, or deletes stored memory (`DELETE /api/v1/memory/preferences/{id}`).

---

## Journey 2: Dealership Staff Operations (`/staff`)

1. **Staff Sign In**
   - Advisor or manager enters dealership bearer token at `/staff`.
   - Frontend verifies `GET /api/v1/leads/access` and persists token strictly in `sessionStorage` for the active browser session.

2. **Overview & Appointment Confirmation**
   - Staff views real SQL counts (`leads_count`, `appointments_count`, `pending_tasks_count`, `agent_runs_count`) from `GET /api/v1/operations/overview`.
   - Managers confirm (`confirmed`), complete (`completed`), decline (`rejected`), or cancel (`cancelled`) test drive requests via `PATCH /api/v1/leads/appointments/{id}/status`.

3. **Lead Triage (`Customers & Leads`)**
   - Staff filters captured consented leads (`GET /api/v1/leads`), reads structured AI conversation handoff notes, and managers update pipeline stage (`new` -> `contacted` -> `test_drive_booked` -> `won`/`lost`).

4. **Inventory Governance (`Vehicle Inventory`)**
   - Managers add or update showroom vehicle entries via `VehicleAdminModal` (`POST/PUT/DELETE /api/v1/vehicles`).

5. **Follow-up Processing & Governed Agent Improvement (`Follow-ups`, `Agent Intelligence`, `Analytics`, `Administration`)**
   - Managers inspect follow-up tasks (`GET /api/v1/operations/tasks`) and trigger `POST /api/v1/operations/tasks/process`; internal tasks complete cleanly while external SMS/WhatsApp/email tasks honestly record unconfigured provider status instead of faking delivery.
   - Managers review queued `ApprovalRequest` items, run live multilingual LangGraph evaluations (`POST /api/v1/operations/evaluate`), generate draft `ImprovementProposal` entries from negative feedback/tool errors, approve or roll back proposals (`POST /api/v1/operations/proposals/{id}/review`), and inspect `/api/v1/health/diagnostics`.

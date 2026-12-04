# AWY — Product Specification

**Product Name:** AWY — Agent With You  
**Category:** Self-Improving Agentic AI Platform for Automotive Customer Advocacy  
**Tagline:** *With you, beyond the purchase.*  
**Primary Domain:** Indian automotive dealerships supporting cars and motorcycles across the complete buyer-to-ownership lifecycle.  
**Supported Languages:** English (`en`) and Malayalam (`ml`).

---

## 1. Product Scope and Boundaries

AWY is exclusively an automotive customer advocacy and dealership operations platform. Generic personal assistants, research bots, coding assistants, unrelated workspace tools (GitHub/Notion/Slack/personal email), fake metrics, fake testimonials, and simulated notifications are excluded.

### Full Customer Lifecycle Capabilities

1. **Customer Advocacy & Vehicle Discovery**
   - Hybrid retrieval combining FastEmbed (`BAAI/bge-small-en-v1.5`), BM25, Reciprocal Rank Fusion (RRF), and SQL hard filters over 20 seeded Indian cars and motorcycles.
   - Daily-commute & lifestyle evaluation (`customer_advocacy`, `daily_km` cost-suitability hints, pros/cons, and commercial neutrality disclosure).
2. **Comparison & Deterministic Finance**
   - Side-by-side verified specification comparison (`Compare`) and backend-computed Kerala/Karnataka/Tamil Nadu/Maharashtra/Delhi on-road price, insurance, and EMI schedules (`POST /api/v1/calculate/on-road-price`, `POST /api/v1/calculate/emi`).
3. **Consented Leads & Test-Drive Coordination**
   - Explicit customer consent checks (`POST /api/v1/leads/dispatch`, `POST /api/v1/leads/appointments/request`) entering `requested` / `pending_confirmation` status without auto-confirming showroom slots.
4. **Post-Purchase Ownership, Service & Warranty (`My Vehicles` & `Ownership Support`)**
   - `OwnedVehicle` profiles linked to verified customers (`POST /api/v1/ownership/vehicles`), odometer updates, manufacturer-grounded maintenance interval schedules (`GET /api/v1/ownership/service-schedule`), warranty coverage & exclusions (`GET /api/v1/ownership/warranty`), recall attribution, and safety-critical symptom escalation.
   - Workshop service appointment requests (`POST /api/v1/ownership/service-appointments/request`) with slot collision prevention and staff confirmation workflows.
5. **Complaint Resolution & Self-Improving Governance**
   - Persistent `CustomerComplaint` tracking (`POST /api/v1/complaints`, staff transitions `PATCH /api/v1/complaints/{id}/status`) coupled with internal `FollowUpTask` escalation.
   - Measured `CustomerFeedback`, `AgentRun` traces, 6-scenario multilingual LangGraph regression evaluations (`POST /api/v1/operations/evaluate`), and human-reviewed `ImprovementProposal` governance (`0004_improvement_proposals`).

---

## 2. Application Architecture

| Route | Experience | Navigation Items |
| --- | --- | --- |
| `/` | Public Website | Customer workflows, bilingual advocacy overview, dealership operations, DPDP privacy principles |
| `/assistant` | Customer Workspace | `AI Assistant`, `Explore Vehicles`, `Compare`, `Finance & EMI`, `Test Drives`, `My Vehicles`, `Ownership Support`, `History`, `Preferences & Privacy` |
| `/staff` | Dealership Workspace | `Overview`, `Customers`, `Leads`, `Inventory`, `Appointments`, `Service Requests`, `Customer Complaints`, `Follow-ups`, `Customer Intelligence`, `Agent Evaluation`, `Analytics`, `Administration` |

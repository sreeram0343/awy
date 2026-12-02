# AWY — Product Specification

**Product Name:** AWY — Agent With You  
**Tagline:** *Your Automotive Journey, Simplified.*  
**Primary Domain:** Voice-first agentic automotive sales, buyer intelligence, and dealership operations platform for Indian car and motorcycle dealerships.  
**Supported Languages:** English (`en`) and Malayalam (`ml`).

---

## 1. Product Scope and Boundaries

AWY is exclusively an automotive platform. Non-automotive features (general productivity tools, code assistants, generic research bots, personal email/calendar/Slack/Notion integrations, fabricated analytics, and simulated customer notifications) are outside product scope and removed.

### Core Capabilities

1. **Automotive Vehicle Discovery & Comparison**
   - Hybrid retrieval combining FastEmbed dense embeddings (`BAAI/bge-small-en-v1.5`), BM25 sparse keyword search, Reciprocal Rank Fusion (RRF), and SQL hard-constraint filters (`category`, `fuel_type`, `transmission`, budget ceiling).
   - Seeded pilot catalog of 20 Indian market vehicles spanning SUVs, hatchbacks, sedans, electric vehicles, and motorcycles.
   - Side-by-side comparison across ex-showroom pricing, safety ratings, mileage/EV range, dimensions, and verified technical specs.

2. **Deterministic On-Road Pricing & EMI Engine**
   - State-aware RTO road tax calculation (`KL`, `KA`, `TN`, `MH`, `DL`), IRDAI-structured third-party/own-damage insurance estimation, FASTag & registration charges, and reducing-balance loan amortization executed on the FastAPI backend (`POST /api/v1/calculate/on-road-price`, `POST /api/v1/calculate/emi`).

3. **Unified Voice + Text Automotive Assistant**
   - Bilingual text and voice sessions (`/api/v1/voice/sessions`, `POST /api/v1/voice/text`, `WS /api/v1/voice/stream/{session_id}`) routed through a stateful 8-node LangGraph supervisor (`awy_orchestrator`) with SQL checkpointing and explicit lifecycle states (`Ready`, `Connecting`, `Listening`, `Processing`, `Searching vehicles`, `Calculating`, `Awaiting confirmation`, `Speaking`, `Interrupted`, `Error`).
   - ElevenLabs TTS brokering when `ELEVENLABS_API_KEY` is configured, or browser `SpeechSynthesis` / text fallback when external voice credentials are absent (never fake tone audio).

4. **Consent-Governed Customer Memory**
   - Explicit opt-in consent (`persistent_memory`) required before storing long-term buyer preferences (`GET/POST/PUT/DELETE /api/v1/memory/*`), supporting DPDP-aligned preference viewing, editing, export, consent withdrawal, and deletion.

5. **Dealership CRM, Appointments & Operations**
   - Buyer test drive submissions enter `requested` / `pending_confirmation` status via `POST /api/v1/leads/appointments/request` with database-backed concurrent slot guards.
   - Authenticated dealership staff (`viewer`, `manager`) triage leads (`GET/PATCH /api/v1/leads*`), manage vehicle inventory (`POST/PUT/DELETE /api/v1/vehicles*`), confirm/complete/cancel appointments, process internal follow-up tasks (`GET/POST /api/v1/operations/tasks*`), and execute real LangGraph evaluations (`POST /api/v1/operations/evaluate`, `GET /api/v1/operations/evaluation`).

6. **Governed Improvement Loop**
   - Persistent `CustomerFeedback`, `AgentRun`, `ToolExecutionRecord`, `EvaluationResult`, and `ImprovementProposal` models (`alembic` revision `0004_improvement_proposals`).
   - Staff managers generate draft proposals from persisted negative feedback or failed tool runs (`POST /api/v1/operations/proposals/generate`) and explicitly `approved`, `rejected`, or `rolled_back` (`POST /api/v1/operations/proposals/{id}/review`). No unreviewed prompt/code self-modification occurs automatically.

---

## 2. Three-Experience Frontend Architecture

| Route | Experience | Purpose |
| --- | --- | --- |
| `/` | Public Website | Explains AWY buyer workflows, voice discovery, dealership operations, and privacy principles with primary CTAs (`Explore Vehicles`, `Talk to AWY`, `For Dealerships`, `Sign In`) and zero fabricated metrics/testimonials. |
| `/assistant` | Customer Application | Focused buyer workspace (`AI Assistant`, `Explore Vehicles`, `Compare`, `Finance & EMI`, `Test Drives`, `Saved Vehicles`, `History`, `Settings`). Excludes CRM, staff inventory editing, agent management, and operations telemetry. |
| `/staff` | Dealership Staff Portal | Expiring bearer-token authenticated portal (`Overview`, `Customers & Leads`, `Vehicle Inventory`, `Appointments`, `Follow-ups`, `Agent Intelligence`, `Analytics`, `Administration`). |

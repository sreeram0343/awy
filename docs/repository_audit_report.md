# AWY Automotive - Repository Audit & Architectural Health Report

**Repository Target:** `AWY Automotive (Agent With You)`  
**Audit Date:** November 2, 2026  
**Auditor Mode:** Autonomous Code Reviewer & Full-Stack Systems Specialist  
**Execution Context:** Windows (PowerShell) • Python 3.12.10 (`venv`) • Node.js / Next.js 16.4.0 • Docker Engine Offline  

---

## 1. Executive Summary

The AWY repository is an ambitious, voice-first automotive sales intelligence platform featuring a sophisticated Next.js 16 frontend interface and a passing backend test suite (19/19 passed). However, the project is currently in a **vibe-coded early prototype stage (~35% true operational readiness)**: core architectural components—including PostgreSQL persistence, Qdrant hybrid vector retrieval, staff JWT authentication, and LangGraph multi-agent orchestration—are either completely bypassed, running on in-memory Python dictionaries, or simulated via hardcoded heuristic mocks.

---

## 2. Tech Stack & Architecture Map

```mermaid
graph TD
    subgraph Frontend ["Frontend Client (Next.js 16.4.0 Turbopack / React 19)"]
        UI_Home["Home Dashboard & Central Workspace"]
        UI_Catalog["Vehicle Catalog & Comparison Views"]
        UI_CRM["Dealership CRM & Leads Pipeline"]
        UI_Finance["Finance & Reducing-Balance EMI"]
        UI_Voice["Voice Assistant & Audio Visualizer"]
    end

    subgraph BackendGateway ["Backend API Gateway (FastAPI)"]
        Router["API v1 Gateway Router"]
        EP_Vehicles["/api/v1/vehicles (In-Memory Array)"]
        EP_Leads["/api/v1/leads & /appointments (In-Memory Array)"]
        EP_Finance["/api/v1/financial (Hardcoded State Rules)"]
        EP_Search["/api/v1/search (Phase 0 Stub)"]
        EP_Voice["/api/v1/voice (/session, /text, /stream WebSocket)"]
        EP_Health["/api/v1/health (Postgres + Qdrant Ping)"]
    end

    subgraph SimulatedEngine ["Simulated Agent & Reasoning Layer"]
        VoiceService["VoiceService (Pattern Matching / Local Cadence Synth)"]
        VK["VehicleKnowledge (Static Catalog Dictionary)"]
        GeminiProxy["Google GenAI Client (Inactive - No Key)"]
        ElevenLabsProxy["ElevenLabs Service (Inactive - No Key)"]
    end

    subgraph DormantStorage ["Dormant Persistence Layer"]
        PG[(PostgreSQL 16 pgvector - Defined in Alembic & Docker, Unused in API)]
        QD[(Qdrant Vector DB - Falls back to local directory / Unpopulated)]
    end

    Frontend -->|Hardcoded http://localhost:8000 & ws://| Router
    Router --> EP_Vehicles
    Router --> EP_Leads
    Router --> EP_Finance
    Router --> EP_Search
    Router --> EP_Voice
    Router --> EP_Health

    EP_Voice --> VoiceService
    VoiceService --> VK
    VoiceService -.-> GeminiProxy
    VoiceService -.-> ElevenLabsProxy
    EP_Health -.-> PG
    EP_Health -.-> QD
```

### Verified Services & Dependencies
* **Frontend:**
  * **Framework:** Next.js 16.4.0 (App Router, Turbopack, React 19.3.0, `@tailwindcss/turbopack`, Tailwind CSS v4).
  * **TypeScript:** TypeScript 5 with zero compilation errors (`tsc --noEmit` exits with status code 0).
  * **Networking & State:** Client React state, raw native `fetch` and browser `WebSocket` with hardcoded `localhost:8000` URLs.
* **Backend API Gateway:**
  * **Framework:** FastAPI `>=0.110.0`, Uvicorn `>=0.28.0`, Pydantic v2 (`pydantic>=2.6.4`, `pydantic-settings>=2.2.1`).
  * **Data Layer (Configured but Bypassed):** SQLAlchemy 2.0 (`sqlalchemy[asyncio]>=2.0.28`, `greenlet>=3.0.0`, `asyncpg`, `aiosqlite`, `alembic>=1.13.1`).
  * **Vector & Retrieval:** `qdrant-client>=1.8.0`, `rank_bm25>=0.2.2`.
  * **AI & Voice:** `google-genai` (attempted import), native `wave`/`struct` sine-cadence synthesizer, ElevenLabs REST client wrapper.
* **Infrastructure / Orchestration:**
  * `docker-compose.yml` specifying `pgvector/pgvector:pg16`, `qdrant/qdrant:v1.8.4`, and `api` service. *(Docker daemon is currently offline on host).*

---

## 3. Health & Measurement Matrix

| Metric | Status | Details |
| :--- | :--- | :--- |
| **Backend Test Suite** | **PASS (100%)** | **19 passed, 0 failed** in 8.55s across 5 test modules (`pytest -v`). Overrides DB to in-memory SQLite (`sqlite+aiosqlite:///:memory:`). |
| **Backend Bytecode Compilation** | **PASS** | `python -m compileall app` executed across all directories with **0 syntax errors**. |
| **Frontend TypeScript Build** | **PASS** | `npx tsc --noEmit` exited with **0 type errors**. Production static generation (`next build`) succeeded (4/4 pages). |
| **Frontend Linting (`eslint`)** | **FAIL** | **47 problems (28 errors, 19 warnings)**. Fails React 19 rules: synchronous `setState` in `useEffect`, function hoisting/immutability errors, impure `Date.now()` / `Math.random()`. |
| **Security Advisory Check** | **CRITICAL WARNING** | Next.js 16.4.0 triggers `SecurityFatalError` during build due to known CVEs in Next.js. |
| **Environment Readiness** | **DEFICIENT** | No `.env` file exists (only [`.env.example`](file:///c:/Users/Thinkpad/Desktop/awy/awy/.env.example)). Missing `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID`. |
| **Database Connectivity** | **OFFLINE** | Local ports 5432 (Postgres) and 6333 (Qdrant) are closed. Backend `/health` endpoint reports degraded. |
| **Working Tree Cleanliness** | **DIRTY** | **10 modified files**, **23 untracked files** (including major services and UI components). |

---

## 4. Feature Breakdown Table

| Feature / Module | Status | Current Behavior | Blockers / Next Step |
| :--- | :--- | :--- | :--- |
| **Vehicle Catalog & Filtering** (`/api/v1/vehicles`) | **Partial** | Queries in-memory list `VERIFIED_INVENTORY` (6 static vehicles). Multi-param filtering works in memory. | Connect to PostgreSQL tables (`vehicles`, `variants`, `specs`, `price_history`). Add pagination. |
| **Vehicle Admin CRUD** (`POST/PUT/DELETE /vehicles`) | **Broken / Stubbed** | Mutations modify the in-memory Python array in-place. Wipes on backend restart. No auth checks. | Implement ORM session write queries and restrict with admin JWT permissions. |
| **Vehicle Search** (`/api/v1/search`) | **Stubbed** | Returns hardcoded empty result: `total_matches=0, results=[]`. | Implement dense vector Qdrant query + sparse BM25 hybrid fusion. |
| **Financial / On-Road Price** (`/api/v1/financial`) | **Partial** | `calculate_on_road_price` applies flat hardcoded 12% RTO + 3% GST regardless of state code. `calculate_emi` uses deterministic reducing balance formula. | Integrate database-driven state tax brackets (`price_history.state_code`) and dynamic bank interest rates. |
| **Test Drive Booking Modal** ([`TestDriveModal.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/TestDriveModal.tsx)) | **Broken** | Form submits `POST` to `http://localhost:8000/api/v1/leads`. Backend route does not exist (returns 405). Component catches error and fake-succeeds. | Point frontend to `/api/v1/leads/appointments` or `/dispatch`. Remove deceptive fake-success catch block. |
| **Dealership CRM & Leads** (`/api/v1/leads`) | **Partial** | Stores leads & appointments in `IN_MEMORY_LEADS` and `IN_MEMORY_APPOINTMENTS`. Unauthenticated read/write. | Persist to `leads` table in Postgres. Add staff authentication middleware. |
| **Voice Assistant Streaming** (`/api/v1/voice/stream`) | **Partial** | Bidirectional WebSocket handles state transitions, live transcripts, and interruption signals. Speech playback uses synthetic sine-cadence WAV tones when ElevenLabs is missing. | Connect live Google Gemini Realtime WebSocket proxy or ElevenLabs conversational WebSockets. |
| **Multi-Agent Orchestration** | **Stubbed** | Architecture docs describe a 7-agent LangGraph engine. Actual code uses string `if "schedule" in text` keyword matching inside `voice_service.py`. | Introduce LangGraph workflow with typed `AgentState` and structured tool routing. |
| **Agent Evaluation Suite** (`/api/v1/voice/evaluation`) | **Stubbed** | Returns static vanity mock metrics (`benchmark_score: 98.2`, `intent_accuracy: 97.4%`). | Replace with genuine test-runner harness evaluating against synthetic ground-truth dataset. |
| **Dealership Staff Auth** | **Missing** | No JWT middleware, login routes, password hashing, or token verification exists. | Implement FastAPI OAuth2/JWT bearer authentication and Next.js session guards. |

---

## 5. Critical Issues & Tech Debt

### A. Immediate Runtime & Integration Blockers
1. **Broken Endpoint Route in Test Drive Booking:**
   * [`TestDriveModal.tsx:37`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/TestDriveModal.tsx#L37) sends a `POST` request to `http://localhost:8000/api/v1/leads`.
   * [`app/api/v1/endpoints/leads.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/leads.py) only exposes `POST /api/v1/leads/dispatch` and `POST /api/v1/leads/appointments`.
   * The call fails with `405 Method Not Allowed`, and the frontend silently swallows it in a `catch` block, showing a false booking confirmation to the user.
2. **Next.js Known Security Vulnerability:**
   * The installed Next.js version (`16.4.0`) is flagged with known vulnerabilities causing `SecurityFatalError` during builds.
3. **ESLint / React 19 Lint Failures (28 Errors):**
   * Next.js build passes on retry, but `npm run lint` fails with 28 compiler/lint errors across 8 components (synchronous `setState` inside `useEffect`, variable hoisting in cleanup hooks, and impure function calls during rendering).

### B. Architectural Decoupling & Ephemeral State
1. **Total Bypassing of PostgreSQL & Alembic Schema:**
   * Production-grade SQLAlchemy models ([`Vehicle`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/models/vehicle.py), [`Variant`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/models/variant.py), [`Spec`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/models/spec.py), [`Lead`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/models/lead.py)) and Alembic migration `0001_initial_schema.py` exist in the repo.
   * However, [`vehicles.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/vehicles.py) and [`leads.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/leads.py) exclusively read and mutate Python in-memory lists. No data is ever saved to PostgreSQL.
2. **Missing LangGraph Dependency:**
   * The documentation specifies LangGraph for supervisor orchestration, but `langgraph` is completely absent from [`requirements.txt`](file:///c:/Users/Thinkpad/Desktop/awy/awy/requirements.txt). The backend instead relies on basic keyword regex routing.

### C. Security & Privacy Exposures
1. **Exposed Customer PII with Zero Authentication:**
   * `GET /api/v1/leads` returns raw customer names, phone numbers, and emails.
   * `PATCH /api/v1/leads/{id}/status` and vehicle deletion endpoints are completely unauthenticated.
2. **Hardcoded URLs in Client Components:**
   * 15+ frontend components directly hardcode `http://localhost:8000` or `ws://localhost:8000`, preventing staging or Docker containerized deployments.

### D. Dead & Redundant Code Artifacts
* [`AgentIntelligence.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/AgentIntelligence.tsx): 390 lines of dead code (never imported).
* [`Header.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/Header.tsx): Dead component superseded by [`TopHeader.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/TopHeader.tsx).
* [`VehicleCatalog.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/VehicleCatalog.tsx): 590 lines of duplicate catalog logic superseded by [`VehicleCatalogView.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/VehicleCatalogView.tsx).

---

## 6. Prioritized Action Plan

To transition this project from a vibe-coded simulation into a stable, production-ready automotive AI platform, follow this sequential 5-step roadmap:

### Step 1: Environment Stabilization & Git Baseline
1. Commit the pending 33 modified/untracked files onto a dedicated feature branch (`feat/vibe-prototype-baseline`).
2. Create `.env` from `.env.example` with local fallback configurations.
3. Replace hardcoded `http://localhost:8000` strings across frontend components with `process.env.NEXT_PUBLIC_API_URL || ""`.
4. Fix the 28 ESLint errors in the frontend components (resolve `useEffect` setState loops and function hoisting).

### Step 2: Fix Broken API Contracts
1. Harmonize [`TestDriveModal.tsx`](file:///c:/Users/Thinkpad/Desktop/awy/awy/frontend/components/TestDriveModal.tsx) and [`leads.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/leads.py): map test drive submissions to `POST /api/v1/leads/appointments` and lead inquiries to `POST /api/v1/leads/dispatch`.
2. Remove deceptive fake-success `catch` blocks in form submissions so client errors are properly handled and reported.

### Step 3: Wire Relational Persistence (SQLAlchemy & PostgreSQL)
1. Start PostgreSQL (either via local service or Docker container).
2. Execute `alembic upgrade head` and verify table creation.
3. Refactor [`vehicles.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/vehicles.py) and [`leads.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/leads.py) to replace `VERIFIED_INVENTORY` and `IN_MEMORY_LEADS` with standard SQLAlchemy async queries (`select(Vehicle).options(...)`, `session.add(lead)`).
4. Run [`init_db.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/db/init_db.py) to seed the database with the verified vehicle catalog.

### Step 4: Hybrid Search & Vector Ingestion
1. Start Qdrant and execute collection initialization for `automotive_reviews`.
2. Implement dense + sparse BM25 retrieval inside [`app/api/v1/endpoints/search.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/api/v1/endpoints/search.py) to replace the Phase 0 empty stub.
3. Ingest brochure specs and customer review embeddings into Qdrant.

### Step 5: Implement Authentication & Multi-Agent Engine
1. Add JWT token authentication middleware on CRM routes (`/api/v1/leads`) and admin vehicle mutations.
2. Add `langgraph` to `requirements.txt` and replace the naive keyword matching in [`voice_service.py`](file:///c:/Users/Thinkpad/Desktop/awy/awy/app/services/voice_service.py) with the multi-agent state graph specified in `architecture.md`.

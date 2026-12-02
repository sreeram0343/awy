# AWY Development Status

**2 December 2026.** Authorized GitHub repository: `sreeram0343/awy`, consolidated development branch: `develop/awy-production` (reconciled from `main` and `recovery/awy-development`). AWY targets Indian automotive dealerships with English and Malayalam customer experiences.

See also: [Product Specification](PRODUCT_SPEC.md) • [Environment Setup](ENV_SETUP.md) • [User & Dealership Journeys](USER_JOURNEYS.md).

---

## Component Assessment

| Component | Classification | Evidence and Remaining Gap |
| --- | --- | --- |
| Repository reconciliation & CI | COMPLETED | `main` and `recovery/awy-development` reconciled onto `develop/awy-production`; `AGENTS.md`, `.githooks/pre-push`, and `.github/workflows/ci.yml` active. |
| Production schema & migrations | COMPLETED | Alembic chain `0001_initial_schema` -> `0002_staff_credentials` -> `0003_production_domain_schema` -> `0004_improvement_proposals` verified (`alembic upgrade head` on SQLite). Live PostgreSQL validation pending local Postgres service. |
| Unified catalog & pilot retrieval | COMPLETED | `catalog_service.py` backs `/api/v1/vehicles` and `/api/v1/search` over 20 seeded Indian vehicles (`vehicles`, `variants`, `specs`, `price_history`, `dealership_inventory`). FastEmbed + BM25 + RRF benchmark verified. |
| Finance backend | COMPLETED | Deterministic state-wise on-road pricing (`KL`, `KA`, `TN`, `MH`, `DL`), IRDAI insurance, and reducing-balance EMI calculations wired to `FinanceCalculator.tsx` (no fabricated client math). |
| Multi-agent orchestration (LangGraph) | COMPLETED | 8-node `StateGraph` (`supervisor`, `vehicle_discovery`, `vehicle_knowledge`, `finance`, `lead_qualification`, `appointment_coordination`, `customer_advocacy`, `verification_handoff`) with SQL checkpointing and bounded turns. |
| Voice + text unified channel | PARTIAL | `AutomotiveAssistant.tsx` + `/api/v1/voice/*` orchestrate `awy_orchestrator.run_turn`, real WebSocket states, and ElevenLabs config/fallback without fake tone audio. Live hardware mic/speaker and external ElevenLabs/Gemini API keys require runtime keys in `.env`. |
| Persistent customer memory | COMPLETED | Consent-governed `persistent_memory` opt-in/withdraw, preference view/edit, export, and deletion via `/api/v1/memory/*` and `CustomerPrivacyView.tsx`. |
| Dealership CRM, follow-ups & proposals | COMPLETED | SQL `crm_service.py`, concurrent appointment slot guard, honest external channel failure reporting on `FollowUpTask`, and governed `ImprovementProposal` generation/review (`approved`/`rejected`/`rolled_back`). |
| Three-experience frontend | COMPLETED | Rebuilt `/`, `/assistant`, and `/staff` routes cleanly removing non-automotive assistant/productivity/CRM bloat from customer views. `npm run lint` (0 errors), `npx tsc --noEmit`, and `npm run build` pass. |
| Automated verification | COMPLETED | Backend `pytest tests -q`: **101 passed**; frontend ESLint + `tsc --noEmit` + `next build` pass cleanly on local SQLite + embedded Qdrant. Live Playwright E2E and external PostgreSQL/Docker staging pending runtime environment. |
| Staff identity & authorization | COMPLETED | Expiring bearer credentials (`viewer`, `manager`), `sessionStorage` staff portal token lifecycle (`StaffPortal.tsx`), and `/api/v1/health/diagnostics` readiness view. |
| Observability & deployment | PARTIAL | `X-Request-ID`, security headers, `/health/live`, `/health/ready`, `/health/diagnostics`, `/metrics`, Dockerfiles, and `docker-compose.prod.yml` present. Live Docker/PostgreSQL staging pending Docker daemon. |

---

## Pilot Readiness Summary

- **Verified locally (code + automated tests + build):**
  - Core product boundaries enforced across backend and frontend
  - 3-experience Next.js UI (`/`, `/assistant`, `/staff`) verified by lint, TypeScript, and static production build
  - Database migrations (`0001`–`0004`), pilot ingestion (20 vehicles, idempotent), and 101 backend pytest cases passing
- **Environment / credential dependent (documented in `docs/ENV_SETUP.md`):**
  - `GEMINI_API_KEY` for live LLM natural language synthesis (falls back cleanly to deterministic grounded automotive synthesis)
  - `ELEVENLABS_API_KEY` (+ optional `ELEVENLABS_AGENT_ID`) for live neural TTS/voice synthesis
  - External PostgreSQL (`DATABASE_URL`) and container staging via Docker Compose
  - End-to-end live browser Playwright smoke verification against running frontend + backend servers

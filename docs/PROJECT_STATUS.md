# AWY development status

**2 December 2026.** GitHub repository `sreeram0343/awy`, consolidated development branch `develop/awy-production` (reconciled from `main` and `recovery/awy-development`). AWY targets Indian automotive dealerships with English and Malayalam customer interactions.

## Component assessment

| Component | Classification | Evidence and remaining gap |
| --- | --- | --- |
| Repository reconciliation & CI | COMPLETED | `main` and `recovery/awy-development` reconciled onto `develop/awy-production`; `AGENTS.md`, `.githooks/pre-push`, and `.github/workflows/ci.yml` configured. |
| Production schema & migrations | COMPLETED | Alembic `0001_initial_schema` -> `0002_staff_credentials` -> `0003_production_domain_schema` verified upgrade/downgrade/upgrade on SQLite. Live PostgreSQL validation pending local Postgres service. |
| Unified catalog & pilot retrieval | COMPLETED | `catalog_service.py` backs `/api/v1/vehicles` and `/api/v1/search` resolution from SQL (`vehicles`, `variants`, `specs`, `price_history`, `dealership_inventory`). Pilot ingestion + 35-query hybrid search benchmark pass. |
| Finance backend | COMPLETED | Deterministic state-wise on-road pricing, IRDAI insurance, and reducing-balance EMI engines verified by unit and HTTP tests. |
| Multi-agent orchestration (LangGraph) | COMPLETED | 8-node `StateGraph` (`supervisor`, `vehicle_discovery`, `vehicle_knowledge`, `finance`, `lead_qualification`, `appointment_coordination`, `customer_advocacy`, `verification_handoff`) with SQL checkpoint persistence and bounded steps. |
| Typed tool execution platform | COMPLETED | 19 registered Pydantic-validated tools with backend-enforced permissions, cross-tenant isolation, approval requests (`ApprovalRequest`), idempotency keys, and prompt-injection filtering. |
| Persistent customer memory | COMPLETED | Consent-governed working, episodic, semantic (`CustomerPreference`), and task memory with grant/withdraw/delete/export endpoints. |
| Dealership CRM & follow-up tasks | COMPLETED | In-memory arrays replaced by SQL `crm_service.py` with explicit lead/appointment state machines, concurrent slot double-booking prevention, and durable follow-up tasks with retry/dead-letter handling. |
| Evaluation & feedback | COMPLETED | Persistent `CustomerFeedback` and `EvaluationResult` records, real `/api/v1/operations/evaluate` suite, and `AnalyticsView.tsx` wired to measured telemetry. Static vanity scores removed. |
| Bilingual voice intelligence | PARTIAL | Session creation, WebSocket payload/message bounds, `transcript_required` guard, ElevenLabs key brokering, and honest `unconfigured` fallback (no fake tone audio). Live device mic/speaker and live ElevenLabs/Gemini keys remain UNVERIFIED. |
| Frontend experience | PARTIAL | Clean Next.js 16.4.6 install, ESLint (`0` errors), TypeScript (`0` errors), production `next build`, env-based `frontend/lib/api.ts`, and fixed `TestDriveModal` -> `/appointments/request`. Automated Playwright browser E2E pending. |
| Staff identity & authorization | COMPLETED | Dealership-scoped expiring bearer credentials (`viewer`, `manager`), vehicle write protection, and `/staff` CRM sign-in verified. |
| Observability & deployment | PARTIAL | `X-Request-ID`, security headers, `/health/live`, `/health/ready`, `/metrics`, multi-stage non-root Dockerfiles, and `docker-compose.prod.yml` added. Live Docker/staging run pending Docker daemon. |

## Pilot acceptance gates: 70% (7 / 10 verified)

1. Clean local install, lint, typecheck & build — **VERIFIED**
2. Repeatable pilot ingestion & hybrid retrieval — **VERIFIED**
3. Deterministic finance API calculations — **VERIFIED**
4. Dealership-scoped staff authentication & isolation — **VERIFIED**
5. Durable SQL CRM, unified catalog, concurrent slot guard & typed tools — **VERIFIED**
6. Consent-aware customer memory & LangGraph SQL checkpoints — **VERIFIED**
7. Measured feedback, real LangGraph evaluations & telemetry UI — **VERIFIED**
8. Live device-tested English/Malayalam voice with provider keys — **PENDING EXTERNAL CREDENTIALS/HARDWARE**
9. Playwright browser E2E customer-to-staff verification — **PENDING**
10. Staged container deployment & PostgreSQL/backup drill — **PENDING DOCKER/STAGING ENVIRONMENT**

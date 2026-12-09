# AWY Development Status

**3 December 2026.** Authorized GitHub repository: `sreeram0343/awy` • Development branch: `develop/awy-production`. AWY targets Indian automotive dealerships across the complete pre-purchase, purchase, and post-purchase customer advocacy lifecycle in English (`en`) and Malayalam (`ml`).

See also: [Product Specification](PRODUCT_SPEC.md) • [Environment Setup](ENV_SETUP.md) • [User Journeys](USER_JOURNEYS.md) • [Agent Architecture](AGENT_ARCHITECTURE.md) • [Database Schema](DATABASE_SCHEMA.md) • [Security](SECURITY.md) • [Testing](TESTING.md).

---

## Component Assessment

| Component | Classification | Evidence and Remaining Gap |
| --- | --- | --- |
| Repository & CI | COMPLETED | `sreeram0343/awy`, `.githooks/pre-push`, `AGENTS.md`, and `.github/workflows/ci.yml` enforced on `develop/awy-production`. |
| Production schema & migrations | COMPLETED | Alembic chain `0001`–`0005` (`0005_ownership_and_complaints` adding `owned_vehicles`, `service_appointments`, `customer_complaints`) verified upgrade/downgrade/upgrade on SQLite. Live PostgreSQL validation pending local Postgres instance. |
| Unified catalog & hybrid RAG | COMPLETED | SQL `catalog_service.py` + FastEmbed (`BAAI/bge-small-en-v1.5`) + BM25 + RRF over 20 Indian cars and motorcycles (`pilot_vehicles.json`). |
| Deterministic finance backend | COMPLETED | State-aware RTO, IRDAI insurance, and reducing-balance EMI engines wired to `FinanceCalculator.tsx`. |
| 10-node LangGraph & advocacy | COMPLETED | `supervisor`, `customer_advocacy` (commute suitability + conflict disclosure), `vehicle_discovery`, `vehicle_knowledge`, `finance`, `lead_qualification`, `appointment_coordination`, `ownership_support`, `customer_resolution`, `verification_handoff` via SQL checkpoints. |
| Typed tool sandbox | COMPLETED | Full Section 11 registry (`search_vehicles` through `record_customer_feedback`, including ownership/service/complaint tools) with Pydantic validation, permissions, idempotency, prompt-injection sanitization, and audit logs. |
| Post-purchase ownership & complaints | COMPLETED | Customer `My Vehicles` & `Ownership Support` + Dealership `Customers`, `Service Requests`, & `Customer Complaints` wired to persistent SQL services and safety-critical escalation guards. |
| Voice + text unified channel | PARTIAL | Bilingual `AutomotiveAssistant.tsx` + `/api/v1/voice/*` orchestrate real speech/text turns with honest `unconfigured` fallback when `ELEVENLABS_API_KEY` / `GEMINI_API_KEY` are unset. Live mic/speaker hardware and external provider keys remain pending runtime config. |
| Consent-governed customer memory | COMPLETED | Explicit opt-in `persistent_memory`, withdrawal, correction, export, and deletion via `/api/v1/memory/*` and `CustomerPrivacyView.tsx`. |
| Dual-workspace Next.js frontend | COMPLETED | Clean `/`, `/assistant` (9 Customer nav tabs), and `/staff` (12 Dealership nav tabs) built cleanly (`npm run lint` 0 errors, `npx tsc --noEmit`, `npm run build` static routes `/`, `/assistant`, `/staff`). |
| Automated verification | COMPLETED | `pytest tests -q`: **103 passed** (including Section 18 E2E lifecycle test & 6-scenario regression suite); frontend lint/tsc/build exit `0`. Live Playwright browser run and Docker/PostgreSQL staging pending runtime containers. |

---

## Browser verification update, 7 December 2026

The live Chromium suite covers discovery and pricing of a seeded Swift, consented test-drive submission and manager verification of the requested slot after a page reload. The staff workspace now displays the appointment fields returned by the CRM API. The local run applied all five Alembic migrations on PostgreSQL 16 and verified 20 catalog models and 80 review vectors in remote Qdrant. See the [reproduction instructions](TESTING.md#live-browser-handoff) for local setup. At commit `431bbda`, the browser and frontend jobs passed and the backend pytest job failed. [GitHub Actions run](https://github.com/sreeram0343/awy/actions/runs/47762550326).

The full SQLite suite on the baseline `98e0aa9` and on the browser changes returned 94 passed and 13 failed. The failing voice and lifecycle tests include calls to a missing speech-synthesis method and provider-response contract mismatches.

## Voice agent update, 7 December 2026

The voice API again supports recorded English and Malayalam audio through Gemini, ElevenLabs speech synthesis, and session credentials for WebSocket and WebRTC clients. A muted browser turn renders the assistant reply and skips synthesis. The full backend suite passed all 110 tests. Chromium verified the muted Malayalam turn against FastAPI. Configured-provider tests used simulated responses. Live microphone, speaker, and provider-account verification remain open.

## Next Milestones (Environment / External-Dependent)

1. Configure runtime `.env` (`DATABASE_URL` PostgreSQL + optional `GEMINI_API_KEY` and `ELEVENLABS_API_KEY`).
2. Verify bilingual speech on real devices with configured providers.
3. Execute container deployment drill with `docker-compose.prod.yml` and PostgreSQL backup/restore check.

## Release assessment, 9 December 2026

**Pilot software is testable end to end. General availability still needs verified customer identity, verified manufacturer data, and live device/provider qualification.** The December 3 component classifications describe implementation progress. Use the evidence below to assess release readiness.

| Product capability | Verification and remaining boundary |
| --- | --- |
| Public website and workspace navigation | Chromium opens the public site, all nine customer views, and all twelve manager views. Navigation checks establish rendering. They do not exercise every control on each screen. |
| Discovery and comparison | Seed ingestion and backend tests exercise hybrid retrieval, constraints, catalog details and comparison. Chromium checks a seeded Swift and recovery from a catalog outage. Results depend on the pilot dataset and its freshness. |
| Advocacy, finance, leads and test drives | Agent and finance tests exercise commute advice, prices, EMI and consent. Chromium checks the displayed finance values, appointment persistence after reload, separate sales consent, lead contact details and a manager's stage change. |
| Ownership, service, warranty and complaints | Lifecycle tests cover registration, schedule guidance, collision prevention, safety escalation and staff resolution. Service guidance includes pilot reference rules. Manufacturer-specific warranty and live recall coverage require authoritative data agreements and validation. |
| Privacy and staff access | API tests cover consent withdrawal, customer memory, roles and dealership boundaries. Customer lookup currently accepts contact details and customer routes use profile identifiers. Production access to personal records requires verified customer sessions and an enrollment/recovery policy before onboarding real customers. |
| Agent evaluation, feedback and supervised changes | Tests exercise tool approvals, stored feedback, multilingual scenarios and the proposal review lifecycle. A benchmark pass establishes behavior on those scenarios only. |
| Voice | English and Malayalam API tests use simulated Gemini and ElevenLabs responses. Chromium verifies a muted Malayalam turn. Paid-account permissions, actual recognition accuracy, audible output, and interruption on real devices remain unverified. |
| Operations and recovery | CI includes a disposable production Compose startup, public/customer/staff route probes, PostgreSQL catalog dump and restoration into a second database. A complete incident rehearsal also requires vector backups, operational secrets, target infrastructure and an agreed recovery objective. |

The Compose drill targets fresh stores. For existing Qdrant volumes, follow the vendor-supported intermediate upgrade sequence or rebuild a fresh collection from source and validate it before switching traffic.

# Testing Guide

## Backend (Windows PowerShell & Linux)

```powershell
# 1. Initialize local database & pilot ingestion
cd c:\Users\Thinkpad\Desktop\awy\awy
$py = "C:\Users\Thinkpad\Desktop\awy\venv\Scripts\python.exe"
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"
$env:QDRANT_LOCAL_PATH = ".\qdrant_storage"

& $py -m compileall -q app scripts tests
& $py -m alembic upgrade head
& $py scripts/ingest_data.py
& $py -m pytest tests -q
```

## Frontend

```powershell
cd c:\Users\Thinkpad\Desktop\awy\awy\frontend
npm run lint
npx tsc --noEmit
npm run build
```

## Coverage Scope
- `tests/test_lifecycle_advocacy.py`: Section 11 tool registry completeness and Section 18 end-to-end buyer-to-ownership lifecycle (commute advocacy, deterministic EMI, consented test drive, owned vehicle service interval, warranty terms, safety-critical escalation, service booking slot conflict, complaint creation + staff resolution, and 6-scenario regression evaluation).
- `tests/test_phase1_persistence.py`: SQL persistence across restarts, concurrent double-booking prevention, appointment state machine, manager auth on vehicle mutations, cross-dealership isolation.
- `tests/test_phase2_agents_and_tools.py`: Tool permissions, approval gate, prompt-injection sanitizer, full English/Malayalam LangGraph discovery & handoff flows.
- `tests/test_phase6_7_8_11.py`: Consent-aware memory grant/withdrawal, persistent feedback, real LangGraph evaluation suite, liveness/readiness/diagnostics/metrics probes, governed `ImprovementProposal` review lifecycle.
- `tests/test_staff_access.py`, `tests/test_financial_*.py`, `tests/test_hybrid_search.py`, `tests/test_knowledge_base.py`, `tests/test_voice.py`, `tests/test_vehicle_intelligence_and_voice.py`, `tests/test_endpoints_extended.py`.

## Live browser handoff

The `browser` CI job runs desktop Chromium against the production Next.js build, FastAPI, PostgreSQL 16 with pgvector, and remote Qdrant. The test prices a seeded Swift, submits a consented request, and signs in as a manager in a separate session to check the vehicle, date, time and status after reload.

To reproduce on Linux, activate the project's Python environment and run the following from the repository root. Use fresh disposable stores for each run. The fixture creates one real booking for the following week. The example uses loopback ports 15432 and 16333 for the stores and requires free ports 3000 and 8100 for Playwright's servers.

```bash
docker run -d --rm --name awy-browser-pg -p 127.0.0.1:15432:5432 \
  -e POSTGRES_DB=awy_browser -e POSTGRES_PASSWORD=awy_test pgvector/pgvector:pg16
docker run -d --rm --name awy-browser-qdrant -p 127.0.0.1:16333:6333 qdrant/qdrant:v1.20.0

export DATABASE_URL=postgresql+asyncpg://postgres:awy_test@127.0.0.1:15432/awy_browser
export QDRANT_URL=http://127.0.0.1:16333
export NEXT_PUBLIC_API_URL=http://127.0.0.1:8100
pip install -r requirements.txt
until docker exec awy-browser-pg pg_isready -U postgres; do sleep 1; done
curl --fail --retry 20 --retry-connrefused --retry-delay 1 "$QDRANT_URL/readyz"
alembic upgrade head
python scripts/ingest_data.py
python -m scripts.verify_browser_seed
AWY_E2E_STAFF_TOKEN=$(python -m scripts.staff_access issue browser-manager apex-kerala-01 manager --hours 1)
export AWY_E2E_STAFF_TOKEN
(cd frontend && npm ci && npm run build && npx playwright install --with-deps --only-shell chromium && npm run test:e2e)
unset AWY_E2E_STAFF_TOKEN
docker stop awy-browser-pg awy-browser-qdrant
```

## Voice agent

The browser suite also exercises a muted Malayalam turn through the assistant and FastAPI. It checks the rendered reply and verifies that the request skips speech synthesis. To run only this scenario with the seeded stores and frontend build above, use `npm run test:e2e -- e2e/voice.spec.ts` in `frontend`.

The backend voice tests cover English and Malayalam text turns, recorded-audio transcription, silence, provider outages, session credentials, and MP3 playback payloads. Configured-provider tests use simulated Gemini and ElevenLabs responses. Live speech quality and physical microphone capture require separate device verification.

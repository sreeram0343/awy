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

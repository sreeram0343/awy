# Testing Guide

## Backend (Windows PowerShell & Linux)
```bash
# 1. Initialize disposable local DB and run pilot ingestion
alembic upgrade head
python scripts/ingest_data.py

# 2. Run full backend suite (unit, persistence, LangGraph, hybrid search, staff auth)
pytest tests -q
```

## Frontend
```bash
cd frontend
npm ci
npm run lint
npx tsc --noEmit
npm run build
```

## Coverage Scope
- `tests/test_phase1_persistence.py`: SQL persistence across restarts, concurrent double-booking prevention, appointment state machine, manager auth on vehicle mutations, cross-dealership isolation.
- `tests/test_phase2_agents_and_tools.py`: Tool permissions, approval gate, prompt-injection sanitizer, full English/Malayalam LangGraph master acceptance scenario.
- `tests/test_phase6_7_8_11.py`: Consent-aware memory grant/withdrawal, persistent feedback, real LangGraph evaluation suite, liveness/readiness/metrics probes.
- `tests/test_staff_access.py`, `tests/test_financial_*.py`, `tests/test_hybrid_search.py`, `tests/test_knowledge_base.py`, `tests/test_voice.py`, `tests/test_vehicle_intelligence_and_voice.py`, `tests/test_endpoints_extended.py`.

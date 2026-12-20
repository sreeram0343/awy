# Deployment & Operations Guide

## Environments
- **Local Development**: SQLite (`DATABASE_URL=sqlite+aiosqlite:///./awy_dev.db`), or Docker Compose (`docker-compose.yml`).
- **Staging / Production**: `docker-compose.prod.yml` isolates `postgres` (`pgvector/pgvector:pg16`) on an internal network (`awy_internal`) with no public database ports, runs non-root multi-stage `Dockerfile` and `frontend/Dockerfile`, and applies `alembic upgrade head` prior to starting Uvicorn.

## Required Environment Variables
See `.env.example`:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL`
- `SECRET_KEY` (required in production; replace development default)
- `NEXT_PUBLIC_API_URL` (frontend build/runtime backend origin)
- Optional AI/Voice providers: `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `ELEVENLABS_AGENT_ID`, `ELEVENLABS_MODEL_ID`

## Database Migrations & Rollback
```bash
alembic upgrade head
# Roll back one revision if needed:
alembic downgrade -1
```

## Health & Observability
- `GET /api/v1/health/live` — process liveness
- `GET /api/v1/health/ready` — returns HTTP 503 if SQL DB is unreachable
- `GET /api/v1/metrics` — request volume, 5xx count, mean latency
- Every response includes `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`.

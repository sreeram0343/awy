# AWY — Environment & Local Setup Guide

Never commit `.env` files, API keys, or bearer tokens to Git. Use `awy/.env.example` as a template.

---

## 1. Environment Variables

### Backend Core Variables (`awy/.env`)

| Variable | Required? | Default / Example | Purpose |
| --- | --- | --- | --- |
| `APP_ENV` | Recommended | `development` | Runtime mode (`development` or `production`) |
| `DATABASE_URL` | Required | `sqlite+aiosqlite:///./awy_dev.db` (dev) or `postgresql+asyncpg://...` (prod) | Async SQLAlchemy connection string |
| `SECRET_KEY` | Required in prod | Change default in production | Signing key for backend security operations |
| `ALLOWED_ORIGINS` | Recommended | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated CORS allowlist |
| `QDRANT_LOCAL_PATH` | Optional (local Qdrant) | `./qdrant_storage` | Embedded Qdrant disk directory when `QDRANT_URL` is unset |
| `QDRANT_URL` | Optional (server/cloud Qdrant) | `http://localhost:6333` | Remote Qdrant HTTP URL (overrides `QDRANT_HOST`/`QDRANT_PORT`) |
| `QDRANT_HOST` / `QDRANT_PORT` | Optional | `localhost` / `6333` | Host/port fallback when `QDRANT_URL` is blank |
| `QDRANT_COLLECTION_NAME` | Optional | `automotive_reviews` | Vector collection for vehicle knowledge retrieval |
| `EMBEDDING_MODEL` | Optional | `BAAI/bge-small-en-v1.5` | FastEmbed dense model (`384` dims) |

### Optional External AI & Voice Provider Keys (`awy/.env`)

| Variable | Required? | Purpose | Fallback Behavior When Unset |
| --- | --- | --- | --- |
| `LLM_PROVIDER` | Optional (`gemini`) | Selects configured generative LLM adapter | Deterministic grounded automotive synthesis (`_local_agent_reasoning` + LangGraph tools) |
| `GEMINI_API_KEY` | Optional | Google Gemini API key for natural response phrasing | Grounded deterministic catalog & finance responses |
| `GEMINI_MODEL` | Optional | Default `gemini-2.0-flash` | — |
| `ELEVENLABS_API_KEY` | Optional | Enables ElevenLabs TTS audio output (`/api/v1/voice/tts`) & live config | Honest `"status": "unconfigured"` response + browser text/Web Speech fallback |
| `ELEVENLABS_VOICE_ID` | Optional | Default `21m00Tcm4TlvDq8ikWAM` | — |
| `ELEVENLABS_AGENT_ID` | Optional | Conversational AI signed-URL agent ID | Local WS/HTTP LangGraph voice orchestration |
| `ELEVENLABS_MODEL_ID` | Optional | Default `eleven_multilingual_v2` | — |
| `QDRANT_API_KEY` | Optional | Cloud Qdrant authentication key | Embedded local Qdrant or unauthenticated Docker Qdrant |

### Frontend Variables (`awy/frontend/.env.local`)

| Variable | Required? | Default | Purpose |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_API_ORIGIN` | Optional | `http://localhost:8000` | Backend HTTP origin |
| `NEXT_PUBLIC_WS_ORIGIN` | Optional | Derived from `NEXT_PUBLIC_API_ORIGIN` | WebSocket origin for `/api/v1/voice/stream/{session_id}` |

---

## 2. Local Verification Commands (Windows PowerShell)

### Backend Setup & Tests

```powershell
cd c:\Users\Thinkpad\Desktop\awy\awy
$py = "C:\Users\Thinkpad\Desktop\awy\venv\Scripts\python.exe"
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"
$env:QDRANT_LOCAL_PATH = ".\qdrant_storage"

& $py -m alembic upgrade head
& $py scripts/ingest_data.py
& $py -m pytest tests -q
```

### Start Backend Server

```powershell
cd c:\Users\Thinkpad\Desktop\awy\awy
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"
C:\Users\Thinkpad\Desktop\awy\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Inspect non-secret runtime diagnostics at `GET http://127.0.0.1:8000/api/v1/health/diagnostics`.

### Frontend Lint, Typecheck, Build & Dev Server

```powershell
cd c:\Users\Thinkpad\Desktop\awy\awy\frontend
npm run lint
npx tsc --noEmit
npm run build
npm run dev
```

---

## 3. Creating a Dealership Staff Token Locally

Staff credentials live in the `staff_credentials` table and are issued via `app.core.staff` (`hash_staff_token` + expiring bearer records). Do not store production bearer secrets in frontend files or repository commits; enter your local token interactively at `/staff`.

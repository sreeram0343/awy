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

### Optional External AI & Voice Provider Keys (`awy/.env`)

| Variable | Required? | Purpose | Fallback Behavior When Unset |
| --- | --- | --- | --- |
| `LLM_PROVIDER` | Optional (`gemini`) | Selects configured generative LLM adapter | Deterministic grounded automotive synthesis (`_local_agent_reasoning` + LangGraph tools) |
| `GEMINI_API_KEY` | Optional | Google Gemini API key for natural response phrasing | Local preference discovery and deterministic finance |
| `GEMINI_MODEL` | Optional | Default `gemini-3.8-flash` (text & web research only) | — |
| `GEMINI_FALLBACK_MODEL` | Optional | Default `gemini-3.5-flash-lite` (fallback on HTTP `429 RESOURCE_EXHAUSTED`) | — |
| `TTS_PROVIDER` | Defaults to `elevenlabs` | Only accepted speech provider | ElevenLabs |
| `ELEVENLABS_API_KEY` | For speech | Server-side key with TTS access | Text and explicit error |
| `ELEVENLABS_VOICE_ID` | For speech | Custom voice accessible to this key | No default voice |
| `ELEVENLABS_VOICE_NAME` | Optional | Exact display name checked before synthesis (requires voice read access) | Check returned ID and nonempty name |
| `ELEVENLABS_AGENT_ID` | Optional | Conversational AI signed-URL agent ID | Local WS/HTTP LangGraph voice orchestration |
| `ELEVENLABS_MODEL_ID` | Optional | Default `eleven_multilingual_v2` | — |

### Frontend Variables (`awy/frontend/.env.local`)

| Variable | Required? | Default | Purpose |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Required on Vercel | `http://localhost:8000` in development | HTTPS backend origin for HTTP and WebSocket calls. See [Vercel deployment](../frontend/README.md). |
| `NEXT_PUBLIC_API_BASE_URL` | Optional legacy alternative | Unset | Used when `NEXT_PUBLIC_API_URL` is absent. An existing `/api/v1` suffix is accepted. |

---

## 2. Local Verification Commands (Windows PowerShell)

### Backend Setup & Tests

```powershell
cd c:\Users\Thinkpad\Desktop\awy\awy
$py = "C:\Users\Thinkpad\Desktop\awy\venv\Scripts\python.exe"
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"

& $py -m alembic upgrade head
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

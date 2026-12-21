# AWY — Agent With You

*With you, beyond the purchase.*

Live calls require HTTPS or localhost and microphone permission. During a call, AWY detects speech locally and sends short WAV clips to the backend for Gemini transcription. It tries the configured lightweight fallback model first for speech. Browser recognition is a fallback when capture or server transcription is unavailable. Speak over a reply to interrupt it, or tap Interrupt. End call stops microphone capture. Mute Audio only silences playback.

AWY is a voice-first, self-improving agentic AI platform for automotive customer advocacy and dealership operations across Indian car and motorcycle dealerships (English & Malayalam), supporting pre-purchase discovery, deterministic financing, test drives, post-purchase vehicle ownership, maintenance & warranty guidance, and complaint resolution across four routes. Open `/` for the landing page, `/login` for account access, `/assistant` for the customer workspace and `/staff` for dealership operations. New customers can use `/login?mode=register` with the existing Google authentication provider.

See the [Vercel deployment guide](frontend/README.md), [Product Specification](docs/PRODUCT_SPEC.md), [Environment Setup](docs/ENV_SETUP.md), [User Journeys](docs/USER_JOURNEYS.md), [Agent Architecture](docs/AGENT_ARCHITECTURE.md), [Database Schema](docs/DATABASE_SCHEMA.md), [Security Controls](docs/SECURITY.md), [Testing Guide](docs/TESTING.md), and [Verified Project Status](docs/PROJECT_STATUS.md).

---

## 🚀 Quick Start Guide

### Prerequisites
- **Python 3.11+** (Python 3.13 tested)
- *(Optional for Containerization)* **Docker & Docker Compose**

---

### Option 1: Standalone Local Run (No Docker Required)

Select SQLite for local development. The assistant needs only SQL for planning and memory. Gemini and ElevenLabs are optional for background fact checks and speech.

#### 1. Activate the Virtual Environment
On Windows (PowerShell):
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Or create a new one if starting from scratch)*:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### 2. Initialize the database
```powershell
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"
python -m alembic upgrade head
```

#### 3. Start the FastAPI Dev Server
```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 4. Open Interactive API Documentation
- **Swagger UI**: [http://localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)
- **ReDoc**: [http://localhost:8000/api/v1/redoc](http://localhost:8000/api/v1/redoc)
- **Health Check**: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

---

### Option 2: Docker Compose development stack

Runs PostgreSQL 16 with the `pgvector` extension and FastAPI inside isolated containers.

```bash
docker compose up --build -d
```
To view logs:
```bash
docker compose logs -f api
```
To stop:
```bash
docker compose down
```

---

## 🧪 Running Automated Tests

Run the tests against a disposable SQL database after applying migrations.
```powershell
pytest -v
```

---

## 📡 Sample API Requests

### 1. Start a conversation

Send a POST request to `/api/v1/voice/text` with `{"session_id":"example","text":"I need an SUV under 15 lakh","synthesize_audio":false}`. Reuse the session ID for follow-up answers.

### 2. On-Road Price Estimation (`POST /api/v1/calculate/on-road-price`)
```bash
curl -X POST "http://localhost:8000/api/v1/calculate/on-road-price" \
  -H "Content-Type: application/json" \
  -d '{
    "state_code": "MH",
    "ex_showroom_price": 1100000.0
  }'
```

### 3. Reducing-Balance EMI Calculation (`POST /api/v1/calculate/emi`)
```bash
curl -X POST "http://localhost:8000/api/v1/calculate/emi" \
  -H "Content-Type: application/json" \
  -d '{
    "total_price": 1250000.0,
    "down_payment": 250000.0,
    "tenure_months": 60,
    "annual_interest_rate": 9.5
  }'
```

---

## 🏗️ Architecture & Core Components

- `app/agents/discovery.py` collects preferences and calls the reducing-balance EMI engine.
- `app/agents/graph.py` saves each conversation and routes service, ownership and handoff requests.
- `app/services/voice_service.py` handles speech and optional background fact checks for automotive questions.

## Staff CRM pilot

Run `python -m alembic upgrade head` on a fresh database. Existing development databases initialized with `create_all` need a schema comparison before adopting Alembic. Keep the same `DATABASE_URL` for migrations, issuance and the API.

From a private operator terminal, use `python -m scripts.staff_access issue STAFF_ID DEALERSHIP_ID viewer` or replace `viewer` with `manager`. The command prints a personal credential once and stores its digest. Deliver it privately. The default lifetime is eight hours. Reissuing for the same staff ID rotates the credential. Use `python -m scripts.staff_access revoke STAFF_ID` to withdraw access.

Start the frontend from `frontend` with `npm ci` and `npm run dev`, then open `/staff`. Development defaults to the API at localhost:8000. Vercel builds require `NEXT_PUBLIC_API_URL` at build time. Other production builds default to same-origin `/api/v1`. Use HTTPS and a trusted API origin. Managers can update lead status and request appointments. The dealer must separately confirm availability.

The [live browser testing guide](docs/TESTING.md#live-browser-handoff) covers the customer test-drive request and dealership handoff using disposable PostgreSQL.

AWY's voice API supports Gemini transcription and ElevenLabs speech synthesis. Typed and muted turns work without provider credentials. See the [voice test guide](docs/TESTING.md#voice-agent).

See the [December release assessment](docs/PROJECT_STATUS.md#release-assessment-9-december-2026) for feature coverage, the disposable deployment drill, and remaining pilot qualification work.

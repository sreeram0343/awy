# AWY — Agent With You

*With you, beyond the purchase.*

AWY is a voice-first, self-improving agentic AI platform for automotive customer advocacy and dealership operations across Indian car and motorcycle dealerships (English & Malayalam), supporting pre-purchase discovery, verified comparisons, deterministic financing, test drives, post-purchase vehicle ownership, maintenance & warranty guidance, and complaint resolution across three web routes (`/` Public Website, `/assistant` Customer Workspace, and `/staff` Dealership Operations Portal).

See the [Product Specification](docs/PRODUCT_SPEC.md), [Environment Setup](docs/ENV_SETUP.md), [User Journeys](docs/USER_JOURNEYS.md), [Agent Architecture](docs/AGENT_ARCHITECTURE.md), [Database Schema](docs/DATABASE_SCHEMA.md), [Security Controls](docs/SECURITY.md), [Testing Guide](docs/TESTING.md), and [Verified Project Status](docs/PROJECT_STATUS.md).

---

## 🚀 Quick Start Guide

### Prerequisites
- **Python 3.11+** (Python 3.13 tested)
- *(Optional for Containerization)* **Docker & Docker Compose**

---

### Option 1: Standalone Local Run (No Docker Required)

Select SQLite explicitly for local development. Qdrant falls back to embedded storage when the remote service is unavailable. The first ingestion downloads the embedding model. Run ingestion and the API sequentially when using the same embedded Qdrant directory.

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

#### 2. Run Data Ingestion (Initial Setup)
Ingests the 20 pilot Indian vehicles (specs, multi-state pricing, and review vectors):
```powershell
$env:DATABASE_URL = "sqlite+aiosqlite:///./awy_dev.db"
python scripts/ingest_data.py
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

Runs PostgreSQL 16 with the `pgvector` extension, Qdrant Vector Engine, and FastAPI inside isolated containers.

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

Run the full suite in the same shell after ingestion, using dedicated development stores. The knowledge-base tests write to the configured database and vector collection.
```powershell
pytest -v
```

To run only the hybrid search benchmark with latency printouts:
```powershell
pytest tests/test_hybrid_search.py -v -s
```

---

## 📡 Sample API Requests

### 1. Hybrid Search (`POST /api/v1/search`)
Query with natural language hard constraints (enforces category, price ceiling, and ABS type):
```bash
curl -X POST "http://localhost:8000/api/v1/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "bikes with dual-channel ABS under 2L",
    "top_k": 3
  }'
```

### 2. Vehicle catalog detail (`GET /api/v1/vehicles/{id}`)
Retrieve one entry from the six-vehicle demonstration catalog:
```bash
curl "http://localhost:8000/api/v1/vehicles/11111111-1111-1111-1111-111111111111"
```

### 3. Vehicle Comparison Matrix (`GET /api/v1/vehicles/compare/matrix`)
Compare multiple vehicles side-by-side:
```bash
curl "http://localhost:8000/api/v1/vehicles/compare/matrix?ids=<UUID_1>,<UUID_2>"
```

### 4. On-Road Price Estimation (`POST /api/v1/calculate/on-road-price`)
```bash
curl -X POST "http://localhost:8000/api/v1/calculate/on-road-price" \
  -H "Content-Type: application/json" \
  -d '{
    "state_code": "MH",
    "ex_showroom_price": 1100000.0
  }'
```

### 5. Reducing-Balance EMI Calculation (`POST /api/v1/calculate/emi`)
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

- **`app/services/query_parser.py`**: Rule-based natural language query understanding that extracts hard constraints (budget ceilings, 2W vs 4W categories, ABS types, NCAP safety ratings) before semantic vector search to eliminate semantic drift.
- **`app/services/embedding_service.py`**: Local CPU-optimized embedding pipeline via FastEmbed (`BAAI/bge-small-en-v1.5`, 384 dimensions).
- **`app/services/bm25_service.py`**: Sparse Okapi BM25 engine for technical nomenclature, trims, and feature codes.
- **`app/services/hybrid_search_service.py`**: Combines dense vector retrieval with BM25 using Reciprocal Rank Fusion (RRF).
- **`app/services/ingestion_service.py`**: Idempotent data ingestion with SHA-256 chunk hashing and version auditing.

## Staff CRM pilot

Run `python -m alembic upgrade head` on a fresh database **before** the ingestion script creates tables. Existing development databases initialized with `create_all` need a schema comparison before adopting Alembic. Keep the same `DATABASE_URL` for migrations, issuance and the API.

From a private operator terminal, use `python -m scripts.staff_access issue STAFF_ID DEALERSHIP_ID viewer` or replace `viewer` with `manager`. The command prints a personal credential once and stores its digest. Deliver it privately. The default lifetime is eight hours. Reissuing for the same staff ID rotates the credential. Use `python -m scripts.staff_access revoke STAFF_ID` to withdraw access.

Start the frontend from `frontend` with `npm ci` and `npm run dev`, then open `/staff`. Development defaults to the API at localhost:8000. Production builds use same-origin `/api/v1` unless `NEXT_PUBLIC_API_BASE_URL` is set at build time. Use HTTPS and a trusted API origin. Managers can update lead status and request appointments. The dealer must separately confirm availability.

The [live browser testing guide](docs/TESTING.md#live-browser-handoff) covers the customer test-drive request and dealership handoff using disposable PostgreSQL and Qdrant services.

AWY's voice API supports Gemini transcription and ElevenLabs speech synthesis. Typed and muted turns work without provider credentials. See the [voice test guide](docs/TESTING.md#voice-agent).

See the [December release assessment](docs/PROJECT_STATUS.md#release-assessment-9-december-2026) for feature coverage, the disposable deployment drill, and remaining pilot qualification work.

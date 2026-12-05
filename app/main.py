from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import logger
from app.core.observability import ObservabilityMiddleware
from app.api.v1.router import api_router
from app.services.qdrant_service import qdrant_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handler for FastAPI application lifecycle."""
    diag = settings.get_diagnostics()
    llm_diag = diag["services"]["gemini_llm"]
    tts_diag = diag["services"]["elevenlabs_voice"]
    logger.info(
        "Starting %s env=%s db=%s llm_provider=%s llm_model=%s llm_configured=%s tts_provider=%s voice_id=%s tts_model=%s tts_configured=%s",
        settings.PROJECT_NAME,
        diag["environment"],
        diag["database_engine"],
        llm_diag["provider"],
        llm_diag["model"],
        llm_diag["configured"],
        tts_diag["provider"],
        tts_diag["voice_id"] or "unconfigured",
        tts_diag["model_id"],
        tts_diag["configured"],
    )
    if diag["security"]["secret_key_is_default"] and settings.active_env == "production":
        logger.warning("SECRET_KEY is using the development default in production mode.")

    # Initialize vector store collection asynchronously on startup
    try:
        await qdrant_service.init_collection()
    except Exception as e:
        logger.warning(f"Qdrant collection initialization warning: {e}")

    yield

    logger.info(f"Shutting down {settings.PROJECT_NAME}...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AWY Automotive Assistant - Production Backend API (Specs, Vector Search, Financials, CRM Leads)",
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# Configure Observability & Security Headers
app.add_middleware(ObservabilityMiddleware)

# Configure explicit CORS origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Idempotency-Key"],
)

# Include API V1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", include_in_schema=False)
async def root():
    return {
        "project": settings.PROJECT_NAME,
        "status": "running",
        "docs": f"{settings.API_V1_STR}/docs",
        "health": f"{settings.API_V1_STR}/health"
    }

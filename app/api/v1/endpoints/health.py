import time
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db, database_url
from app.services.qdrant_service import qdrant_service
from app.schemas.health import APIEnvelope, SystemHealthData, DatabaseHealth, QdrantHealth
from app.core.config import settings
from app.core.observability import metrics_collector

router = APIRouter()


@router.get("/health/live", response_model=APIEnvelope[dict])
async def liveness_probe():
    """Lightweight process liveness check."""
    return APIEnvelope[dict](data={"status": "alive", "app_name": settings.PROJECT_NAME})


@router.get("/health/ready", response_model=APIEnvelope[dict])
async def readiness_probe(db: AsyncSession = Depends(get_db)):
    """Readiness probe: fails with 503 if critical database dependency is unavailable."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database dependency not ready: {type(exc).__name__}",
        ) from exc
    qdrant_res = await qdrant_service.check_health()
    return APIEnvelope[dict](
        data={
            "status": "ready" if qdrant_res.get("status") == "healthy" else "degraded",
            "database": "healthy",
            "qdrant": qdrant_res.get("status", "unhealthy"),
        }
    )


@router.get("/metrics", response_model=APIEnvelope[dict])
async def get_runtime_metrics():
    """Expose collected request volume, error counts, and average latency."""
    return APIEnvelope[dict](data=metrics_collector.snapshot())


@router.get("/health/diagnostics", response_model=APIEnvelope[dict])
async def environment_diagnostics():
    """Expose non-secret environment and provider readiness status."""
    return APIEnvelope[dict](data=settings.get_diagnostics())


@router.get("/health", response_model=APIEnvelope[SystemHealthData])
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Health check endpoint verifying:
    1. PostgreSQL database connectivity & query execution latency
    2. Qdrant vector database connectivity & collection status
    """
    # 1. Check DB connectivity
    db_start = time.perf_counter()
    db_status = "healthy"
    db_error = None
    try:
        await db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - db_start) * 1000, 2)
    except Exception as e:
        db_status = "unhealthy"
        db_error = str(e)
        db_latency_ms = round((time.perf_counter() - db_start) * 1000, 2)

    db_health = DatabaseHealth(
        status=db_status,
        engine="postgresql+asyncpg" if "postgresql" in database_url else "sqlite",
        latency_ms=db_latency_ms,
        error=db_error,
    )

    # 2. Check Qdrant connectivity
    qdrant_res = await qdrant_service.check_health()
    qdrant_health = QdrantHealth(
        status=qdrant_res.get("status", "unhealthy"),
        host=qdrant_res.get("host", settings.QDRANT_HOST),
        port=qdrant_res.get("port", settings.QDRANT_PORT),
        collection_exists=qdrant_res.get("collection_exists", False),
        collections=qdrant_res.get("collections"),
        error=qdrant_res.get("error"),
    )

    overall_status = (
        "healthy" if (db_status == "healthy" and qdrant_health.status == "healthy") else "degraded"
    )

    data = SystemHealthData(
        app_name=settings.PROJECT_NAME,
        environment=settings.ENVIRONMENT,
        database=db_health,
        qdrant=qdrant_health,
        overall_status=overall_status,
    )

    return APIEnvelope[SystemHealthData](data=data)

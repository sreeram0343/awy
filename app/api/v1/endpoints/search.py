from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.health import APIEnvelope
from app.schemas.search import HybridSearchRequest, HybridSearchResponse
from app.services.catalog_service import catalog_service
from app.services.hybrid_search_service import hybrid_search_service

router = APIRouter()


@router.post("", response_model=APIEnvelope[HybridSearchResponse])
async def search_vehicles(
    payload: HybridSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Production-grade hybrid search endpoint combining dense vectors (Qdrant)
    with sparse BM25 keyword matching and strict hard-constraint enforcement.
    Resolves each match to its authoritative catalog record.
    """
    response_data = await hybrid_search_service.search(payload)
    for item in response_data.results:
        target_id = item.variant_id or item.vehicle_id
        if target_id:
            record = await catalog_service.get_vehicle_by_id(db, target_id)
            if record is not None:
                item.metadata["catalog_record"] = record
    return APIEnvelope[HybridSearchResponse](data=response_data)

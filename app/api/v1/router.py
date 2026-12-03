from fastapi import APIRouter
from app.api.v1.endpoints import (
    agents,
    complaints,
    financial,
    health,
    leads,
    memory,
    operations,
    ownership,
    search,
    vehicles,
    voice,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(vehicles.router, prefix="/vehicles", tags=["Vehicles"])
api_router.include_router(search.router, prefix="/search", tags=["Search"])
api_router.include_router(financial.router, prefix="/calculate", tags=["Financial"])
api_router.include_router(leads.router, prefix="/leads", tags=["Leads"])
api_router.include_router(voice.router, prefix="/voice", tags=["Voice"])
api_router.include_router(agents.router, prefix="/agents", tags=["Agents"])
api_router.include_router(memory.router, prefix="/memory", tags=["Memory"])
api_router.include_router(operations.router, prefix="/operations", tags=["Operations"])
api_router.include_router(ownership.router, prefix="/ownership", tags=["Ownership"])
api_router.include_router(complaints.router, prefix="/complaints", tags=["Complaints"])

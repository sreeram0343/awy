from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.staff import require_manager
from app.db.session import get_db
from app.models.staff import StaffCredential
from app.schemas.health import APIEnvelope
from app.services.catalog_service import DEFAULT_DEALERSHIP_ID, catalog_service

router = APIRouter()


@router.get("", response_model=APIEnvelope[List[Dict[str, Any]]])
async def list_vehicles(
    query: Optional[str] = Query(None, description="Search keyword for make, model, or variant"),
    make: Optional[str] = Query(None, description="Filter by automotive brand"),
    category: Optional[str] = Query(None, description="Filter by body type / category"),
    fuel_type: Optional[str] = Query(None, description="Petrol, Diesel, Electric, Hybrid, CNG"),
    transmission: Optional[str] = Query(None, description="Manual, Automatic, etc."),
    min_price: Optional[float] = Query(None, description="Minimum ex-showroom price in INR"),
    max_price: Optional[float] = Query(None, description="Maximum ex-showroom price in INR"),
    min_ncap: Optional[int] = Query(None, description="Minimum NCAP safety rating (1-5)"),
    dealership_id: str = Query(DEFAULT_DEALERSHIP_ID, description="Dealership tenant ID"),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    Search and filter verified automotive catalog from the database.
    """
    results = await catalog_service.list_vehicles(
        db=db,
        query=query,
        make=make,
        category=category,
        fuel_type=fuel_type,
        transmission=transmission,
        min_price=min_price,
        max_price=max_price,
        min_ncap=min_ncap,
        dealership_id=dealership_id,
        limit=limit,
        offset=offset,
    )
    return APIEnvelope[List[Dict[str, Any]]](data=results)


@router.get("/compare/matrix", response_model=APIEnvelope[List[Dict[str, Any]]])
async def compare_vehicles_matrix(
    ids: str,
    dealership_id: str = Query(DEFAULT_DEALERSHIP_ID),
    db: AsyncSession = Depends(get_db),
):
    """
    Side-by-side spec comparison matrix given comma-separated vehicle/variant IDs.
    """
    id_list = [raw_id.strip() for raw_id in ids.split(",") if raw_id.strip()]
    if not id_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parameter 'ids' cannot be empty",
        )

    matched = await catalog_service.compare_vehicles(db, id_list, dealership_id=dealership_id)
    return APIEnvelope[List[Dict[str, Any]]](data=matched)


@router.get("/{id}", response_model=APIEnvelope[Dict[str, Any]])
async def get_vehicle_by_id(
    id: str,
    dealership_id: str = Query(DEFAULT_DEALERSHIP_ID),
    db: AsyncSession = Depends(get_db),
):
    """
    Get detailed specifications for a specific vehicle/variant by ID.
    """
    vehicle = await catalog_service.get_vehicle_by_id(db, id, dealership_id=dealership_id)
    if vehicle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with ID '{id}' not found in verified inventory",
        )
    return APIEnvelope[Dict[str, Any]](data=vehicle)


@router.post("", response_model=APIEnvelope[Dict[str, Any]])
async def create_vehicle(
    payload: Dict[str, Any],
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Create and persist a new vehicle variant record (manager authorization required).
    """
    created = await catalog_service.create_vehicle(db, payload, dealership_id=staff.dealership_id)
    return APIEnvelope[Dict[str, Any]](data=created)


@router.put("/{id}", response_model=APIEnvelope[Dict[str, Any]])
async def update_vehicle(
    id: str,
    payload: Dict[str, Any],
    staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Update specifications, pricing, or stock of an existing vehicle variant (manager authorization required).
    """
    updated = await catalog_service.update_vehicle(db, id, payload, dealership_id=staff.dealership_id)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with ID '{id}' not found in inventory",
        )
    return APIEnvelope[Dict[str, Any]](data=updated)


@router.delete("/{id}", response_model=APIEnvelope[Dict[str, str]])
async def delete_vehicle(
    id: str,
    _staff: StaffCredential = Depends(require_manager),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a vehicle variant record from inventory (manager authorization required).
    """
    deleted = await catalog_service.delete_vehicle(db, id)
    if deleted is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with ID '{id}' not found in inventory",
        )
    return APIEnvelope[Dict[str, str]](data=deleted)

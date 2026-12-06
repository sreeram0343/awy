import json
import os
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import logger
from app.models.dealership import Dealership, DealershipInventory
from app.models.pricing import PriceHistory
from app.models.spec import Spec
from app.models.variant import Variant
from app.models.vehicle import Vehicle

DEFAULT_DEALERSHIP_ID = "apex-kerala-01"

SHOWCASE_ALIASES: Dict[str, Dict[str, str]] = {
    "11111111-1111-1111-1111-111111111111": {
        "make": "Tata",
        "model": "Nexon",
        "variant": "Fearless Plus S",
        "fuel_type": "Petrol",
        "transmission": "7-Speed DCA",
        "image_url": "/vehicles/tata_nexon.jpg",
    },
    "22222222-2222-2222-2222-222222222222": {
        "make": "Hyundai",
        "model": "Creta",
        "variant": "SX (O) 1.5 Turbo",
        "fuel_type": "Petrol",
        "transmission": "7-Speed DCT",
        "image_url": "/vehicles/hyundai_creta.jpg",
    },
    "33333333-3333-3333-3333-333333333333": {
        "make": "Tata",
        "model": "Nexon EV",
        "variant": "Empowered Plus Long Range",
        "fuel_type": "Electric",
        "transmission": "Single-Speed Automatic",
        "image_url": "/vehicles/tata_nexon_ev.jpg",
    },
    "44444444-4444-4444-4444-444444444444": {
        "make": "Mahindra",
        "model": "XUV700",
        "variant": "AX7 L AWD",
        "fuel_type": "Diesel",
        "transmission": "6-Speed Automatic",
        "image_url": "/vehicles/tata_nexon.jpg",
    },
    "55555555-5555-5555-5555-555555555555": {
        "make": "Maruti Suzuki",
        "model": "Grand Vitara",
        "variant": "Alpha Plus Strong Hybrid",
        "fuel_type": "Hybrid",
        "transmission": "e-CVT",
        "image_url": "/vehicles/hyundai_creta.jpg",
    },
    "66666666-6666-6666-6666-666666666666": {
        "make": "Tata",
        "model": "Punch",
        "variant": "Creative Flagship DT",
        "fuel_type": "Petrol",
        "transmission": "5-Speed AMT",
        "image_url": "/vehicles/tata_nexon.jpg",
    },
}


class CatalogService:
    """Authoritative SQL-backed vehicle catalog and dealership inventory service."""

    @staticmethod
    def _default_image(make: str, model: str, fuel_type: str) -> str:
        fuel_l = (fuel_type or "").lower()
        model_l = (model or "").lower()
        make_l = (make or "").lower()
        if "ev" in model_l or fuel_l in {"ev", "electric"}:
            return "/vehicles/tata_nexon_ev.jpg"
        if "creta" in model_l or "hyundai" in make_l:
            return "/vehicles/hyundai_creta.jpg"
        return "/vehicles/tata_nexon.jpg"

    @staticmethod
    def _latest_price(variant: Variant, state_code: str = "KL") -> Optional[float]:
        if not variant.price_histories:
            return None
        state_prices = [p for p in variant.price_histories if p.state_code.upper() == state_code.upper()]
        pool = state_prices if state_prices else variant.price_histories
        latest = max(pool, key=lambda p: (p.effective_date, p.created_at))
        return float(latest.ex_showroom_price)

    def serialize_variant(
        self,
        vehicle: Vehicle,
        variant: Variant,
        inventory: Optional[DealershipInventory] = None,
        state_code: str = "KL",
    ) -> Dict[str, Any]:
        spec = variant.spec
        extra = (spec.extra_features or {}) if spec else {}
        features = extra.get("features") if isinstance(extra, dict) else None
        if not isinstance(features, list):
            features = [f for f in [spec.abs_type if spec else None] if f]

        price = self._latest_price(variant, state_code=state_code) or 0.0
        fuel_display = "Electric" if (variant.fuel_type or "").upper() == "EV" else variant.fuel_type
        image_url = (inventory.image_url if inventory and inventory.image_url else None) or (
            extra.get("image_url") if isinstance(extra, dict) else None
        ) or self._default_image(vehicle.make, vehicle.model, fuel_display)

        return {
            "id": str(variant.id),
            "vehicle_id": str(vehicle.id),
            "variant_id": str(variant.id),
            "make": vehicle.make,
            "model": vehicle.model,
            "variant": variant.name,
            "category": vehicle.category,
            "body_type": vehicle.body_type,
            "fuel_type": fuel_display,
            "transmission": variant.transmission,
            "ex_showroom_price": price,
            "ncap_rating": spec.ncap_rating if spec else None,
            "mileage_kpl": float(spec.mileage_kpl) if spec and spec.mileage_kpl is not None else None,
            "ev_range_km": float(spec.ev_range_km) if spec and spec.ev_range_km is not None else None,
            "seating_capacity": spec.seating_capacity if spec else None,
            "engine_capacity_cc": float(variant.engine_capacity_cc) if variant.engine_capacity_cc is not None else None,
            "battery_capacity_kwh": float(variant.battery_capacity_kwh) if variant.battery_capacity_kwh is not None else None,
            "airbags_count": spec.airbags_count if spec else None,
            "abs_type": spec.abs_type if spec else None,
            "ground_clearance_mm": float(spec.ground_clearance_mm) if spec and spec.ground_clearance_mm is not None else None,
            "boot_space_litres": float(spec.boot_space_litres) if spec and spec.boot_space_litres is not None else None,
            "warranty_years": extra.get("warranty_years") if isinstance(extra, dict) else None,
            "key_features": features,
            "stock_count": inventory.stock_count if inventory else None,
            "availability_status": inventory.availability_status if inventory else "unknown",
            "verified_source": inventory.verified_source if inventory else "Pilot catalog",
            "image_url": image_url,
            "is_active": variant.is_active,
        }

    async def ensure_default_dealership(
        self, db: AsyncSession, dealership_id: str = DEFAULT_DEALERSHIP_ID
    ) -> Dealership:
        dealer = await db.get(Dealership, dealership_id)
        if dealer is None:
            dealer = Dealership(
                id=dealership_id,
                name="Apex Motors Kochi Central" if dealership_id == DEFAULT_DEALERSHIP_ID else dealership_id,
                state_code="KL",
                city="Kochi",
                is_active=True,
            )
            db.add(dealer)
            await db.flush()
        return dealer

    async def ensure_catalog_seeded(
        self, db: AsyncSession, dealership_id: str = DEFAULT_DEALERSHIP_ID
    ) -> None:
        """
        Idempotently ensures the database has dealership + catalog baseline rows.
        Uses pilot_vehicles.json + showcase defaults when variants table is empty.
        """
        await self.ensure_default_dealership(db, dealership_id)
        existing_var = await db.scalar(select(Variant.id).limit(1))
        if existing_var is not None:
            return

        # Seed showcase vehicles with stable UUIDs + Grand Vitara + remaining pilot_vehicles.json entries
        seed_records: List[Dict[str, Any]] = [
            {
                "vehicle_id": uuid.UUID("a1111111-1111-4111-a111-111111111111"),
                "variant_id": uuid.UUID("a1111111-1111-4111-a111-111111111111"),
                "make": "Tata",
                "model": "Nexon",
                "variant": "Fearless Plus S",
                "category": "4W",
                "body_type": "SUV",
                "fuel_type": "Petrol",
                "transmission": "7-Speed DCA",
                "ex_showroom_price": 1349000.0,
                "ncap_rating": 5,
                "mileage_kpl": 17.44,
                "ev_range_km": None,
                "seating_capacity": 5,
                "engine_capacity_cc": 1199,
                "airbags_count": 6,
                "ground_clearance_mm": 208,
                "boot_space_litres": 382,
                "warranty_years": 3,
                "features": ["360 Degree Camera", "Ventilated Front Seats", "Voice-assisted Sunroof", "Wireless Android Auto / Apple CarPlay"],
                "image_url": "/vehicles/tata_nexon.jpg",
            },
            {
                "vehicle_id": uuid.UUID("a2222222-2222-4222-a222-222222222222"),
                "variant_id": uuid.UUID("a2222222-2222-4222-a222-222222222222"),
                "make": "Hyundai",
                "model": "Creta",
                "variant": "SX (O) 1.5 Turbo",
                "category": "4W",
                "body_type": "SUV",
                "fuel_type": "Petrol",
                "transmission": "7-Speed DCT",
                "ex_showroom_price": 1999000.0,
                "ncap_rating": 4,
                "mileage_kpl": 18.4,
                "ev_range_km": None,
                "seating_capacity": 5,
                "engine_capacity_cc": 1482,
                "airbags_count": 6,
                "ground_clearance_mm": 190,
                "boot_space_litres": 433,
                "warranty_years": 3,
                "features": ["Level 2 ADAS (19 Features)", "Dual-zone Climate Control", "Bose Premium 8-Speaker Audio", "Panoramic Sunroof"],
                "image_url": "/vehicles/hyundai_creta.jpg",
            },
            {
                "vehicle_id": uuid.UUID("a3333333-3333-4333-a333-333333333333"),
                "variant_id": uuid.UUID("a3333333-3333-4333-a333-333333333333"),
                "make": "Tata",
                "model": "Nexon EV",
                "variant": "Empowered Plus Long Range",
                "category": "4W",
                "body_type": "Electric SUV",
                "fuel_type": "EV",
                "transmission": "Single-Speed Automatic",
                "ex_showroom_price": 1699000.0,
                "ncap_rating": 5,
                "mileage_kpl": None,
                "ev_range_km": 465.0,
                "seating_capacity": 5,
                "battery_capacity_kwh": 40.5,
                "airbags_count": 6,
                "ground_clearance_mm": 190,
                "boot_space_litres": 350,
                "warranty_years": 8,
                "features": ["V2V & V2L Charging", "12.3-inch Cinematic Touchscreen", "Paddle Shifters for Multi-mode Regen"],
                "image_url": "/vehicles/tata_nexon_ev.jpg",
            },
            {
                "vehicle_id": uuid.UUID("a4444444-4444-4444-a444-444444444444"),
                "variant_id": uuid.UUID("a4444444-4444-4444-a444-444444444444"),
                "make": "Mahindra",
                "model": "XUV700",
                "variant": "AX7 L AWD",
                "category": "4W",
                "body_type": "7-Seater SUV",
                "fuel_type": "Diesel",
                "transmission": "6-Speed Automatic",
                "ex_showroom_price": 2399000.0,
                "ncap_rating": 5,
                "mileage_kpl": 16.57,
                "ev_range_km": None,
                "seating_capacity": 7,
                "engine_capacity_cc": 2198,
                "airbags_count": 7,
                "ground_clearance_mm": 200,
                "boot_space_litres": 450,
                "warranty_years": 3,
                "features": ["Sony 3D 12-Speaker Sound", "Smart Door Handles", "Dual HD Super-screen Displays"],
                "image_url": "/vehicles/tata_nexon.jpg",
            },
            {
                "vehicle_id": uuid.UUID("a5555555-5555-4555-a555-555555555555"),
                "variant_id": uuid.UUID("a5555555-5555-4555-a555-555555555555"),
                "make": "Maruti Suzuki",
                "model": "Grand Vitara",
                "variant": "Alpha Plus Strong Hybrid",
                "category": "4W",
                "body_type": "Hybrid SUV",
                "fuel_type": "Hybrid",
                "transmission": "e-CVT",
                "ex_showroom_price": 1993000.0,
                "ncap_rating": 4,
                "mileage_kpl": 27.97,
                "ev_range_km": None,
                "seating_capacity": 5,
                "engine_capacity_cc": 1490,
                "airbags_count": 6,
                "ground_clearance_mm": 210,
                "boot_space_litres": 373,
                "warranty_years": 3,
                "features": ["Strong Hybrid Self-charging", "Head-Up Display (HUD)", "Panoramic Sunroof", "EV Only Drive Mode"],
                "image_url": "/vehicles/hyundai_creta.jpg",
            },
            {
                "vehicle_id": uuid.UUID("a6666666-6666-4666-a666-666666666666"),
                "variant_id": uuid.UUID("a6666666-6666-4666-a666-666666666666"),
                "make": "Tata",
                "model": "Punch",
                "variant": "Creative Flagship DT",
                "category": "4W",
                "body_type": "Compact SUV",
                "fuel_type": "Petrol",
                "transmission": "5-Speed AMT",
                "ex_showroom_price": 980000.0,
                "ncap_rating": 5,
                "mileage_kpl": 18.82,
                "ev_range_km": None,
                "seating_capacity": 5,
                "engine_capacity_cc": 1199,
                "airbags_count": 2,
                "ground_clearance_mm": 187,
                "boot_space_litres": 366,
                "warranty_years": 3,
                "features": ["90-degree Door Opening", "5-Star Global NCAP", "Traction Pro Mode", "Harman Infotainment"],
                "image_url": "/vehicles/tata_nexon.jpg",
            },
        ]

        created_keys = set()
        for item in seed_records:
            created_keys.add((item["make"].lower(), item["model"].lower()))
            vehicle = Vehicle(
                id=item["vehicle_id"],
                make=item["make"],
                model=item["model"],
                category=item["category"],
                body_type=item["body_type"],
            )
            db.add(vehicle)
            variant = Variant(
                id=item["variant_id"],
                vehicle_id=vehicle.id,
                name=item["variant"],
                fuel_type=item["fuel_type"],
                transmission=item["transmission"],
                engine_capacity_cc=item.get("engine_capacity_cc"),
                battery_capacity_kwh=item.get("battery_capacity_kwh"),
                is_active=True,
            )
            db.add(variant)
            spec = Spec(
                variant_id=variant.id,
                seating_capacity=item.get("seating_capacity"),
                mileage_kpl=item.get("mileage_kpl"),
                ev_range_km=item.get("ev_range_km"),
                ncap_rating=item.get("ncap_rating"),
                airbags_count=item.get("airbags_count", 2),
                ground_clearance_mm=item.get("ground_clearance_mm"),
                boot_space_litres=item.get("boot_space_litres"),
                extra_features={"features": item.get("features", []), "warranty_years": item.get("warranty_years", 3), "image_url": item.get("image_url")},
            )
            db.add(spec)
            db.add(
                PriceHistory(
                    variant_id=variant.id,
                    state_code="KL",
                    ex_showroom_price=item["ex_showroom_price"],
                    effective_date=date.today(),
                    source_version="pilot-seed-v1",
                )
            )
            db.add(
                DealershipInventory(
                    dealership_id=dealership_id,
                    variant_id=variant.id,
                    stock_count=5,
                    availability_status="in_stock",
                    image_url=item.get("image_url"),
                    is_featured=True,
                )
            )

        # Also merge pilot_vehicles.json entries not already seeded
        pilot_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "pilot_vehicles.json")
        if os.path.exists(pilot_path):
            try:
                with open(pilot_path, "r", encoding="utf-8") as fh:
                    pilot_data = json.load(fh)
                for p in pilot_data:
                    key = (p["make"].lower(), p["model"].lower())
                    if key in created_keys:
                        continue
                    created_keys.add(key)
                    vehicle = Vehicle(
                        make=p["make"],
                        model=p["model"],
                        category=p["category"],
                        body_type=p["body_type"],
                    )
                    db.add(vehicle)
                    await db.flush()
                    for v_data in p.get("variants", []):
                        variant = Variant(
                            vehicle_id=vehicle.id,
                            name=v_data["name"],
                            fuel_type=v_data["fuel_type"],
                            transmission=v_data["transmission"],
                            engine_capacity_cc=v_data.get("engine_capacity_cc"),
                            motor_power_kw=v_data.get("motor_power_kw"),
                            battery_capacity_kwh=v_data.get("battery_capacity_kwh"),
                            is_active=True,
                        )
                        db.add(variant)
                        await db.flush()
                        s_data = v_data.get("spec") or v_data.get("specs") or {}
                        db.add(
                            Spec(
                                variant_id=variant.id,
                                seating_capacity=s_data.get("seating_capacity"),
                                mileage_kpl=s_data.get("mileage_kpl"),
                                ev_range_km=s_data.get("ev_range_km"),
                                ncap_rating=s_data.get("ncap_rating"),
                                airbags_count=s_data.get("airbags_count", 2),
                                abs_type=s_data.get("abs_type"),
                                ground_clearance_mm=s_data.get("ground_clearance_mm"),
                                boot_space_litres=s_data.get("boot_space_litres"),
                                extra_features=s_data.get("extra_features"),
                            )
                        )
                        raw_prices = v_data.get("prices", [])
                        if isinstance(raw_prices, dict):
                            price_rows = [
                                {"state_code": sc, "ex_showroom_price": pr}
                                for sc, pr in raw_prices.items()
                            ]
                        else:
                            price_rows = raw_prices
                        for pr in price_rows:
                            db.add(
                                PriceHistory(
                                    variant_id=variant.id,
                                    state_code=pr["state_code"],
                                    ex_showroom_price=float(pr["ex_showroom_price"]),
                                    effective_date=(
                                        date.fromisoformat(pr["effective_date"])
                                        if pr.get("effective_date")
                                        else date.today()
                                    ),
                                    source_version="pilot-json-v1",
                                )
                            )
                        db.add(
                            DealershipInventory(
                                dealership_id=dealership_id,
                                variant_id=variant.id,
                                stock_count=4,
                                availability_status="in_stock",
                                image_url=self._default_image(vehicle.make, vehicle.model, variant.fuel_type),
                            )
                        )
            except Exception as exc:
                logger.warning("Could not seed pilot_vehicles.json into catalog: %s", exc)

        await db.commit()

    async def list_vehicles(
        self,
        db: AsyncSession,
        query: Optional[str] = None,
        make: Optional[str] = None,
        category: Optional[str] = None,
        fuel_type: Optional[str] = None,
        transmission: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_ncap: Optional[int] = None,
        dealership_id: str = DEFAULT_DEALERSHIP_ID,
        state_code: str = "KL",
        limit: int = 100,
        offset: int = 0,
        body_type: Optional[str] = None,
        min_seating: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        await self.ensure_catalog_seeded(db, dealership_id)

        stmt = (
            select(Vehicle)
            .options(
                selectinload(Vehicle.variants).selectinload(Variant.spec),
                selectinload(Vehicle.variants).selectinload(Variant.price_histories),
            )
            .order_by(Vehicle.make, Vehicle.model)
        )
        vehicles = (await db.execute(stmt)).scalars().all()

        inv_stmt = select(DealershipInventory).where(DealershipInventory.dealership_id == dealership_id)
        inv_map = {inv.variant_id: inv for inv in (await db.execute(inv_stmt)).scalars().all()}

        q_lower = query.lower().strip() if query else None
        results: List[Dict[str, Any]] = []

        for veh in vehicles:
            for var in veh.variants:
                if not var.is_active:
                    continue
                item = self.serialize_variant(veh, var, inv_map.get(var.id), state_code=state_code)

                if q_lower:
                    corpus = f"{item['make']} {item['model']} {item['variant']} {item['category']} {item['body_type']} {item['fuel_type']}".lower()
                    if q_lower not in corpus:
                        continue
                if make and item["make"].lower() != make.lower():
                    continue
                if category:
                    c_low = category.lower()
                    if c_low not in item["category"].lower() and c_low not in item["body_type"].lower():
                        continue
                if fuel_type:
                    ft_low = fuel_type.lower()
                    item_ft = item["fuel_type"].lower()
                    if ft_low in {"ev", "electric"}:
                        if item_ft not in {"ev", "electric"}:
                            continue
                    elif item_ft != ft_low:
                        continue
                if body_type and body_type.casefold() not in item["body_type"].casefold():
                    continue
                if min_seating and (item["seating_capacity"] or 0) < min_seating:
                    continue
                if transmission:
                    tx = item["transmission"].lower()
                    aliases = {
                        "automatic": r"\b(?:auto(?:matic)?|amt|cvt|dct|dca|at|single[- ]speed)\b",
                        "manual": r"\b(?:manual|mt)\b",
                    }
                    if not re.search(aliases.get(transmission.lower(), re.escape(transmission.lower())), tx):
                        continue
                if max_price is not None and not item["ex_showroom_price"]:
                    continue
                if min_price is not None and item["ex_showroom_price"] < min_price:
                    continue
                if max_price is not None and item["ex_showroom_price"] > max_price:
                    continue
                if min_ncap is not None and (item.get("ncap_rating") or 0) < min_ncap:
                    continue

                results.append(item)

        results.sort(
            key=lambda x: (
                0 if (inv_map.get(uuid.UUID(x["id"])) and inv_map[uuid.UUID(x["id"])].is_featured) else 1,
                x["make"],
                x["model"],
            )
        )
        return results[offset : offset + limit]

    async def get_vehicle_by_id(
        self, db: AsyncSession, target_id: str, dealership_id: str = DEFAULT_DEALERSHIP_ID
    ) -> Optional[Dict[str, Any]]:
        await self.ensure_catalog_seeded(db, dealership_id)
        try:
            parsed = uuid.UUID(target_id)
        except ValueError:
            return None

        stmt = (
            select(Variant)
            .where(Variant.id == parsed)
            .options(
                selectinload(Variant.vehicle),
                selectinload(Variant.spec),
                selectinload(Variant.price_histories),
            )
        )
        var = (await db.execute(stmt)).scalar_one_or_none()
        if var is not None:
            inv = await db.scalar(
                select(DealershipInventory).where(
                    DealershipInventory.dealership_id == dealership_id,
                    DealershipInventory.variant_id == var.id,
                )
            )
            return self.serialize_variant(var.vehicle, var, inv)

        # Fallback: check if target_id is a Vehicle.id
        veh_stmt = (
            select(Vehicle)
            .where(Vehicle.id == parsed)
            .options(
                selectinload(Vehicle.variants).selectinload(Variant.spec),
                selectinload(Vehicle.variants).selectinload(Variant.price_histories),
            )
        )
        veh = (await db.execute(veh_stmt)).scalar_one_or_none()
        if veh and veh.variants:
            first_var = veh.variants[0]
            inv = await db.scalar(
                select(DealershipInventory).where(
                    DealershipInventory.dealership_id == dealership_id,
                    DealershipInventory.variant_id == first_var.id,
                )
            )
            return self.serialize_variant(veh, first_var, inv)

        # Fallback: match showcase alias by make+model when DB was seeded via ingestion_service
        alias = SHOWCASE_ALIASES.get(target_id)
        if alias:
            matches = await self.list_vehicles(db, make=alias["make"], dealership_id=dealership_id)
            for item in matches:
                if item["model"].lower() == alias["model"].lower():
                    return item

        return None

    async def compare_vehicles(
        self, db: AsyncSession, id_list: List[str], dealership_id: str = DEFAULT_DEALERSHIP_ID
    ) -> List[Dict[str, Any]]:
        matched: List[Dict[str, Any]] = []
        seen_ids = set()
        for raw_id in id_list:
            item = await self.get_vehicle_by_id(db, raw_id, dealership_id=dealership_id)
            if item and item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                matched.append(item)
        return matched

    async def create_vehicle(
        self, db: AsyncSession, payload: Dict[str, Any], dealership_id: str = DEFAULT_DEALERSHIP_ID
    ) -> Dict[str, Any]:
        await self.ensure_default_dealership(db, dealership_id)
        make = str(payload.get("make", "Tata")).strip()
        model = str(payload.get("model", "New Model")).strip()
        variant_name = str(payload.get("variant", "Standard")).strip()

        vehicle = await db.scalar(
            select(Vehicle).where(Vehicle.make == make, Vehicle.model == model)
        )
        if vehicle is None:
            vehicle = Vehicle(
                make=make,
                model=model,
                category=str(payload.get("category", "4W")),
                body_type=str(payload.get("body_type", "SUV")),
            )
            db.add(vehicle)
            await db.flush()

        fuel_raw = str(payload.get("fuel_type", "Petrol"))
        fuel_norm = "EV" if fuel_raw.lower() == "electric" else fuel_raw

        variant = Variant(
            vehicle_id=vehicle.id,
            name=variant_name,
            fuel_type=fuel_norm,
            transmission=str(payload.get("transmission", "Manual")),
            engine_capacity_cc=float(payload["engine_capacity_cc"]) if payload.get("engine_capacity_cc") else None,
            battery_capacity_kwh=float(payload["battery_capacity_kwh"]) if payload.get("battery_capacity_kwh") else None,
            is_active=True,
        )
        db.add(variant)
        await db.flush()

        image_url = payload.get("image_url") or self._default_image(make, model, fuel_norm)
        spec = Spec(
            variant_id=variant.id,
            seating_capacity=int(payload.get("seating_capacity", 5)),
            mileage_kpl=float(payload["mileage_kpl"]) if payload.get("mileage_kpl") else None,
            ev_range_km=float(payload["ev_range_km"]) if payload.get("ev_range_km") else None,
            ncap_rating=int(payload["ncap_rating"]) if payload.get("ncap_rating") is not None else 5,
            airbags_count=int(payload.get("airbags_count", 6)),
            ground_clearance_mm=float(payload["ground_clearance_mm"]) if payload.get("ground_clearance_mm") else 200.0,
            boot_space_litres=float(payload["boot_space_litres"]) if payload.get("boot_space_litres") else 380.0,
            extra_features={
                "features": payload.get("key_features", ["Touchscreen Infotainment", "Dual Airbags", "Rear Camera"]),
                "warranty_years": int(payload.get("warranty_years", 3)),
                "image_url": image_url,
            },
        )
        db.add(spec)
        db.add(
            PriceHistory(
                variant_id=variant.id,
                state_code=str(payload.get("state_code", "KL")),
                ex_showroom_price=float(payload.get("ex_showroom_price", 1200000.0)),
                effective_date=date.today(),
                source_version="staff-admin-v1",
            )
        )
        inv = DealershipInventory(
            dealership_id=dealership_id,
            variant_id=variant.id,
            stock_count=int(payload.get("stock_count", 5)),
            availability_status=str(payload.get("availability_status", "in_stock")),
            image_url=image_url,
        )
        db.add(inv)
        await db.commit()

        result = await self.get_vehicle_by_id(db, str(variant.id), dealership_id=dealership_id)
        assert result is not None
        return result

    async def update_vehicle(
        self,
        db: AsyncSession,
        target_id: str,
        payload: Dict[str, Any],
        dealership_id: str = DEFAULT_DEALERSHIP_ID,
    ) -> Optional[Dict[str, Any]]:
        try:
            parsed = uuid.UUID(target_id)
        except ValueError:
            return None

        stmt = (
            select(Variant)
            .where(Variant.id == parsed)
            .options(selectinload(Variant.vehicle), selectinload(Variant.spec), selectinload(Variant.price_histories))
        )
        variant = (await db.execute(stmt)).scalar_one_or_none()
        if variant is None:
            return None

        if "make" in payload:
            variant.vehicle.make = str(payload["make"])
        if "model" in payload:
            variant.vehicle.model = str(payload["model"])
        if "category" in payload:
            variant.vehicle.category = str(payload["category"])
        if "body_type" in payload:
            variant.vehicle.body_type = str(payload["body_type"])
        if "variant" in payload:
            variant.name = str(payload["variant"])
        if "fuel_type" in payload:
            ft = str(payload["fuel_type"])
            variant.fuel_type = "EV" if ft.lower() == "electric" else ft
        if "transmission" in payload:
            variant.transmission = str(payload["transmission"])

        if variant.spec:
            if "ncap_rating" in payload and payload["ncap_rating"] is not None:
                variant.spec.ncap_rating = int(payload["ncap_rating"])
            if "mileage_kpl" in payload:
                variant.spec.mileage_kpl = float(payload["mileage_kpl"]) if payload["mileage_kpl"] is not None else None
            if "ev_range_km" in payload:
                variant.spec.ev_range_km = float(payload["ev_range_km"]) if payload["ev_range_km"] is not None else None
            if "seating_capacity" in payload and payload["seating_capacity"] is not None:
                variant.spec.seating_capacity = int(payload["seating_capacity"])
            if "airbags_count" in payload and payload["airbags_count"] is not None:
                variant.spec.airbags_count = int(payload["airbags_count"])
            if "key_features" in payload:
                extra = dict(variant.spec.extra_features or {})
                extra["features"] = payload["key_features"]
                variant.spec.extra_features = extra

        if "ex_showroom_price" in payload and payload["ex_showroom_price"] is not None:
            db.add(
                PriceHistory(
                    variant_id=variant.id,
                    state_code=str(payload.get("state_code", "KL")),
                    ex_showroom_price=float(payload["ex_showroom_price"]),
                    effective_date=date.today(),
                    source_version="staff-admin-update",
                )
            )

        if "stock_count" in payload or "availability_status" in payload or "image_url" in payload:
            inv = await db.scalar(
                select(DealershipInventory).where(
                    DealershipInventory.dealership_id == dealership_id,
                    DealershipInventory.variant_id == variant.id,
                )
            )
            if inv is None:
                inv = DealershipInventory(dealership_id=dealership_id, variant_id=variant.id)
                db.add(inv)
            if "stock_count" in payload:
                inv.stock_count = int(payload["stock_count"])
            if "availability_status" in payload:
                inv.availability_status = str(payload["availability_status"])
            if "image_url" in payload:
                inv.image_url = payload["image_url"]
            inv.updated_at = datetime.now(timezone.utc)

        await db.commit()
        return await self.get_vehicle_by_id(db, str(variant.id), dealership_id=dealership_id)

    async def delete_vehicle(self, db: AsyncSession, target_id: str) -> Optional[Dict[str, str]]:
        try:
            parsed = uuid.UUID(target_id)
        except ValueError:
            return None

        stmt = select(Variant).where(Variant.id == parsed).options(selectinload(Variant.vehicle))
        variant = (await db.execute(stmt)).scalar_one_or_none()
        if variant is None:
            return None

        make, model = variant.vehicle.make, variant.vehicle.model
        await db.delete(variant)
        await db.commit()
        return {"message": f"Vehicle {make} {model} successfully removed", "id": target_id}


catalog_service = CatalogService()

"""Verify pilot ingestion against the browser test's disposable PostgreSQL and Qdrant."""

import asyncio
import json
from pathlib import Path

import httpx
from sqlalchemy import text

from app.core.config import settings
from app.db.session import engine


async def main():
    pilot = json.loads((Path(__file__).resolve().parents[1] / "data/pilot_vehicles.json").read_text())
    if engine.dialect.name != "postgresql" or not settings.QDRANT_URL:
        raise RuntimeError("Browser verification requires PostgreSQL and an explicit QDRANT_URL")
    try:
        async with engine.connect() as connection:
            catalog = await connection.execute(text("SELECT make, model FROM vehicles"))
            if set(catalog) != {(v["make"], v["model"]) for v in pilot}:
                raise RuntimeError("PostgreSQL catalog differs from the pilot fixture")
        async with httpx.AsyncClient(base_url=settings.QDRANT_URL) as client:
            response = await client.post(
                f"/collections/{settings.QDRANT_COLLECTION_NAME}/points/count", json={"exact": True}
            )
            response.raise_for_status()
            if response.json()["result"]["count"] != sum(len(v["reviews"]) for v in pilot):
                raise RuntimeError("Remote Qdrant review count differs from the pilot fixture")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

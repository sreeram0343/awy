import asyncio
from app.models import Base
from app.db.session import engine
from app.core.logging import logger


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables verified / created successfully.")

if __name__ == "__main__":
    asyncio.run(init_db())

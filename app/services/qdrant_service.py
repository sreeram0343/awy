from typing import Optional, Dict, Any, List
import os
from qdrant_client import QdrantClient, AsyncQdrantClient
from qdrant_client.http import models as rest_models
from app.core.config import settings
from app.core.logging import logger


class QdrantService:
    def __init__(self):
        self.host = settings.QDRANT_HOST
        self.port = settings.QDRANT_PORT
        self.collection_name = settings.QDRANT_COLLECTION_NAME
        self.vector_dim = settings.EMBEDDING_DIMENSION
        self.local_path = settings.QDRANT_LOCAL_PATH
        self._async_client: Optional[AsyncQdrantClient] = None
        self._sync_client: Optional[QdrantClient] = None
        self._mode = "remote"  # or "embedded"

    def get_sync_client(self) -> QdrantClient:
        if self._sync_client is None:
            if self._mode == "embedded":
                if self._async_client is not None:
                    try:
                        inner = getattr(self._async_client, "_client", None)
                        if inner is not None and hasattr(inner, "close"):
                            inner.close()
                    except Exception:
                        pass
                    self._async_client = None
                os.makedirs(self.local_path, exist_ok=True)
                self._sync_client = QdrantClient(path=self.local_path)
            else:
                try:
                    if settings.QDRANT_URL:
                        client = QdrantClient(
                            url=settings.QDRANT_URL,
                            api_key=settings.QDRANT_API_KEY,
                            timeout=10.0,
                        )
                    else:
                        client = QdrantClient(
                            host=self.host,
                            port=self.port,
                            api_key=settings.QDRANT_API_KEY,
                            timeout=3.0,
                        )
                    # Test connection
                    client.get_collections()
                    self._sync_client = client
                except Exception as e:
                    logger.warning(f"Could not connect to remote Qdrant at {self.host}:{self.port} ({e}), falling back to embedded local storage at '{self.local_path}'")
                    self._mode = "embedded"
                    os.makedirs(self.local_path, exist_ok=True)
                    self._sync_client = QdrantClient(path=self.local_path)
        return self._sync_client

    async def get_async_client(self) -> AsyncQdrantClient:
        if self._async_client is None:
            if self._mode == "embedded":
                if self._sync_client is not None:
                    try:
                        self._sync_client.close()
                    except Exception:
                        pass
                    self._sync_client = None
                os.makedirs(self.local_path, exist_ok=True)
                self._async_client = AsyncQdrantClient(path=self.local_path)
            else:
                try:
                    if settings.QDRANT_URL:
                        client = AsyncQdrantClient(
                            url=settings.QDRANT_URL,
                            api_key=settings.QDRANT_API_KEY,
                            timeout=10.0,
                        )
                    else:
                        client = AsyncQdrantClient(
                            host=self.host,
                            port=self.port,
                            api_key=settings.QDRANT_API_KEY,
                            timeout=3.0,
                        )
                    await client.get_collections()
                    self._async_client = client
                except Exception as e:
                    logger.warning(f"Could not connect to remote AsyncQdrant at {self.host}:{self.port} ({e}), falling back to embedded local storage at '{self.local_path}'")
                    self._mode = "embedded"
                    os.makedirs(self.local_path, exist_ok=True)
                    self._async_client = AsyncQdrantClient(path=self.local_path)
        return self._async_client

    async def check_health(self) -> Dict[str, Any]:
        """Verify Qdrant server/storage responsiveness and check collection status."""
        try:
            client = await self.get_async_client()
            collections_res = await client.get_collections()
            collections_list = [c.name for c in collections_res.collections]

            return {
                "status": "healthy",
                "mode": self._mode,
                "target": settings.QDRANT_URL if (self._mode == "remote" and settings.QDRANT_URL) else (f"{self.host}:{self.port}" if self._mode == "remote" else "embedded_local"),
                "host": self.host if self._mode == "remote" else "embedded_local",
                "port": self.port if self._mode == "remote" else 0,
                "collections": collections_list,
                "target_collection": self.collection_name,
                "collection_exists": self.collection_name in collections_list,
            }
        except Exception as e:
            logger.error(f"Qdrant health check failed: {e}")
            return {
                "status": "unhealthy",
                "mode": self._mode,
                "error": str(e),
                "host": self.host,
                "port": self.port,
            }

    async def init_collection(self) -> bool:
        """Create target Qdrant collection and required filter payload indexes if absent."""
        try:
            client = await self.get_async_client()
            collections_res = await client.get_collections()
            existing = [c.name for c in collections_res.collections]

            if self.collection_name not in existing:
                logger.info(f"Creating Qdrant collection '{self.collection_name}' (dim={self.vector_dim}, cosine distance)...")
                await client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=rest_models.VectorParams(
                        size=self.vector_dim,
                        distance=rest_models.Distance.COSINE
                    )
                )
                logger.info(f"Qdrant collection '{self.collection_name}' created successfully.")

            if self._mode == "remote":
                # Ensure payload indexes exist for filtered hybrid search (required by Qdrant Cloud)
                payload_schemas = {
                    "category": rest_models.PayloadSchemaType.KEYWORD,
                    "fuel_type": rest_models.PayloadSchemaType.KEYWORD,
                    "body_type": rest_models.PayloadSchemaType.KEYWORD,
                    "abs_type": rest_models.PayloadSchemaType.KEYWORD,
                    "make": rest_models.PayloadSchemaType.KEYWORD,
                    "model": rest_models.PayloadSchemaType.KEYWORD,
                    "ncap_rating": rest_models.PayloadSchemaType.FLOAT,
                    "airbags_count": rest_models.PayloadSchemaType.INTEGER,
                    "min_price": rest_models.PayloadSchemaType.FLOAT,
                    "max_price": rest_models.PayloadSchemaType.FLOAT,
                }
                existing_schema: Dict[str, Any] = {}
                try:
                    info = await client.get_collection(self.collection_name)
                    existing_schema = dict(getattr(info, "payload_schema", None) or {})
                except Exception:
                    existing_schema = {}

                for field_name, field_type in payload_schemas.items():
                    if field_name not in existing_schema:
                        try:
                            await client.create_payload_index(
                                collection_name=self.collection_name,
                                field_name=field_name,
                                field_schema=field_type,
                            )
                        except Exception:
                            pass

            return True
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant collection '{self.collection_name}': {e}")
            return False


qdrant_service = QdrantService()

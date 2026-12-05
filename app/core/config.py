from pathlib import Path
from typing import Dict, List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    PROJECT_NAME: str = "AWY Automotive Backend"
    ENVIRONMENT: str = "development"
    APP_ENV: Optional[str] = None
    LOG_LEVEL: str = "INFO"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "change-this-in-production-awy-secret-key-2026"
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database Configuration
    POSTGRES_USER: str = "awy_user"
    POSTGRES_PASSWORD: str = "awy_password"
    POSTGRES_DB: str = "awy_db"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: Optional[str] = None
    SQLITE_FALLBACK_URL: str = "sqlite+aiosqlite:///./awy_dev.db"

    # Qdrant Configuration
    QDRANT_URL: Optional[str] = None
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_API_KEY: Optional[str] = None
    QDRANT_COLLECTION_NAME: str = "automotive_reviews"
    QDRANT_LOCAL_PATH: str = "./qdrant_storage"

    # Embedding Configuration
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIMENSION: int = 384

    # AI and Voice Configuration
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    DEFAULT_LANGUAGE: str = "en"
    VOICE_SAMPLE_RATE: int = 16000

    # ElevenLabs TTS Configuration (Agent ID is optional and not required for TTS-only mode)
    ELEVENLABS_API_KEY: Optional[str] = None
    ELEVENLABS_VOICE_ID: Optional[str] = None
    ELEVENLABS_AGENT_ID: Optional[str] = None
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"
    ELEVENLABS_API_URL: str = "https://api.elevenlabs.io/v1"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def active_env(self) -> str:
        return (self.APP_ENV or self.ENVIRONMENT or "development").lower()

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]
        return origins or ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def get_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    def get_diagnostics(self) -> Dict[str, object]:
        """Returns non-secret environment readiness status for startup logs and staff admin."""
        db_url = self.get_database_url
        has_gemini = bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())
        has_elevenlabs = bool(self.ELEVENLABS_API_KEY and self.ELEVENLABS_API_KEY.strip())
        has_voice_id = bool(self.ELEVENLABS_VOICE_ID and self.ELEVENLABS_VOICE_ID.strip())
        using_default_secret = self.SECRET_KEY == "change-this-in-production-awy-secret-key-2026"
        return {
            "environment": self.active_env,
            "database_engine": "postgresql" if db_url.startswith("postgresql") else "sqlite",
            "qdrant_target": self.QDRANT_URL or f"{self.QDRANT_HOST}:{self.QDRANT_PORT}",
            "embedding_model": self.EMBEDDING_MODEL,
            "services": {
                "gemini_llm": {
                    "provider": self.LLM_PROVIDER,
                    "model": self.GEMINI_MODEL,
                    "configured": has_gemini,
                    "required": False,
                    "missing_vars": [] if has_gemini else ["GEMINI_API_KEY"],
                    "behavior_when_missing": "Uses deterministic LangGraph + catalog/finance tools without generative phrasing.",
                },
                "elevenlabs_voice": {
                    "provider": "elevenlabs",
                    "configured": has_elevenlabs and has_voice_id,
                    "has_api_key": has_elevenlabs,
                    "voice_id": (self.ELEVENLABS_VOICE_ID or "").strip() or None,
                    "model_id": self.ELEVENLABS_MODEL_ID,
                    "agent_id_optional": True,
                    "required": False,
                    "missing_vars": [
                        name
                        for name, ok in [("ELEVENLABS_API_KEY", has_elevenlabs), ("ELEVENLABS_VOICE_ID", has_voice_id)]
                        if not ok
                    ],
                    "behavior_when_missing": "Reports unconfigured; text response displayed without silent browser voice substitution.",
                },
            },
            "security": {
                "secret_key_is_default": using_default_secret,
                "cors_origins_count": len(self.cors_origins_list),
            },
        }


settings = Settings()

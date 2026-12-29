"""UniPilot application configuration settings using Pydantic BaseSettings."""

from functools import lru_cache
import os
from typing import Any, Literal
from pydantic import computed_field

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:
    from dotenv import load_dotenv
    load_dotenv()
    from pydantic import BaseModel

    class SettingsConfigDict(dict):  # type: ignore[no-redef]
        """Fallback SettingsConfigDict when pydantic-settings is not installed."""
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(**kwargs)

    class BaseSettings(BaseModel):  # type: ignore[no-redef]
        """Fallback BaseSettings when pydantic-settings is not installed."""
        def __init__(self, **values: Any) -> None:
            for field_name, field_info in self.model_fields.items():
                if field_name not in values and field_name in os.environ:
                    raw_val = os.environ[field_name]
                    if field_info.annotation is bool:
                        values[field_name] = raw_val.lower() in ("true", "1", "yes")
                    elif field_info.annotation is int:
                        values[field_name] = int(raw_val)
                    elif field_info.annotation is float:
                        values[field_name] = float(raw_val)
                    else:
                        values[field_name] = raw_val
            super().__init__(**values)


class Settings(BaseSettings):
    """Application settings with environment variable and .env file support."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "UniPilot"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database & Supabase
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/unipilot"
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    SUPABASE_SERVICE_KEY: str = ""

    # Redis Cache & Message Broker
    REDIS_URL: str = "redis://localhost:6379/0"

    # AI / LLM Providers
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    MISTRAL_API_KEY: str = ""
    MISTRAL_MODEL: str = "mistral-large-latest"
    HUGGINGFACEHUB_API_TOKEN: str = ""
    ANTHROPIC_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""  # Google Gemini API key

    # Gmail Integration (OAuth2)
    GMAIL_CLIENT_ID: str = ""
    GMAIL_CLIENT_SECRET: str = ""
    GMAIL_REDIRECT_URI: str = "http://localhost:8000/api/v1/email/oauth/callback"
    GMAIL_PUBSUB_TOPIC: str = ""

    # Embeddings & Vector Store
    HUGGINGFACE_API_KEY: str = ""
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    # Security & JWT Authentication
    JWT_SECRET: str = "change-me-in-production-super-secret-key-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours (1 day)

    # Field-level Encryption (Fernet 32-byte urlsafe base64 key)
    ENCRYPTION_KEY: str = ""

    # MMDU University Configuration
    MMDU_BASE_URL: str = "https://www.mmumullana.org/"
    CRAWL_RATE_LIMIT: float = 2.0  # seconds between crawler requests

    # Celery Background Workers
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ASYNC_DATABASE_URL(self) -> str:
        """Ensure database URL is using asyncpg driver for async SQLAlchemy."""
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """Cached factory function returning application settings."""
    return Settings()


settings = get_settings()

"""Application settings powered by Pydantic v2 and environment variables."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the RoadSight AI FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    APP_NAME: str = "RoadSight AI"
    SERVICE_NAME: str = "roadsight-ai-backend"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # CORS
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Database (defaults to local SQLite file under ./storage for zero-setup local dev)
    DATABASE_URL: str = "sqlite:///./storage/roadsight_dev.db"
    DB_ECHO: bool = False

    # Storage (S3-compatible interface; local disk default)
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    LOCAL_STORAGE_PATH: str = "./storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = Field(default=50, ge=1, le=2048)

    # Optional S3 / MinIO / R2 configuration
    S3_BUCKET: str = ""
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""

    # Google Gemini AI Service
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    GEMINI_RATE_LIMIT_RPM: int = Field(default=30, ge=1, le=6000)

    # Optional OpenAI-Compatible Vision Provider (OpenAI, OpenRouter, Groq, Ollama)
    VISION_PROVIDER: Literal["auto", "gemini", "openai_compatible"] = "auto"
    VISION_API_BASE_URL: str = ""
    VISION_API_KEY: str = ""
    VISION_MODEL: str = ""

    # Ultralytics YOLO Pothole Detection & Segmentation
    YOLO_MODEL_PATH: str = "./storage/models/pothole-seg.pt"
    YOLO_MODEL_NAME: str = "yolo11s-seg"
    YOLO_CONFIDENCE_THRESHOLD: float = Field(default=0.25, ge=0.01, le=0.99)
    YOLO_IOU_THRESHOLD: float = Field(default=0.45, ge=0.05, le=0.95)
    YOLO_IMAGE_SIZE: int = Field(default=640, ge=320, le=1280)
    YOLO_MULTI_SCALE: bool = True
    YOLO_TILED_INFERENCE: bool = True
    YOLO_DEVICE: str = "auto"
    YOLO_HALF_PRECISION: bool = True

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    # Clerk Authentication & JWT Verification
    CLERK_PUBLISHABLE_KEY: str = ""
    CLERK_SECRET_KEY: str = ""
    CLERK_JWT_ISSUER: str = ""
    CLERK_JWKS_URL: str = ""
    CLERK_AUTH_REQUIRED: bool = False

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [part.strip() for part in raw.split(",") if part.strip()]
        raise ValueError("CORS_ORIGINS must be a list or comma/JSON string.")

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: Any) -> str:
        return str(value or "INFO").strip().upper()

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_database_configured(self) -> bool:
        return bool(self.DATABASE_URL)

    @property
    def is_gemini_configured(self) -> bool:
        key = self.GEMINI_API_KEY.strip()
        if not key:
            return False
        placeholder_prefixes = ("your-", "replace-", "changeme", "dummy", "<")
        return not key.lower().startswith(placeholder_prefixes)

    @property
    def is_s3_configured(self) -> bool:
        return bool(
            self.S3_BUCKET.strip()
            and self.S3_ACCESS_KEY_ID.strip()
            and self.S3_SECRET_ACCESS_KEY.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

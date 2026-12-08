"""Pydantic v2 schemas for health, database connectivity, and system info endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness response returned by GET /api/v1/health."""

    status: Literal["healthy"] = "healthy"
    service: str
    version: str
    environment: str
    timestamp: datetime


class DatabaseExtensionsStatus(BaseModel):
    """PostgreSQL optional extension availability flags (null for non-Postgres)."""

    postgis: bool | None = None
    pgvector: bool | None = None


class DatabaseHealthResponse(BaseModel):
    """Graceful database health probe returned by GET /api/v1/health/database."""

    status: Literal["healthy", "unconfigured", "unreachable"]
    configured: bool
    reachable: bool
    dialect: str
    latency_ms: float | None = None
    extensions: DatabaseExtensionsStatus = Field(default_factory=DatabaseExtensionsStatus)
    message: str


class StorageSystemInfo(BaseModel):
    """Active storage backend capabilities and upload limits."""

    backend: Literal["local", "s3"]
    max_upload_mb: int
    allowed_image_types: list[str]
    allowed_video_types: list[str]


class DatabaseSystemInfo(BaseModel):
    """Summary of database configuration state."""

    configured: bool
    dialect: str


class SystemFeaturesInfo(BaseModel):
    """Capability status flags across CV, Gemini, RAG, and deterministic estimation."""

    cv_detection: Literal["stub", "operational"]
    cv_segmentation: Literal["stub", "operational"]
    depth_estimation: Literal["stub", "operational"]
    gemini_llm: Literal["configured", "unconfigured"]
    rag_pipeline: Literal["architecture_ready", "unconfigured"]
    deterministic_estimator: Literal["operational"]


class SystemInfoResponse(BaseModel):
    """Platform capabilities response returned by GET /api/v1/system/info."""

    app_name: str
    version: str
    environment: str
    python_version: str
    storage: StorageSystemInfo
    database: DatabaseSystemInfo
    features: SystemFeaturesInfo

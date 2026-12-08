"""Health and database connectivity probe endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.db.session import check_database_health
from app.schemas.health import (
    DatabaseExtensionsStatus,
    DatabaseHealthResponse,
    HealthResponse,
)

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness health check")
def health_check(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    """Return backend liveness status without failing on unconfigured DB or AI keys."""
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/health/database",
    response_model=DatabaseHealthResponse,
    summary="Database connectivity health check",
)
def database_health_check(
    settings: Settings = Depends(get_app_settings),
) -> DatabaseHealthResponse:
    """Report database configuration and live connectivity gracefully without crashing."""
    probe = check_database_health(settings)
    extensions = probe.get("extensions") or {}
    return DatabaseHealthResponse(
        status=probe["status"],
        configured=bool(probe["configured"]),
        reachable=bool(probe["reachable"]),
        dialect=str(probe["dialect"]),
        latency_ms=probe.get("latency_ms"),
        extensions=DatabaseExtensionsStatus(
            postgis=extensions.get("postgis"),
            pgvector=extensions.get("pgvector"),
        ),
        message=str(probe["message"]),
    )

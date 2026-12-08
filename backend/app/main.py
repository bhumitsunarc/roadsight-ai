"""FastAPI application entrypoint for RoadSight AI."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIDMiddleware, configure_logging, get_logger
from app.db.init_db import init_db

logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize logging, local storage root, and optional local DB cleanly on startup."""
    settings = get_settings()
    configure_logging(level=settings.LOG_LEVEL, log_format=settings.LOG_FORMAT)

    if settings.STORAGE_BACKEND == "local":
        try:
            Path(settings.LOCAL_STORAGE_PATH).expanduser().resolve().mkdir(
                parents=True, exist_ok=True
            )
        except OSError as exc:
            logger.warning("Could not create LOCAL_STORAGE_PATH directory: %s", exc)

    try:
        db_init_result = init_db()
        logger.info("Startup DB init status: %s", db_init_result)
    except Exception as exc:
        logger.warning("Startup DB initialization skipped gracefully: %s", exc)

    yield


def create_app() -> FastAPI:
    """Build and configure the RoadSight AI FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        description=(
            "RoadSight AI — See the Damage. Measure the Impact. Plan the Repair. "
            "API for road inspection intake, deterministic material estimation, "
            "and AI/RAG workflows."
        ),
        version=settings.APP_VERSION,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RequestIDMiddleware)

    register_exception_handlers(application)
    application.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
    return application


app = create_app()

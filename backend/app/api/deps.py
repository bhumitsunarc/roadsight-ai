"""FastAPI dependency providers for settings, DB sessions, storage, AI, and estimation."""

from __future__ import annotations

import threading
from collections.abc import Generator

from fastapi import Depends
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import DatabaseUnavailableError
from app.db.session import get_session_factory
from app.services.agents import AgentOrchestrator
from app.services.ai import GeminiService, VisionAnalysisService
from app.services.cv import YOLOPotholeService
from app.services.estimation import MaterialEstimationEngine
from app.services.geospatial import GeospatialService
from app.services.rag import GeminiEmbeddingProvider, RAGPipeline
from app.storage import StorageBackend, get_storage_backend

_service_lock = threading.Lock()
_cached_gemini_key: tuple[str, str, int] | None = None
_cached_gemini_service: GeminiService | None = None
_cached_yolo_key: tuple[str, str, str] | None = None
_cached_yolo_service: YOLOPotholeService | None = None
_estimation_engine: MaterialEstimationEngine | None = None


def reset_ai_service_cache() -> None:
    """Clear cached AI service instances (helpful for isolated tests)."""
    global _cached_gemini_key, _cached_gemini_service, _cached_yolo_key, _cached_yolo_service
    with _service_lock:
        _cached_gemini_key = None
        _cached_gemini_service = None
        _cached_yolo_key = None
        _cached_yolo_service = None


def get_app_settings() -> Settings:
    """Return active application settings."""
    return get_settings()


def get_db_session(
    settings: Settings = Depends(get_app_settings),
) -> Generator[Session, None, None]:
    """Yield a synchronous SQLAlchemy Session, raising 503 DATABASE_UNAVAILABLE on failure."""
    factory = get_session_factory(settings)
    if factory is None:
        raise DatabaseUnavailableError(
            "Database is not configured. Set DATABASE_URL to enable database endpoints."
        )

    session = factory()
    try:
        yield session
    except (OperationalError, InterfaceError) as exc:
        session.rollback()
        raise DatabaseUnavailableError(
            "Database is configured but currently unreachable."
        ) from exc
    finally:
        session.close()


def get_storage(
    settings: Settings = Depends(get_app_settings),
) -> StorageBackend:
    """Return configured StorageBackend (local disk default or S3)."""
    return get_storage_backend(settings)


def get_estimation_engine() -> MaterialEstimationEngine:
    """Return shared deterministic MaterialEstimationEngine instance."""
    global _estimation_engine
    with _service_lock:
        if _estimation_engine is None:
            _estimation_engine = MaterialEstimationEngine()
        return _estimation_engine


def get_gemini_service(
    settings: Settings = Depends(get_app_settings),
) -> GeminiService:
    """Return a GeminiService preserving sliding-window rate-limiter state per config."""
    global _cached_gemini_key, _cached_gemini_service
    cache_key = (
        settings.GEMINI_API_KEY.strip(),
        settings.GEMINI_MODEL.strip(),
        settings.GEMINI_RATE_LIMIT_RPM,
    )
    with _service_lock:
        if _cached_gemini_service is None or _cached_gemini_key != cache_key:
            _cached_gemini_service = GeminiService(settings=settings)
            _cached_gemini_key = cache_key
        return _cached_gemini_service


def get_rag_pipeline(
    settings: Settings = Depends(get_app_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
) -> RAGPipeline:
    """Return RAGPipeline wired with active settings and GeminiService."""
    return RAGPipeline(
        embedding_provider=GeminiEmbeddingProvider(settings=settings),
        gemini_service=gemini_service,
    )


def get_vision_service(
    settings: Settings = Depends(get_app_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
) -> VisionAnalysisService:
    """Return VisionAnalysisService for Gemini and OpenAI-compatible vision APIs."""
    return VisionAnalysisService(settings=settings, gemini_service=gemini_service)


def get_yolo_service(
    settings: Settings = Depends(get_app_settings),
) -> YOLOPotholeService:
    """Return cached YOLOPotholeService keyed by model weights path and device."""
    global _cached_yolo_key, _cached_yolo_service
    cache_key = (
        settings.YOLO_MODEL_PATH.strip(),
        settings.YOLO_MODEL_NAME.strip(),
        settings.YOLO_DEVICE.strip(),
    )
    with _service_lock:
        if _cached_yolo_service is None or _cached_yolo_key != cache_key:
            _cached_yolo_service = YOLOPotholeService(settings=settings)
            _cached_yolo_key = cache_key
        return _cached_yolo_service


def get_agent_orchestrator(
    gemini_service: GeminiService = Depends(get_gemini_service),
    estimation_engine: MaterialEstimationEngine = Depends(get_estimation_engine),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
) -> AgentOrchestrator:
    """Return AgentOrchestrator wired with active Gemini, Estimation, and RAG services."""
    return AgentOrchestrator(
        gemini_service=gemini_service,
        estimation_engine=estimation_engine,
        rag_pipeline=rag_pipeline,
    )


def get_geospatial_service() -> GeospatialService:
    """Return stateless GeospatialService for PostGIS spatial queries and analytics."""
    return GeospatialService()

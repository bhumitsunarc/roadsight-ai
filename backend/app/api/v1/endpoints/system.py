"""System capabilities and environment metadata endpoint."""

from __future__ import annotations

import platform

from fastapi import APIRouter, Depends

from app.api.deps import (
    get_app_settings,
    get_gemini_service,
    get_rag_pipeline,
    get_yolo_service,
)
from app.core.config import Settings
from app.core.constants import ALLOWED_IMAGE_MIME_TYPES, ALLOWED_VIDEO_MIME_TYPES
from app.db.session import _detect_dialect
from app.schemas.health import (
    DatabaseSystemInfo,
    StorageSystemInfo,
    SystemFeaturesInfo,
    SystemInfoResponse,
)
from app.services.ai import GeminiService
from app.services.cv import YOLOPotholeService
from app.services.rag import RAGPipeline

router = APIRouter(tags=["System"])


@router.get(
    "/system/info",
    response_model=SystemInfoResponse,
    summary="System capabilities and limits",
)
def get_system_info(
    settings: Settings = Depends(get_app_settings),
    gemini_service: GeminiService = Depends(get_gemini_service),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
    yolo_service: YOLOPotholeService = Depends(get_yolo_service),
) -> SystemInfoResponse:
    """Return active backend capabilities, upload limits, DB dialect, and AI/CV mode flags."""
    rag_summary = rag_pipeline.status_summary()
    rag_status = (
        "architecture_ready"
        if rag_summary.get("status") == "architecture_ready"
        else "unconfigured"
    )
    yolo_ready = yolo_service.is_ultralytics_installed() and yolo_service.is_weights_available()
    cv_state = "operational" if yolo_ready else "stub"
    return SystemInfoResponse(
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        python_version=platform.python_version(),
        storage=StorageSystemInfo(
            backend=settings.STORAGE_BACKEND,
            max_upload_mb=settings.MAX_UPLOAD_SIZE_MB,
            allowed_image_types=sorted(ALLOWED_IMAGE_MIME_TYPES.keys()),
            allowed_video_types=sorted(ALLOWED_VIDEO_MIME_TYPES.keys()),
        ),
        database=DatabaseSystemInfo(
            configured=settings.is_database_configured,
            dialect=_detect_dialect(settings.DATABASE_URL),
        ),
        features=SystemFeaturesInfo(
            cv_detection=cv_state,
            cv_segmentation=cv_state,
            depth_estimation="stub",
            gemini_llm="configured" if gemini_service.is_configured() else "unconfigured",
            rag_pipeline=rag_status,
            deterministic_estimator="operational",
        ),
    )

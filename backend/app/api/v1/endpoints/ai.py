"""AI, CV stub, logical agent, and RAG readiness status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import (
    get_agent_orchestrator,
    get_gemini_service,
    get_rag_pipeline,
    get_yolo_service,
)
from app.schemas.ai import (
    AgentStatusInfo,
    AIStatusResponse,
    CVServiceStatusInfo,
    GeminiStatusInfo,
    RAGStatusInfo,
)
from app.services.agents import AgentOrchestrator
from app.services.ai import GeminiService
from app.services.cv import YOLOPotholeService, get_cv_service_statuses
from app.services.rag import RAGPipeline

router = APIRouter(prefix="/ai", tags=["AI & CV"])


@router.get(
    "/status",
    response_model=AIStatusResponse,
    summary="AI, Computer Vision, Agents, and RAG capability status",
)
def get_ai_status(
    gemini_service: GeminiService = Depends(get_gemini_service),
    orchestrator: AgentOrchestrator = Depends(get_agent_orchestrator),
    rag_pipeline: RAGPipeline = Depends(get_rag_pipeline),
    yolo_service: YOLOPotholeService = Depends(get_yolo_service),
) -> AIStatusResponse:
    """Return honest capability statuses across Gemini, CV services, 3 agents, and RAG."""
    configured = gemini_service.is_configured()
    rag_summary = rag_pipeline.status_summary()

    return AIStatusResponse(
        gemini=GeminiStatusInfo(
            configured=configured,
            model=gemini_service.model,
            sdk="google-genai",
            status="ready" if configured else "unconfigured",
            rate_limit_rpm=gemini_service.rate_limit_rpm,
        ),
        cv_services=[
            CVServiceStatusInfo.model_validate(item)
            for item in get_cv_service_statuses(yolo_service=yolo_service)
        ],
        agents=[
            AgentStatusInfo.model_validate(item) for item in orchestrator.describe_agents()
        ],
        rag=RAGStatusInfo(
            status=(
                "architecture_ready"
                if rag_summary.get("status") == "architecture_ready"
                else "unconfigured"
            ),
            vector_backend=str(rag_summary.get("vector_backend", "pgvector_prepared")),
            embeddings_configured=bool(rag_summary.get("embeddings_configured", False)),
            retriever_configured=bool(rag_summary.get("retriever_configured", False)),
        ),
    )

"""AI Assistant chat endpoint routing through logical agents and Gemini."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import get_agent_orchestrator, get_app_settings
from app.core.config import Settings
from app.db.session import get_session_factory
from app.models.inspection import Inspection
from app.models.inspection_image import InspectionImage
from app.models.pothole import Pothole
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.agents import AgentOrchestrator, AgentState

router = APIRouter(tags=["AI Assistant"])


def _load_inspection_context(
    settings: Settings,
    inspection_id: Any,
) -> dict[str, Any]:
    """Best-effort inspection metadata lookup without failing if DB is absent."""
    factory = get_session_factory(settings)
    if factory is None:
        return {}
    try:
        with factory() as db:
            inspection = db.get(Inspection, inspection_id)
            if inspection is None:
                return {}
            image_count = (
                db.scalar(
                    select(func.count(InspectionImage.id)).where(
                        InspectionImage.inspection_id == inspection.id
                    )
                )
                or 0
            )
            pothole_count = (
                db.scalar(
                    select(func.count(Pothole.id)).where(
                        Pothole.inspection_id == inspection.id
                    )
                )
                or 0
            )
            return {
                "inspection_id": str(inspection.id),
                "title": inspection.title,
                "status": inspection.status,
                "road_name": inspection.road_name_snapshot,
                "capture_source": inspection.capture_source,
                "latitude": inspection.latitude,
                "longitude": inspection.longitude,
                "image_count": int(image_count),
                "pothole_count": int(pothole_count),
            }
    except SQLAlchemyError:
        return {}


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat with RoadSight AI logical agents",
)
def chat_with_assistant(
    payload: ChatRequest,
    orchestrator: AgentOrchestrator = Depends(get_agent_orchestrator),
    settings: Settings = Depends(get_app_settings),
) -> ChatResponse:
    """Route chat message through AgentOrchestrator to Gemini and optional RAG."""
    inspection_context: dict[str, Any] = {}
    if payload.inspection_id is not None:
        inspection_context = _load_inspection_context(settings, payload.inspection_id)

    state: AgentState = {
        "user_message": payload.message,
        "requested_role": payload.agent_role,
        "inspection_id": str(payload.inspection_id) if payload.inspection_id else None,
        "inspection_context": inspection_context,
        "use_rag": payload.use_rag,
        "conversation_history": [
            {"role": turn.role, "content": turn.content}
            for turn in payload.conversation_history
        ],
    }

    result_state = orchestrator.run(state)

    return ChatResponse(
        reply=result_state.get("response_text", ""),
        agent_used=result_state.get("agent_used", "RoadInspectionAgent"),
        model=result_state.get("model", settings.GEMINI_MODEL),
        rag_context_used=bool(result_state.get("rag_context_used", False)),
        rag_status=result_state.get("rag_status", "disabled"),
        citations=list(result_state.get("citations") or []),
        warnings=list(result_state.get("warnings") or []),
        timestamp=datetime.now(UTC),
    )

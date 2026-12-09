"""API v1 router aggregating all RoadSight AI endpoints (Phase 1 + Phase 2)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    chat,
    estimates,
    health,
    inspections,
    projects,
    potholes,
    knowledge_documents,
    reports,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(inspections.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(estimates.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(potholes.router)
api_v1_router.include_router(roads.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(knowledge_documents.router)

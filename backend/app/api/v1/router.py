"""API v1 router aggregating all RoadSight AI endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    chat,
    estimates,
    geospatial,
    health,
    inspections,
    knowledge_documents,
    materials,
    measurements,
    potholes,
    projects,
    reports,
    roads,
    system,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(inspections.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(estimates.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(roads.router)
api_v1_router.include_router(potholes.router)
api_v1_router.include_router(measurements.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(knowledge_documents.router)
api_v1_router.include_router(materials.router)
api_v1_router.include_router(geospatial.router)

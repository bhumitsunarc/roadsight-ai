"""API v1 router aggregating all 10 initial RoadSight AI endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import ai, chat, estimates, health, inspections, system

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(system.router)
api_v1_router.include_router(inspections.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(estimates.router)
api_v1_router.include_router(chat.router)

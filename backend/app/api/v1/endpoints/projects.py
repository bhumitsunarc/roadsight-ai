"""Project CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.core.auth import AuthenticatedActor, get_current_actor
from app.core.exceptions import BadRequestError
from app.models.project import Project
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

router = APIRouter(prefix="/projects", tags=["Projects"])


class ProjectCreateRequest(BaseModel):
    """Payload to create a road maintenance project."""

    name: str = Field(default="New Project", min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=120)
    jurisdiction: str | None = Field(default=None, max_length=120)
    status: str = Field(default="active", max_length=32)
    description: str | None = None
    owner_id: uuid.UUID | None = None


@router.get(
    "",
    response_model=ListResponse,
    summary="List projects with pagination",
)
def list_projects(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List projects with pagination."""
    query = select(Project)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Project.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(p) for p in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new project record",
)
def create_project(
    payload: ProjectCreateRequest = Body(default_factory=ProjectCreateRequest),
    db: Session = Depends(get_db_session),
    actor: AuthenticatedActor = Depends(get_current_actor),
) -> IDResponse:
    """Create a new project record."""
    if payload.code:
        existing = db.scalar(select(Project.id).where(Project.code == payload.code))
        if existing is not None:
            raise BadRequestError(f"Project with code '{payload.code}' already exists.")

    project = Project(
        owner_id=payload.owner_id or actor.user_id,
        name=payload.name,
        code=payload.code,
        region=payload.region,
        jurisdiction=payload.jurisdiction,
        status=payload.status,
        description=payload.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return IDResponse(id=str(project.id))

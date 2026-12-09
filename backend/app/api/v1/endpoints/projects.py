"""Project CRUD endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.project import Project
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/projects", tags=["Projects"])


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
    total = db.scalar(query.with_only_columns(func.count(Project.id))) or 0
    rows = db.scalars(
        query.order_by(Project.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [p.model_dump() for p in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new project record",
)
def create_project(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new project record."""
    project = Project(name="New Project")
    db.add(project)
    db.commit()
    db.refresh(project)
    return IDResponse(id=str(project.id))
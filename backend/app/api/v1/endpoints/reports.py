"""Report CRUD endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.report import Report
from app.schemas.common import IDResponse, ListResponse
from app.db.base import Base

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get(
    "",
    response_model=ListResponse,
    summary="List reports with pagination",
)
def list_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db_session),
) -> ListResponse:
    """List reports with pagination."""
    query = select(Report)
    total = db.scalar(query.with_only_columns(func.count(Report.id))) or 0
    rows = db.scalars(
        query.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [r.model_dump() for r in rows]
    return ListResponse(items=items, total=int(total), page=page, page_size=page_size)


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new report record",
)
def create_report(
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new report record."""
    report = Report()
    db.add(report)
    db.commit()
    db.refresh(report)
    return IDResponse(id=str(report.id))
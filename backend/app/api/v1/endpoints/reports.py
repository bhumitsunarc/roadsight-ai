"""Report CRUD endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session
from app.models.report import Report
from app.schemas.common import IDResponse, ListResponse, orm_to_dict

router = APIRouter(prefix="/reports", tags=["Reports"])


class ReportCreateRequest(BaseModel):
    """Payload to create an inspection or repair planning report."""

    title: str = Field(
        default="Inspection Summary Report", min_length=1, max_length=200
    )
    project_id: uuid.UUID | None = None
    inspection_id: uuid.UUID | None = None
    report_type: str = Field(default="inspection_summary", max_length=50)
    status: str = Field(default="draft", max_length=32)
    summary_markdown: str | None = None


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
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ListResponse(
        items=[orm_to_dict(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=IDResponse,
    status_code=201,
    summary="Create a new report record",
)
def create_report(
    payload: ReportCreateRequest = Body(default_factory=ReportCreateRequest),
    db: Session = Depends(get_db_session),
) -> IDResponse:
    """Create a new report record."""
    report = Report(
        project_id=payload.project_id,
        inspection_id=payload.inspection_id,
        title=payload.title,
        report_type=payload.report_type,
        status=payload.status,
        summary_markdown=payload.summary_markdown,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return IDResponse(id=str(report.id))

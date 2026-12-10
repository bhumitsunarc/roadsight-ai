"""Material catalog and authorized administrator pricing/density management endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db_session
from app.core.constants import DEFAULT_CURRENCY
from app.core.exceptions import AppException, ErrorCode, NotFoundError
from app.models.material import Material
from app.models.material_price import MaterialPrice
from app.models.user import User
from app.services.estimation.materials import MaterialSpec

router = APIRouter(prefix="/materials", tags=["Materials"])


class MaterialPriceCreateRequest(BaseModel):
    """Authorized payload to publish a current material unit price."""

    price_per_kg: float = Field(ge=0.0)
    currency: str = Field(default=DEFAULT_CURRENCY, min_length=3, max_length=3)
    region: str = Field(default="global", min_length=1, max_length=120)
    project_id: uuid.UUID | None = None
    supplier_name: str | None = Field(default=None, max_length=150)
    price_source: str = Field(default="Verified Supplier Quote", max_length=150)
    is_indicative: bool = False
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class MaterialConfigUpdateRequest(BaseModel):
    """Authorized payload to update a material's verified density, rate, or allowances."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    compacted_density_kg_m3: float | None = Field(default=None, gt=0.0, le=5000.0)
    loose_density_kg_m3: float | None = Field(default=None, gt=0.0, le=5000.0)
    application_rate_kg_m2: float | None = Field(default=None, gt=0.0, le=10.0)
    default_compaction_allowance_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    default_wastage_allowance_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    specification_reference: str | None = Field(default=None, max_length=200)
    specifications: str | None = None


def _require_admin_actor(
    x_user_role: str | None = Header(default=None, alias="X-RoadSight-Role"),
    x_clerk_user_id: str | None = Header(default=None, alias="X-Clerk-User-Id"),
    db: Session = Depends(get_db_session),
) -> str:
    """Enforce admin authorization via database User record or explicit role header."""
    if x_clerk_user_id:
        user = db.scalar(select(User).where(User.clerk_user_id == x_clerk_user_id.strip()))
        if user is not None and user.role.lower() == "admin" and user.is_active:
            return str(user.id)
    if x_user_role and x_user_role.strip().lower() == "admin":
        return "admin_header"
    raise AppException(
        "Administrator role is required to modify material densities or pricing.",
        code=ErrorCode.FORBIDDEN,
        status_code=status.HTTP_403_FORBIDDEN,
        details={"required_role": "admin"},
    )


def load_db_material_specs(
    db: Session,
    *,
    currency: str = DEFAULT_CURRENCY,
    region: str = "global",
    project_id: uuid.UUID | None = None,
) -> dict[str, MaterialSpec]:
    """Load Material + current MaterialPrice rows into MaterialSpec map."""
    target_currency = (currency or DEFAULT_CURRENCY).strip().upper()
    rows = db.scalars(
        select(Material)
        .options(selectinload(Material.prices))
        .where(Material.is_active.is_(True))
    ).all()

    specs: dict[str, MaterialSpec] = {}
    for mat in rows:
        matching_prices = [
            p
            for p in mat.prices
            if p.is_current and p.currency.upper() == target_currency
        ]
        # Prefer project-specific > regional > global
        chosen_price: MaterialPrice | None = None
        if project_id is not None:
            chosen_price = next(
                (p for p in matching_prices if p.project_id == project_id), None
            )
        if chosen_price is None and region:
            chosen_price = next(
                (p for p in matching_prices if p.region == region and p.project_id is None),
                None,
            )
        if chosen_price is None:
            chosen_price = next(
                (p for p in matching_prices if p.region == "global" and p.project_id is None),
                matching_prices[0] if matching_prices else None,
            )

        specs[mat.code] = MaterialSpec(
            code=mat.code,
            name=mat.name,
            category=mat.category,
            material_type=mat.material_type,
            compacted_density_kg_m3=mat.compacted_density_kg_m3,
            loose_density_kg_m3=mat.loose_density_kg_m3,
            application_rate_kg_m2=mat.application_rate_kg_m2,
            price_per_kg=float(chosen_price.price_per_kg) if chosen_price else None,
            compaction_allowance_pct=mat.default_compaction_allowance_pct,
            wastage_allowance_pct=mat.default_wastage_allowance_pct,
            currency=target_currency,
            specification_reference=mat.specification_reference or "",
            specifications=mat.specifications or "",
            is_reference_preset=True,
            is_indicative_price=chosen_price.is_indicative if chosen_price else True,
            price_source=(
                chosen_price.price_source or chosen_price.supplier_name or "Database Price"
                if chosen_price
                else "Price Unavailable"
            ),
        )
    return specs


def _serialize_material(mat: Material) -> dict[str, Any]:
    current_prices = [
        {
            "id": str(p.id),
            "region": p.region,
            "project_id": str(p.project_id) if p.project_id else None,
            "currency": p.currency,
            "price_per_kg": float(p.price_per_kg),
            "supplier_name": p.supplier_name,
            "price_source": p.price_source,
            "is_indicative": p.is_indicative,
            "effective_from": p.effective_from.isoformat() if p.effective_from else None,
            "effective_to": p.effective_to.isoformat() if p.effective_to else None,
        }
        for p in mat.prices
        if p.is_current
    ]
    return {
        "id": str(mat.id),
        "code": mat.code,
        "name": mat.name,
        "category": mat.category,
        "material_type": mat.material_type,
        "compacted_density_kg_m3": mat.compacted_density_kg_m3,
        "loose_density_kg_m3": mat.loose_density_kg_m3,
        "application_rate_kg_m2": mat.application_rate_kg_m2,
        "default_compaction_allowance_pct": mat.default_compaction_allowance_pct,
        "default_wastage_allowance_pct": mat.default_wastage_allowance_pct,
        "unit_of_measure": mat.unit_of_measure,
        "specification_reference": mat.specification_reference,
        "specifications": mat.specifications,
        "is_active": mat.is_active,
        "current_prices": current_prices,
    }


@router.get("", summary="List configured repair materials and current unit prices")
def list_materials(
    include_inactive: bool = Query(default=False),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    """Return materials catalog with densities, rates, and active unit prices."""
    stmt = select(Material).options(selectinload(Material.prices)).order_by(Material.code.asc())
    if not include_inactive:
        stmt = stmt.where(Material.is_active.is_(True))
    rows = db.scalars(stmt).all()
    return {"items": [_serialize_material(m) for m in rows], "total": len(rows)}


@router.patch(
    "/{material_code}",
    summary="Update verified material density, application rate, or allowance (Admin only)",
)
def update_material_config(
    material_code: str,
    payload: MaterialConfigUpdateRequest,
    _admin: str = Depends(_require_admin_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    """Update material engineering configuration in PostgreSQL."""
    mat = db.scalar(
        select(Material)
        .options(selectinload(Material.prices))
        .where(Material.code == material_code.strip().lower())
    )
    if mat is None:
        raise NotFoundError(f"Material '{material_code}' was not found.")

    if payload.name is not None:
        mat.name = payload.name.strip()
    if payload.compacted_density_kg_m3 is not None:
        mat.compacted_density_kg_m3 = payload.compacted_density_kg_m3
    if payload.loose_density_kg_m3 is not None:
        mat.loose_density_kg_m3 = payload.loose_density_kg_m3
    if payload.application_rate_kg_m2 is not None:
        mat.application_rate_kg_m2 = payload.application_rate_kg_m2
    if payload.default_compaction_allowance_pct is not None:
        mat.default_compaction_allowance_pct = payload.default_compaction_allowance_pct
    if payload.default_wastage_allowance_pct is not None:
        mat.default_wastage_allowance_pct = payload.default_wastage_allowance_pct
    if payload.specification_reference is not None:
        mat.specification_reference = payload.specification_reference.strip()
    if payload.specifications is not None:
        mat.specifications = payload.specifications.strip()

    db.commit()
    db.refresh(mat)
    return _serialize_material(mat)


@router.post(
    "/{material_code}/prices",
    status_code=status.HTTP_201_CREATED,
    summary="Set or update current unit price for a material (Admin only)",
)
def upsert_material_price(
    material_code: str,
    payload: MaterialPriceCreateRequest,
    _admin: str = Depends(_require_admin_actor),
    db: Session = Depends(get_db_session),
) -> dict[str, Any]:
    """Supersede matching current price for region/currency/project and insert new price row."""
    mat = db.scalar(
        select(Material)
        .options(selectinload(Material.prices))
        .where(Material.code == material_code.strip().lower())
    )
    if mat is None:
        raise NotFoundError(f"Material '{material_code}' was not found.")

    norm_currency = payload.currency.strip().upper()
    norm_region = payload.region.strip().lower()

    for existing in mat.prices:
        if (
            existing.is_current
            and existing.currency.upper() == norm_currency
            and existing.region.lower() == norm_region
            and existing.project_id == payload.project_id
        ):
            existing.is_current = False

    new_price = MaterialPrice(
        material_id=mat.id,
        project_id=payload.project_id,
        region=norm_region,
        currency=norm_currency,
        price_per_kg=Decimal(str(payload.price_per_kg)),
        supplier_name=payload.supplier_name.strip() if payload.supplier_name else None,
        price_source=payload.price_source.strip(),
        is_indicative=payload.is_indicative,
        effective_from=payload.effective_from or datetime.now(UTC),
        effective_to=payload.effective_to,
        is_current=True,
    )
    db.add(new_price)
    db.commit()
    db.refresh(mat)
    return _serialize_material(mat)

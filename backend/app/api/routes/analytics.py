from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import require_ops_manager, require_content_owner
from app.database import get_db
from app.services.analytics import (
    query_resolution_summary,
    gap_log_summary,
    content_health,
    escalation_analysis,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
async def resolution_summary(
    days: int = Query(default=7, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_content_owner),
):
    return await query_resolution_summary(db, days)


@router.get("/gaps")
async def gaps(
    days: int = Query(default=7, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_content_owner),
):
    return await gap_log_summary(db, days)


@router.get("/content-health")
async def content_health_report(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_content_owner),
):
    return await content_health(db)


@router.get("/escalations")
async def escalation_report(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_manager),
):
    return await escalation_analysis(db, days)

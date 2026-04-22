import csv
import io
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.rbac import require_ops_manager
from app.database import get_db
from app.models.audit import AuditLog

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/")
async def list_audit_logs(
    event_type: str | None = None,
    user_id: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_manager),
):
    q = select(AuditLog)
    if event_type:
        q = q.where(AuditLog.event_type == event_type)
    if user_id:
        q = q.where(AuditLog.user_id == user_id)
    if from_date:
        q = q.where(AuditLog.timestamp >= from_date)
    if to_date:
        q = q.where(AuditLog.timestamp <= to_date)

    q = q.order_by(AuditLog.timestamp.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    logs = result.scalars().all()

    return [
        {
            "id": str(log.id),
            "event_type": log.event_type.value,
            "session_id": str(log.session_id) if log.session_id else None,
            "user_id": str(log.user_id) if log.user_id else None,
            "article_id": str(log.article_id) if log.article_id else None,
            "outcome": log.outcome,
            "detail": log.detail,
            "reviewer_id": str(log.reviewer_id) if log.reviewer_id else None,
            "timestamp": log.timestamp.isoformat(),
        }
        for log in logs
    ]


@router.get("/export")
async def export_audit_csv(
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_manager),
):
    q = select(AuditLog).order_by(AuditLog.timestamp.asc())
    if from_date:
        q = q.where(AuditLog.timestamp >= from_date)
    if to_date:
        q = q.where(AuditLog.timestamp <= to_date)

    result = await db.execute(q)
    logs = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "event_type", "session_id", "user_id", "article_id",
                     "outcome", "detail", "reviewer_id", "timestamp"])
    for log in logs:
        writer.writerow([
            str(log.id), log.event_type.value,
            str(log.session_id) if log.session_id else "",
            str(log.user_id) if log.user_id else "",
            str(log.article_id) if log.article_id else "",
            log.outcome or "", log.detail or "",
            str(log.reviewer_id) if log.reviewer_id else "",
            log.timestamp.isoformat(),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_log.csv"},
    )

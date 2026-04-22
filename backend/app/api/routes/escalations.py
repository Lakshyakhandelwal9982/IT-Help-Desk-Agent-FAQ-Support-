from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from uuid import UUID

from app.core.rbac import require_support_agent
from app.database import get_db
from app.models.escalation import Escalation, EscalationStatus

router = APIRouter(prefix="/escalations", tags=["escalations"])


class ResolveEscalation(BaseModel):
    resolution_notes: str


@router.get("/")
async def list_escalations(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_support_agent),
):
    q = select(Escalation)
    if status:
        q = q.where(Escalation.status == status)
    result = await db.execute(q.order_by(Escalation.created_at.desc()))
    return result.scalars().all()


@router.post("/{escalation_id}/assign")
async def assign_escalation(
    escalation_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_support_agent),
):
    result = await db.execute(select(Escalation).where(Escalation.id == escalation_id))
    esc = result.scalar_one_or_none()
    if not esc:
        raise HTTPException(status_code=404, detail="Escalation not found")
    esc.assigned_agent_id = current_user.id
    esc.status = EscalationStatus.ASSIGNED
    await db.commit()
    return {"status": "assigned"}


@router.post("/{escalation_id}/resolve")
async def resolve_escalation(
    escalation_id: UUID,
    body: ResolveEscalation,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_support_agent),
):
    from datetime import datetime
    result = await db.execute(select(Escalation).where(Escalation.id == escalation_id))
    esc = result.scalar_one_or_none()
    if not esc:
        raise HTTPException(status_code=404, detail="Escalation not found")
    esc.status = EscalationStatus.RESOLVED
    esc.resolution_notes = body.resolution_notes
    esc.resolved_at = datetime.utcnow()
    await db.commit()
    return {"status": "resolved"}

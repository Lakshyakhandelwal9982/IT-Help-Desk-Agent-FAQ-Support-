from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from uuid import UUID

from app.core.auth import get_current_user
from app.core.rbac import require_ops_manager
from app.database import get_db
from app.models.access_request import AccessRequest, AccessRequestStatus
from app.models.user import User
from app.services.access_request_service import (
    request_access_to_resource, decide_approval, list_pending_for_approver,
    ResourceNotFoundError, AlreadyApprovedError,
)

router = APIRouter(prefix="/access-requests", tags=["access-requests"])


class AccessRequestCreate(BaseModel):
    resource: str
    reason: str


class ApprovalDecisionBody(BaseModel):
    approve: bool
    comment: str | None = None


class LegacyDecision(BaseModel):
    approve: bool
    rejection_reason: str | None = None


@router.post("/")
async def create_access_request(
    body: AccessRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a resource access request. Routes approvals to owners + manager + ops lead as configured."""
    try:
        req = await request_access_to_resource(
            user=current_user,
            query_or_key=body.resource,
            reason=body.reason,
            db=db,
        )
    except ResourceNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AlreadyApprovedError as e:
        raise HTTPException(status_code=409, detail=f"You already have an open/approved request: {e.request_id}")

    return {
        "id": str(req.id),
        "status": req.status.value,
        "resource": req.resource,
        "risk_level": req.risk_level.value,
        "message": "Request submitted. Approvers have been notified.",
    }


@router.get("/my")
async def my_requests(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List access requests I made."""
    result = await db.execute(
        select(AccessRequest).where(AccessRequest.user_id == current_user.id)
    )
    reqs = result.scalars().all()
    return [
        {
            "id": str(r.id), "resource": r.resource, "reason": r.reason,
            "status": r.status.value, "risk_level": r.risk_level.value,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "approved_at": r.approved_at.isoformat() if r.approved_at else None,
            "rejection_reason": r.rejection_reason,
        } for r in reqs
    ]


@router.get("/pending-for-me")
async def pending_for_me(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List access request approvals waiting for *my* decision (as owner/manager/ops lead)."""
    return await list_pending_for_approver(current_user, db)


@router.post("/approvals/{approval_id}/decide")
async def decide_approval_endpoint(
    approval_id: UUID,
    body: ApprovalDecisionBody,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record an approver's decision on a specific approval row."""
    try:
        req = await decide_approval(
            approval_id=approval_id,
            approve=body.approve,
            comment=body.comment,
            approver=current_user,
            db=db,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"request_status": req.status.value}


@router.get("/pending")
async def list_pending(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_manager),
):
    """Legacy: list all pending access requests (Ops Manager view)."""
    result = await db.execute(
        select(AccessRequest).where(AccessRequest.status == AccessRequestStatus.PENDING_APPROVAL)
    )
    return result.scalars().all()


@router.post("/{request_id}/decide")
async def decide_legacy(
    request_id: UUID,
    body: LegacyDecision,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_ops_manager),
):
    """Legacy direct decide endpoint (Ops Manager override)."""
    from datetime import datetime
    result = await db.execute(select(AccessRequest).where(AccessRequest.id == request_id))
    req = result.scalar_one_or_none()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")

    if body.approve:
        req.status = AccessRequestStatus.APPROVED
        req.approved_at = datetime.utcnow()
        req.approver_id = current_user.id
    else:
        req.status = AccessRequestStatus.REJECTED
        req.rejection_reason = body.rejection_reason
        req.approver_id = current_user.id

    await db.commit()
    return {"status": req.status.value}

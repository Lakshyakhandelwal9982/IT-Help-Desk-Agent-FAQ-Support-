"""
Access request service — handles the full flow from "user wants access to X"
to a structured request with correctly-routed approvers.

Flow:
  1. Accept a natural-language query (or resource_key) + reason
  2. Look up the resource in the registry (vector match or exact key)
  3. Check risk-based approval routing:
       - Owner(s) — via resource.approval_mode (ANY_OWNER or ALL_OWNERS)
       - Manager — if resource.require_manager
       - Ops Lead — if resource.require_ops_lead (any one of them)
  4. Create AccessRequest + one AccessRequestApproval row per required approver
  5. When all required decisions are "approved" → status flips to APPROVED
  6. If any required decision is "rejected" → status flips to REJECTED
"""
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.access_request import (
    AccessRequest, AccessRequestStatus, AccessRiskLevel, AccessScope,
)
from app.models.resource_approver import (
    ResourceApprover, ApprovalMode, ApprovalRole, ApprovalDecision,
    AccessRequestApproval, ResourceRiskLevel,
)
from app.models.user import User, UserRole
from app.models.audit import AuditEventType
from app.services import audit_logger
from app.services.resource_registry import find_resource


class ResourceNotFoundError(Exception):
    pass


class AlreadyApprovedError(Exception):
    def __init__(self, request_id: UUID):
        self.request_id = request_id


_RISK_MAP = {
    ResourceRiskLevel.LOW: AccessRiskLevel.LOW,
    ResourceRiskLevel.MEDIUM: AccessRiskLevel.MEDIUM,
    ResourceRiskLevel.HIGH: AccessRiskLevel.HIGH,
}

_SCOPE_MAP_KEY = {
    "permanent": AccessScope.PERMANENT,
    "temporary": AccessScope.TEMPORARY,
    "event_scoped": AccessScope.EVENT_SCOPED,
}


async def _find_ops_leads(db: AsyncSession) -> list[User]:
    result = await db.execute(
        select(User).where(
            User.role == UserRole.IT_OPERATIONS_LEAD,
            User.is_active == True,
        )
    )
    return list(result.scalars().all())


async def request_access_to_resource(
    user: User,
    query_or_key: str,
    reason: str,
    db: AsyncSession,
    session_id: UUID | None = None,
) -> AccessRequest:
    """Create an access request for a resource, routing approvals correctly."""
    # Try exact key match first
    result = await db.execute(
        select(ResourceApprover).where(
            ResourceApprover.resource_key == query_or_key,
            ResourceApprover.status == "PUBLISHED",
        )
    )
    resource = result.scalar_one_or_none()

    if not resource:
        matches = await find_resource(query_or_key, db, top_k=1)
        if not matches or matches[0].score < 0.50:
            raise ResourceNotFoundError(
                f"No matching resource found for '{query_or_key}'. "
                f"Resource owners must register it in the Resource Registry first."
            )
        resource = matches[0].resource

    # Duplicate open/approved request check
    existing = await db.execute(
        select(AccessRequest).where(
            AccessRequest.user_id == user.id,
            AccessRequest.resource_approver_id == resource.id,
            AccessRequest.status.in_([
                AccessRequestStatus.PENDING_APPROVAL,
                AccessRequestStatus.APPROVED,
                AccessRequestStatus.PROVISIONED,
            ]),
        )
    )
    open_req = existing.scalar_one_or_none()
    if open_req:
        raise AlreadyApprovedError(open_req.id)

    expiry = None
    if resource.default_scope != "permanent" and resource.default_duration_days:
        expiry = datetime.utcnow() + timedelta(days=resource.default_duration_days)

    req = AccessRequest(
        user_id=user.id,
        resource=resource.resource_key,
        reason=reason or f"Access requested via chat: {query_or_key}",
        scope=_SCOPE_MAP_KEY.get(resource.default_scope.value, AccessScope.PERMANENT),
        risk_level=_RISK_MAP.get(resource.risk_level, AccessRiskLevel.MEDIUM),
        status=AccessRequestStatus.PENDING_APPROVAL,
        resource_approver_id=resource.id,
        expiry_at=expiry,
    )
    db.add(req)
    await db.flush()

    # Create approval rows
    approval_count = 0
    for owner in resource.owners:
        if owner.id == user.id:
            continue  # requester can't approve their own
        db.add(AccessRequestApproval(
            access_request_id=req.id,
            approver_id=owner.id,
            approver_role=ApprovalRole.OWNER,
        ))
        approval_count += 1

    if resource.require_manager and user.manager_id:
        db.add(AccessRequestApproval(
            access_request_id=req.id,
            approver_id=user.manager_id,
            approver_role=ApprovalRole.MANAGER,
        ))
        approval_count += 1

    if resource.require_ops_lead:
        for lead in await _find_ops_leads(db):
            if lead.id == user.id:
                continue
            db.add(AccessRequestApproval(
                access_request_id=req.id,
                approver_id=lead.id,
                approver_role=ApprovalRole.OPS_LEAD,
            ))
            approval_count += 1

    # Edge case: no approvers can be routed to (requester is the only owner + no manager set).
    # Auto-approve since there's nobody else who needs to decide.
    if approval_count == 0:
        req.status = AccessRequestStatus.APPROVED
        req.approved_at = datetime.utcnow()
        await audit_logger.log_event(
            db, AuditEventType.ACCESS_GRANTED,
            user_id=user.id, session_id=session_id,
            outcome=f"auto_approved:no_distinct_approvers",
            detail=f"resource:{resource.resource_key}",
        )

    await audit_logger.log_event(
        db, AuditEventType.ACCESS_REQUESTED,
        user_id=user.id, session_id=session_id,
        detail=f"resource:{resource.resource_key}",
        outcome=f"request_id:{req.id},approvers:{approval_count}",
    )
    await db.commit()
    await db.refresh(req)

    # Fire-and-forget Teams DM to each approver (no-op if they haven't messaged the bot yet)
    if approval_count > 0:
        try:
            from app.services.teams_notifications import notify_all_approvers
            await notify_all_approvers(
                db=db, request_id=req.id, requester=user,
                resource_name=resource.resource_name, reason=req.reason,
                risk_level=req.risk_level.value,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Teams notification failed (non-blocking)")

    return req


async def decide_approval(
    approval_id: UUID,
    approve: bool,
    comment: str | None,
    approver: User,
    db: AsyncSession,
) -> AccessRequest:
    """Record an individual approver's decision. Updates overall request status if all decisions are in."""
    result = await db.execute(
        select(AccessRequestApproval).where(AccessRequestApproval.id == approval_id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise ValueError("Approval not found")
    if approval.approver_id != approver.id:
        raise PermissionError("You are not the assigned approver for this decision")
    if approval.decision != ApprovalDecision.PENDING:
        raise ValueError(f"Already decided: {approval.decision.value}")

    approval.decision = ApprovalDecision.APPROVED if approve else ApprovalDecision.REJECTED
    approval.comment = comment
    approval.decided_at = datetime.utcnow()

    req_result = await db.execute(
        select(AccessRequest).where(AccessRequest.id == approval.access_request_id)
    )
    req = req_result.scalar_one()
    resource_result = await db.execute(
        select(ResourceApprover).where(ResourceApprover.id == req.resource_approver_id)
    )
    resource = resource_result.scalar_one_or_none()

    # Any rejection → overall request rejected
    if not approve:
        req.status = AccessRequestStatus.REJECTED
        req.rejection_reason = comment or "Rejected by approver"
        await audit_logger.log_event(
            db, AuditEventType.ACCESS_REVOKED,
            user_id=approver.id, outcome=f"rejected_by:{approver.name}",
            detail=f"request_id:{req.id}",
        )
        await db.commit()
        await db.refresh(req)
        await _notify_requester_best_effort(db, req, resource, approver, approved=False, comment=comment)
        return req

    # Determine if all required approvals are in
    all_approvals_result = await db.execute(
        select(AccessRequestApproval).where(AccessRequestApproval.access_request_id == req.id)
    )
    all_approvals = list(all_approvals_result.scalars().all())

    def _role_decisions(role: ApprovalRole):
        return [a for a in all_approvals if a.approver_role == role]

    owner_decisions = _role_decisions(ApprovalRole.OWNER)
    manager_decisions = _role_decisions(ApprovalRole.MANAGER)
    ops_lead_decisions = _role_decisions(ApprovalRole.OPS_LEAD)

    def _all_approved(decisions): return all(d.decision == ApprovalDecision.APPROVED for d in decisions)
    def _any_approved(decisions): return any(d.decision == ApprovalDecision.APPROVED for d in decisions)

    if resource and resource.approval_mode == ApprovalMode.ALL_OWNERS:
        owners_ok = len(owner_decisions) == 0 or _all_approved(owner_decisions)
    else:
        owners_ok = len(owner_decisions) == 0 or _any_approved(owner_decisions)

    manager_ok = len(manager_decisions) == 0 or _all_approved(manager_decisions)
    ops_lead_ok = len(ops_lead_decisions) == 0 or _any_approved(ops_lead_decisions)

    fully_approved = owners_ok and manager_ok and ops_lead_ok
    if fully_approved:
        req.status = AccessRequestStatus.APPROVED
        req.approver_id = approver.id
        req.approved_at = datetime.utcnow()
        await audit_logger.log_event(
            db, AuditEventType.ACCESS_GRANTED,
            user_id=approver.id, outcome=f"request_id:{req.id}",
            detail=f"resource:{req.resource}",
        )

    await db.commit()
    await db.refresh(req)

    if fully_approved:
        await _notify_requester_best_effort(db, req, resource, approver, approved=True, comment=comment)

    return req


async def _notify_requester_best_effort(
    db: AsyncSession,
    req: AccessRequest,
    resource: ResourceApprover | None,
    approver: User,
    approved: bool,
    comment: str | None,
) -> None:
    """Send a Teams DM to the requester telling them the final decision. Non-blocking."""
    try:
        from app.services.teams_notifications import notify_requester_of_decision
        requester_result = await db.execute(select(User).where(User.id == req.user_id))
        requester = requester_result.scalar_one_or_none()
        if not requester:
            return
        resource_name = resource.resource_name if resource else req.resource
        await notify_requester_of_decision(
            requester=requester,
            resource=resource_name,
            approved=approved,
            approver_name=approver.name,
            comment=comment,
        )
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Requester decision DM failed (non-blocking)")


async def list_pending_for_approver(approver: User, db: AsyncSession) -> list[dict]:
    """Return access request approvals assigned to this user that are still PENDING."""
    result = await db.execute(
        select(AccessRequestApproval).where(
            AccessRequestApproval.approver_id == approver.id,
            AccessRequestApproval.decision == ApprovalDecision.PENDING,
        )
    )
    pending = list(result.scalars().all())

    items = []
    for a in pending:
        req_result = await db.execute(select(AccessRequest).where(AccessRequest.id == a.access_request_id))
        req = req_result.scalar_one_or_none()
        if not req or req.status != AccessRequestStatus.PENDING_APPROVAL:
            continue
        req_user_result = await db.execute(select(User).where(User.id == req.user_id))
        req_user = req_user_result.scalar_one_or_none()
        items.append({
            "approval_id": str(a.id),
            "approver_role": a.approver_role.value,
            "request_id": str(req.id),
            "requested_by": {"id": str(req_user.id), "name": req_user.name, "email": req_user.email} if req_user else None,
            "resource": req.resource,
            "reason": req.reason,
            "risk_level": req.risk_level.value,
            "scope": req.scope.value,
            "created_at": req.created_at.isoformat() if req.created_at else None,
        })
    return items

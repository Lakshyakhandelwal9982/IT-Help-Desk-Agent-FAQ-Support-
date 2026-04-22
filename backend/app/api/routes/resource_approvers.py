"""
Resource Registry routes.

- Any authenticated user can create a resource they own (self-serve)
- Ops Lead must approve before it goes live (prevents fake ownership claims)
- Embedding is generated on approval so the agent can vector-match user queries to resources
"""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.core.rbac import require_ops_lead
from app.database import get_db
from app.models.user import User
from sqlalchemy import insert, delete
from app.models.resource_approver import (
    ResourceApprover, ResourceStatus, ResourceType, ApprovalMode,
    ResourceRiskLevel, ResourceScope, resource_owners_table,
)
from app.models.audit import AuditEventType
from app.services import audit_logger
from app.services.resource_registry import index_resource, find_resource

router = APIRouter(prefix="/resource-approvers", tags=["resource-approvers"])


class OwnerAssignment(BaseModel):
    user_id: UUID


class ResourceCreate(BaseModel):
    resource_key: str = Field(max_length=255)
    resource_name: str = Field(max_length=255)
    resource_type: ResourceType
    description: str
    owner_ids: list[UUID] = Field(default_factory=list, description="User IDs who can approve. Requester is auto-added if omitted.")
    approval_mode: ApprovalMode = ApprovalMode.ANY_OWNER
    require_manager: bool = False
    require_ops_lead: bool = False
    risk_level: ResourceRiskLevel = ResourceRiskLevel.MEDIUM
    default_scope: ResourceScope = ResourceScope.PERMANENT
    default_duration_days: int | None = None


class ResourceUpdate(BaseModel):
    resource_name: str | None = None
    description: str | None = None
    owner_ids: list[UUID] | None = None
    approval_mode: ApprovalMode | None = None
    require_manager: bool | None = None
    require_ops_lead: bool | None = None
    risk_level: ResourceRiskLevel | None = None
    default_scope: ResourceScope | None = None
    default_duration_days: int | None = None


class ResourceReview(BaseModel):
    approve: bool
    comment: str | None = None


def _serialize(resource: ResourceApprover) -> dict:
    return {
        "id": str(resource.id),
        "resource_key": resource.resource_key,
        "resource_name": resource.resource_name,
        "resource_type": resource.resource_type.value,
        "description": resource.description,
        "approval_mode": resource.approval_mode.value,
        "require_manager": resource.require_manager,
        "require_ops_lead": resource.require_ops_lead,
        "risk_level": resource.risk_level.value,
        "default_scope": resource.default_scope.value,
        "default_duration_days": resource.default_duration_days,
        "status": resource.status.value,
        "created_by": str(resource.created_by),
        "reviewed_by": str(resource.reviewed_by) if resource.reviewed_by else None,
        "reviewer_comment": resource.reviewer_comment,
        "owners": [{"id": str(o.id), "name": o.name, "email": o.email} for o in resource.owners],
        "created_at": resource.created_at.isoformat() if resource.created_at else None,
    }


@router.get("/")
async def list_resources(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(ResourceApprover).options(selectinload(ResourceApprover.owners))
    if status:
        q = q.where(ResourceApprover.status == status)
    elif current_user.role.value == "user":
        q = q.where(ResourceApprover.status == ResourceStatus.PUBLISHED)
    result = await db.execute(q)
    resources = result.scalars().all()
    return [_serialize(r) for r in resources]


@router.get("/search")
async def search_resources(
    q: str,
    top_k: int = 3,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Semantic search — returns best-matching published resources for a query."""
    matches = await find_resource(q, db, top_k=top_k)
    return [{"resource": _serialize(m.resource), "score": m.score} for m in matches]


@router.get("/{resource_id}")
async def get_resource(
    resource_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ResourceApprover).options(selectinload(ResourceApprover.owners)).where(ResourceApprover.id == resource_id))
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _serialize(resource)


@router.post("/", status_code=201)
async def create_resource(
    body: ResourceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dup = await db.execute(select(ResourceApprover).where(ResourceApprover.resource_key == body.resource_key))
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Resource key '{body.resource_key}' already exists")

    resource = ResourceApprover(
        resource_key=body.resource_key,
        resource_name=body.resource_name,
        resource_type=body.resource_type,
        description=body.description,
        approval_mode=body.approval_mode,
        require_manager=body.require_manager,
        require_ops_lead=body.require_ops_lead,
        risk_level=body.risk_level,
        default_scope=body.default_scope,
        default_duration_days=body.default_duration_days,
        created_by=current_user.id,
    )
    db.add(resource)
    await db.flush()

    owner_ids = set(body.owner_ids) | {current_user.id}
    if owner_ids:
        await db.execute(insert(resource_owners_table).values([
            {"resource_id": resource.id, "user_id": uid} for uid in owner_ids
        ]))

    await db.commit()

    fresh = await db.execute(
        select(ResourceApprover)
        .options(selectinload(ResourceApprover.owners))
        .where(ResourceApprover.id == resource.id)
    )
    return _serialize(fresh.scalar_one())


@router.put("/{resource_id}")
async def update_resource(
    resource_id: UUID,
    body: ResourceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ResourceApprover).options(selectinload(ResourceApprover.owners)).where(ResourceApprover.id == resource_id))
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if resource.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only the creator can edit this resource")
    if resource.status not in (ResourceStatus.DRAFT, ResourceStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Only draft or rejected resources can be edited")

    updates = body.model_dump(exclude_unset=True)
    owner_ids = updates.pop("owner_ids", None)

    for field, value in updates.items():
        setattr(resource, field, value)

    if owner_ids is not None:
        owner_ids_set = set(owner_ids) | {current_user.id}
        await db.execute(delete(resource_owners_table).where(resource_owners_table.c.resource_id == resource.id))
        if owner_ids_set:
            await db.execute(insert(resource_owners_table).values([
                {"resource_id": resource.id, "user_id": uid} for uid in owner_ids_set
            ]))

    await db.commit()

    fresh = await db.execute(
        select(ResourceApprover)
        .options(selectinload(ResourceApprover.owners))
        .where(ResourceApprover.id == resource.id)
    )
    return _serialize(fresh.scalar_one())


@router.post("/{resource_id}/submit")
async def submit_for_review(
    resource_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ResourceApprover).options(selectinload(ResourceApprover.owners)).where(ResourceApprover.id == resource_id))
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if resource.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Only the creator can submit this resource")
    resource.status = ResourceStatus.PENDING_REVIEW
    await db.commit()
    return {"status": "submitted"}


@router.post("/{resource_id}/review")
async def review_resource(
    resource_id: UUID,
    body: ResourceReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_lead),
):
    result = await db.execute(select(ResourceApprover).options(selectinload(ResourceApprover.owners)).where(ResourceApprover.id == resource_id))
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if resource.created_by == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot approve your own resource entry")

    resource.status = ResourceStatus.PUBLISHED if body.approve else ResourceStatus.REJECTED
    resource.reviewed_by = current_user.id
    resource.reviewer_comment = body.comment

    event = AuditEventType.CONTENT_APPROVED if body.approve else AuditEventType.CONTENT_REJECTED
    await audit_logger.log_event(
        db, event, user_id=current_user.id,
        detail=f"resource:{resource.resource_key}", outcome=body.comment,
    )

    if body.approve:
        await index_resource(resource, db)

    await db.commit()
    return {"status": "approved" if body.approve else "rejected"}

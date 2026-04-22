from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from uuid import UUID

from app.core.rbac import require_platform_engineer, require_ops_lead
from app.core.auth import get_current_user
from app.database import get_db
from app.models.tool import Tool, ToolStatus
from app.models.user import User

router = APIRouter(prefix="/tools", tags=["tools"])


class ToolCreate(BaseModel):
    name: str
    description: str
    category: str
    endpoint: str
    http_method: str = "POST"
    auth_type: str = "api_key"
    params: list[dict] | None = None
    eligibility_rules: list[dict] | None = None
    approval_required: bool = True
    approval_level: str = "manager"
    sla_hours: int = 4
    success_message: str | None = None
    failure_message: str | None = None
    fallback_action: str | None = None


class ToolReview(BaseModel):
    approve: bool
    comment: str | None = None


@router.get("/")
async def list_tools(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_platform_engineer),
):
    result = await db.execute(select(Tool).order_by(Tool.created_at.desc()))
    return result.scalars().all()


@router.get("/published")
async def list_published_tools(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tool).where(Tool.status == ToolStatus.PUBLISHED))
    return result.scalars().all()


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_tool(
    body: ToolCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_platform_engineer),
):
    tool = Tool(**body.model_dump(), created_by=current_user.id)
    db.add(tool)
    await db.commit()
    await db.refresh(tool)
    return tool


@router.post("/{tool_id}/submit")
async def submit_tool(
    tool_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_platform_engineer),
):
    result = await db.execute(select(Tool).where(Tool.id == tool_id))
    tool = result.scalar_one_or_none()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    tool.status = ToolStatus.PENDING_REVIEW
    await db.commit()
    return {"status": "submitted"}


@router.post("/{tool_id}/review")
async def review_tool(
    tool_id: UUID,
    body: ToolReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_lead),
):
    result = await db.execute(select(Tool).where(Tool.id == tool_id))
    tool = result.scalar_one_or_none()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    if tool.created_by == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot approve your own tool")
    tool.status = ToolStatus.PUBLISHED if body.approve else ToolStatus.REJECTED
    tool.reviewed_by = current_user.id
    await db.commit()
    return {"status": "approved" if body.approve else "rejected"}

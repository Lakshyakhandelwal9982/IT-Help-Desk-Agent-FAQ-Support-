import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.services import agent

router = APIRouter(prefix="/chat", tags=["chat"])


class QueryRequest(BaseModel):
    message: str
    session_id: str | None = None
    step_resolved: bool | None = Field(
        default=None,
        description="True/False when user responds to a troubleshooting step. Null for new queries.",
    )


class QueryResponse(BaseModel):
    session_id: str
    answer: str
    intent: str | None
    article_id: str | None
    is_troubleshooting: bool
    current_step: int | None
    total_steps: int | None
    is_resolved: bool
    is_escalated: bool
    show_rating: bool
    confidence: str
    source_references: list[str]


class RatingRequest(BaseModel):
    session_id: str
    rating: int = Field(ge=1, le=5)


@router.post("/query", response_model=QueryResponse)
async def query(
    body: QueryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session_uuid = uuid.UUID(body.session_id) if body.session_id else None

    result = await agent.process_query(
        query=body.message,
        session_id=session_uuid,
        user=current_user,
        db=db,
        user_confirmed_step_resolved=body.step_resolved,
    )

    return QueryResponse(
        session_id=result.session_id,
        answer=result.answer,
        intent=result.intent,
        article_id=result.article_id,
        is_troubleshooting=result.is_troubleshooting,
        current_step=result.current_step,
        total_steps=result.total_steps,
        is_resolved=result.is_resolved,
        is_escalated=result.is_escalated,
        show_rating=result.show_rating,
        confidence=result.confidence,
        source_references=result.source_references,
    )


@router.post("/rate")
async def rate_interaction(
    body: RatingRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await agent.submit_rating(
        session_id=uuid.UUID(body.session_id),
        rating=body.rating,
        user_id=current_user.id,
        db=db,
    )
    return {"status": "ok"}

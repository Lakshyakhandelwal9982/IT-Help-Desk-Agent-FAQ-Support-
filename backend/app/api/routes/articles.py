from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from uuid import UUID

from app.core.rbac import require_content_owner, require_ops_lead
from app.core.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.models.article import FAQArticle, ArticleStatus
from app.models.audit import AuditEventType
from app.services import audit_logger
from app.services.knowledge_base import index_article

router = APIRouter(prefix="/articles", tags=["articles"])


class ArticleCreate(BaseModel):
    title: str
    category: str
    content: str
    steps: list[str] | None = None
    is_troubleshooting: bool = False
    context_tags: list[str] | None = None


class ArticleUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    content: str | None = None
    steps: list[str] | None = None
    is_troubleshooting: bool | None = None
    context_tags: list[str] | None = None


class ArticleReview(BaseModel):
    approve: bool
    comment: str | None = None


@router.get("/")
async def list_articles(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(FAQArticle)
    if status:
        q = q.where(FAQArticle.status == status)
    elif current_user.role.value == "user":
        q = q.where(FAQArticle.status == ArticleStatus.PUBLISHED)
    result = await db.execute(q)
    articles = result.scalars().all()
    return articles


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_article(
    body: ArticleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_content_owner),
):
    article = FAQArticle(**body.model_dump(), author_id=current_user.id)
    db.add(article)
    await db.commit()
    await db.refresh(article)
    return article


@router.put("/{article_id}")
async def update_article(
    article_id: UUID,
    body: ArticleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_content_owner),
):
    result = await db.execute(select(FAQArticle).where(FAQArticle.id == article_id))
    article = result.scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    if article.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the author can edit this article")
    if article.status not in (ArticleStatus.DRAFT, ArticleStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Only draft or rejected articles can be edited")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(article, field, value)

    await db.commit()
    await db.refresh(article)
    return article


@router.post("/{article_id}/submit")
async def submit_for_review(
    article_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_content_owner),
):
    result = await db.execute(select(FAQArticle).where(FAQArticle.id == article_id))
    article = result.scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    article.status = ArticleStatus.PENDING_REVIEW
    await db.commit()
    return {"status": "submitted"}


@router.post("/{article_id}/review")
async def review_article(
    article_id: UUID,
    body: ArticleReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_lead),
):
    result = await db.execute(select(FAQArticle).where(FAQArticle.id == article_id))
    article = result.scalar_one_or_none()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    if article.author_id == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot approve your own article")

    article.status = ArticleStatus.PUBLISHED if body.approve else ArticleStatus.REJECTED
    article.reviewer_id = current_user.id
    article.reviewer_comment = body.comment

    event = AuditEventType.CONTENT_APPROVED if body.approve else AuditEventType.CONTENT_REJECTED
    await audit_logger.log_event(db, event, user_id=current_user.id,
                                 article_id=article.id, outcome=body.comment)

    if body.approve:
        await index_article(article, db)
        await audit_logger.log_event(db, AuditEventType.ARTICLE_PUBLISHED,
                                     user_id=current_user.id, article_id=article.id)

    await db.commit()
    return {"status": "approved" if body.approve else "rejected"}

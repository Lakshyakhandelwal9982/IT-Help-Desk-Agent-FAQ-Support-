import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.session import Session, SessionStatus
from app.models.article import FAQArticle


async def get_or_create_session(
    user_id: uuid.UUID,
    session_id: uuid.UUID | None,
    db: AsyncSession,
) -> Session:
    if session_id:
        result = await db.execute(
            select(Session).where(Session.id == session_id, Session.user_id == user_id)
        )
        session = result.scalar_one_or_none()
        if session and session.status in (SessionStatus.ACTIVE, SessionStatus.TROUBLESHOOTING):
            return session

    session = Session(user_id=user_id, status=SessionStatus.ACTIVE)
    db.add(session)
    await db.flush()
    return session


async def start_troubleshooting(session: Session, article: FAQArticle, db: AsyncSession) -> None:
    session.status = SessionStatus.TROUBLESHOOTING
    session.current_article_id = article.id
    session.current_step_index = 0
    await db.flush()


async def advance_step(session: Session, db: AsyncSession) -> None:
    session.current_step_index += 1
    await db.flush()


async def close_session(session: Session, status: SessionStatus, db: AsyncSession) -> None:
    session.status = status
    session.closed_at = datetime.utcnow()
    session.current_article_id = None
    session.current_step_index = 0
    await db.flush()

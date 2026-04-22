import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog, AuditEventType


async def log_event(
    db: AsyncSession,
    event_type: AuditEventType,
    *,
    session_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    article_id: uuid.UUID | None = None,
    reviewer_id: uuid.UUID | None = None,
    outcome: str | None = None,
    detail: str | None = None,
) -> None:
    """Append an immutable audit event. Never updates or deletes."""
    entry = AuditLog(
        session_id=session_id,
        user_id=user_id,
        event_type=event_type,
        article_id=article_id,
        reviewer_id=reviewer_id,
        outcome=outcome,
        detail=detail,
        timestamp=datetime.utcnow(),
    )
    db.add(entry)
    # Intentionally not committing here — caller controls the transaction

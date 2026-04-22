"""Analytics queries for dashboards and scheduled reports."""
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text, and_


async def query_resolution_summary(db: AsyncSession, days: int = 7) -> dict:
    since = datetime.utcnow() - timedelta(days=days)

    total_q = await db.execute(
        text("SELECT COUNT(*) FROM interaction_logs WHERE timestamp >= :since"),
        {"since": since},
    )
    total = total_q.scalar() or 0

    escalated_q = await db.execute(
        text("SELECT COUNT(*) FROM interaction_logs WHERE timestamp >= :since AND escalated = true"),
        {"since": since},
    )
    escalated = escalated_q.scalar() or 0

    resolved = total - escalated

    avg_rating_q = await db.execute(
        text("SELECT AVG(rating) FROM interaction_logs WHERE timestamp >= :since AND rating IS NOT NULL"),
        {"since": since},
    )
    avg_rating = avg_rating_q.scalar()

    by_category_q = await db.execute(
        text("""
            SELECT fa.category, COUNT(*) as count
            FROM interaction_logs il
            JOIN faq_articles fa ON fa.id = il.article_id
            WHERE il.timestamp >= :since
            GROUP BY fa.category
            ORDER BY count DESC
            LIMIT 10
        """),
        {"since": since},
    )
    by_category = [{"category": r[0], "count": r[1]} for r in by_category_q.fetchall()]

    return {
        "period_days": days,
        "total_queries": total,
        "resolved": resolved,
        "escalated": escalated,
        "resolution_rate": round(resolved / total * 100, 1) if total else 0,
        "escalation_rate": round(escalated / total * 100, 1) if total else 0,
        "avg_satisfaction": round(float(avg_rating), 2) if avg_rating else None,
        "by_category": by_category,
    }


async def gap_log_summary(db: AsyncSession, days: int = 7) -> dict:
    since = datetime.utcnow() - timedelta(days=days)

    rows = await db.execute(
        text("""
            SELECT query_text, COUNT(*) as frequency
            FROM gap_log
            WHERE timestamp >= :since
            GROUP BY query_text
            ORDER BY frequency DESC
            LIMIT 50
        """),
        {"since": since},
    )
    gaps = [{"query": r[0], "frequency": r[1]} for r in rows.fetchall()]

    total_q = await db.execute(
        text("SELECT COUNT(*) FROM gap_log WHERE timestamp >= :since"),
        {"since": since},
    )
    total = total_q.scalar() or 0

    return {"period_days": days, "total_unmatched": total, "top_gaps": gaps}


async def content_health(db: AsyncSession) -> dict:
    counts = await db.execute(
        text("""
            SELECT status, COUNT(*) as count
            FROM faq_articles
            GROUP BY status
        """)
    )
    status_counts = {r[0]: r[1] for r in counts.fetchall()}

    overdue = await db.execute(
        text("""
            SELECT COUNT(*) FROM faq_articles
            WHERE status = 'published' AND review_due_date < NOW()
        """)
    )
    overdue_count = overdue.scalar() or 0

    low_satisfaction = await db.execute(
        text("""
            SELECT fa.id, fa.title, AVG(il.rating) as avg_rating, COUNT(il.id) as interactions
            FROM faq_articles fa
            JOIN interaction_logs il ON il.article_id = fa.id
            WHERE il.rating IS NOT NULL
            GROUP BY fa.id, fa.title
            HAVING AVG(il.rating) < 3
            ORDER BY avg_rating ASC
            LIMIT 10
        """)
    )
    low_sat = [{"id": str(r[0]), "title": r[1], "avg_rating": round(float(r[2]), 2), "interactions": r[3]}
               for r in low_satisfaction.fetchall()]

    return {
        "status_counts": status_counts,
        "overdue_for_review": overdue_count,
        "low_satisfaction_articles": low_sat,
    }


async def escalation_analysis(db: AsyncSession, days: int = 30) -> dict:
    since = datetime.utcnow() - timedelta(days=days)

    rows = await db.execute(
        text("""
            SELECT e.escalation_reason, COUNT(*) as count,
                   AVG(EXTRACT(EPOCH FROM (e.resolved_at - e.created_at))/3600) as avg_resolution_hours
            FROM escalations e
            WHERE e.created_at >= :since
            GROUP BY e.escalation_reason
            ORDER BY count DESC
        """),
        {"since": since},
    )
    patterns = [
        {"reason": r[0], "count": r[1],
         "avg_resolution_hours": round(float(r[2]), 1) if r[2] else None}
        for r in rows.fetchall()
    ]

    sla_breached = await db.execute(
        text("""
            SELECT COUNT(*) FROM escalations
            WHERE created_at >= :since AND status = 'sla_breached'
        """),
        {"since": since},
    )

    return {
        "period_days": days,
        "patterns": patterns,
        "sla_breached": sla_breached.scalar() or 0,
    }

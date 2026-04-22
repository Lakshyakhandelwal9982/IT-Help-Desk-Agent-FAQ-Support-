"""Background SLA monitor — runs on app startup, checks every 5 minutes."""
import asyncio
import logging
from datetime import datetime

from sqlalchemy import select, text

from app.database import AsyncSessionLocal
from app.models.escalation import Escalation, EscalationStatus

logger = logging.getLogger(__name__)


async def check_sla_breaches():
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(Escalation).where(
                    Escalation.status.in_([EscalationStatus.PENDING, EscalationStatus.ASSIGNED]),
                    Escalation.sla_deadline < datetime.utcnow(),
                )
            )
            breached = result.scalars().all()
            for esc in breached:
                esc.status = EscalationStatus.SLA_BREACHED
                logger.warning(f"SLA breached for escalation {esc.id} (session {esc.session_id})")
            if breached:
                await db.commit()
                logger.info(f"Marked {len(breached)} escalations as SLA_BREACHED")
        except Exception as e:
            logger.error(f"SLA monitor error: {e}")


async def run_sla_monitor():
    """Runs forever, checking SLA every 5 minutes."""
    while True:
        await check_sla_breaches()
        await asyncio.sleep(300)

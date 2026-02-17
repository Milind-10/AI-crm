from __future__ import annotations

import asyncio
import logging

from app.services.followup_service import process_due_followups

logger = logging.getLogger(__name__)


async def run_followup_scheduler(interval_seconds: int = 60) -> None:
    """Run followup checks in a polling loop."""
    while True:
        try:
            sent_count = process_due_followups()
            if sent_count:
                logger.info("Followup scheduler cycle complete | sent=%s", sent_count)
        except Exception:
            logger.exception("Followup scheduler cycle failed")
        await asyncio.sleep(interval_seconds)

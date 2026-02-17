from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.integrations import crm_api
from app.integrations.messaging_api import send_message
from app.services.analytics_service import track_event

logger = logging.getLogger(__name__)

FOLLOWUP_MINUTE_THRESHOLDS = [
    int(item.strip())
    for item in settings.followup_intervals_minutes_csv.split(",")
    if item.strip().isdigit()
]
if len(FOLLOWUP_MINUTE_THRESHOLDS) != 3:
    FOLLOWUP_MINUTE_THRESHOLDS = [1, 3, 7]

FOLLOWUP_TEXT_BY_STAGE = {
    1: "Just checking in. Let us know if you have any questions.",
    2: "Following up again. We are ready to help when you are.",
    3: "Final follow-up from our side. Reply anytime if you want to continue.",
}


def process_due_followups(now: datetime | None = None) -> int:
    """Send due followups for leads that have not replied."""
    now = now or datetime.now(tz=timezone.utc)
    sent_count = 0

    for lead in crm_api.list_leads():
        if _should_stop_followups(lead):
            continue

        current_stage = int(lead.get("followup_stage") or 0)
        if current_stage >= 3:
            continue

        created_at = lead.get("created_at")
        if not isinstance(created_at, datetime):
            continue
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)

        next_stage = current_stage + 1
        required_minutes = FOLLOWUP_MINUTE_THRESHOLDS[current_stage]
        elapsed_minutes = (now - created_at).total_seconds() / 60
        if elapsed_minutes < required_minutes:
            continue

        user_id = str(lead.get("user_id") or "")
        lead_id = str(lead.get("id") or "")
        followup_text = FOLLOWUP_TEXT_BY_STAGE[next_stage]

        send_message(user_id=user_id, text=followup_text)
        crm_api.add_message(lead_id=lead_id, text=followup_text, sender="agent")
        crm_api.set_followup_stage(lead_id=lead_id, stage=next_stage)
        track_event("followup_sent", lead_id=lead_id, metadata={"stage": next_stage, "user_id": user_id})
        logger.info("Sent followup stage=%s to lead_id=%s user_id=%s", next_stage, lead_id, user_id)
        sent_count += 1

    return sent_count


def _should_stop_followups(lead: dict[str, Any]) -> bool:
    status = str(lead.get("status", "")).upper()
    if status in {"LOST", "CLOSED", "CONVERTED"}:
        return True
    return bool(lead.get("replied_after_last_outbound") or lead.get("followups_cancelled"))

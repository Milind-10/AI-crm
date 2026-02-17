from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def notify_team_customer_message(lead_id: str, user_id: str, text: str) -> None:
    logger.info(
        "Team notification | lead_id=%s user_id=%s event=customer_message text=%s",
        lead_id,
        user_id,
        text,
    )

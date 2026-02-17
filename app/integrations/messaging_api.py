from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def send_message(user_id: str, text: str) -> None:
    logger.info("Messaging send_message called | user_id=%s text=%s", user_id, text)

import logging
from typing import Any

logger = logging.getLogger(__name__)


def log_webhook_payload(channel: str, payload: Any) -> None:
    logger.info("Received %s webhook payload: %s", channel, payload)

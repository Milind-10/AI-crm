from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, TypedDict


class NormalizedMessage(TypedDict):
    platform: str
    user_id: str
    text: str
    timestamp: datetime


def normalize_message(payload: Any, platform: str) -> NormalizedMessage:
    user_id = _first_value(payload, ["user_id", "from", "sender_id", "wa_id", "id"])
    text = _first_value(payload, ["text", "message", "body", "content"])
    raw_timestamp = _first_value(payload, ["timestamp", "time", "created_at", "date"])

    return {
        "platform": platform,
        "user_id": str(user_id) if user_id is not None else "",
        "text": str(text) if text is not None else "",
        "timestamp": _parse_timestamp(raw_timestamp),
    }


def _first_value(payload: Any, keys: list[str]) -> Any:
    if isinstance(payload, dict):
        for key in keys:
            if key in payload and payload[key] is not None:
                return payload[key]
        for value in payload.values():
            found = _first_value(value, keys)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _first_value(item, keys)
            if found is not None:
                return found
    return None


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value

    if isinstance(value, (int, float)):
        if value > 1_000_000_000_000:
            value = value / 1000
        return datetime.fromtimestamp(value, tz=timezone.utc)

    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            if stripped.isdigit():
                numeric = int(stripped)
                if numeric > 1_000_000_000_000:
                    numeric = numeric / 1000
                return datetime.fromtimestamp(numeric, tz=timezone.utc)
            try:
                return datetime.fromisoformat(stripped.replace("Z", "+00:00"))
            except ValueError:
                pass

    return datetime.now(tz=timezone.utc)

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal, TypedDict

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.event import AnalyticsEvent

EventName = Literal["lead_created", "lead_replied", "followup_sent", "lead_converted"]


class AnalyticsEventData(TypedDict):
    event_name: EventName
    lead_id: str
    timestamp: datetime
    metadata: dict[str, Any]


def track_event(
    event_name: EventName,
    lead_id: str,
    metadata: dict[str, Any] | None = None,
) -> AnalyticsEventData:
    event_timestamp = datetime.now(tz=timezone.utc)
    metadata_payload = metadata or {}

    with SessionLocal() as session:
        event = AnalyticsEvent(
            event_name=event_name,
            lead_id=lead_id,
            metadata_json=json.dumps(metadata_payload),
            timestamp=event_timestamp,
        )
        session.add(event)
        session.commit()

    return {
        "event_name": event_name,
        "lead_id": lead_id,
        "timestamp": event_timestamp,
        "metadata": metadata_payload,
    }


def get_metrics() -> dict[str, Any]:
    with SessionLocal() as session:
        rows = (
            session.execute(select(AnalyticsEvent).order_by(AnalyticsEvent.timestamp.desc()))
            .scalars()
            .all()
        )

    events: list[AnalyticsEventData] = []
    for row in rows:
        try:
            metadata = json.loads(row.metadata_json or "{}")
        except json.JSONDecodeError:
            metadata = {}
        events.append(
            {
                "event_name": row.event_name,
                "lead_id": row.lead_id,
                "timestamp": row.timestamp,
                "metadata": metadata,
            }
        )

    counts = Counter(event["event_name"] for event in events)
    return {
        "total_events": len(events),
        "lead_created": counts.get("lead_created", 0),
        "lead_replied": counts.get("lead_replied", 0),
        "followup_sent": counts.get("followup_sent", 0),
        "lead_converted": counts.get("lead_converted", 0),
        "events": events,
    }

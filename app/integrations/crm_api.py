from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.lead import Lead
from app.models.message import Message

logger = logging.getLogger(__name__)


def _lead_to_dict(lead: Lead) -> dict[str, Any]:
    return {
        "id": lead.id,
        "name": lead.name,
        "user_id": lead.user_id,
        "source": lead.source,
        "status": lead.status,
        "followup_stage": lead.followup_stage,
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
        "last_customer_message_at": lead.last_customer_message_at,
        "last_agent_message_at": lead.last_agent_message_at,
        "replied_after_last_outbound": lead.replied_after_last_outbound,
        "followups_cancelled": lead.followups_cancelled,
    }


def find_lead_by_contact(user_id: str, platform: str) -> dict[str, Any] | None:
    logger.info("CRM find_lead_by_contact called | platform=%s user_id=%s", platform, user_id)
    with SessionLocal() as session:
        lead = session.execute(
            select(Lead).where(Lead.user_id == user_id, Lead.source == platform)
        ).scalar_one_or_none()
        if lead is None:
            return None
        return _lead_to_dict(lead)


def create_lead(name: str, user_id: str, source: str) -> dict[str, Any]:
    logger.info("CRM create_lead called | name=%s source=%s user_id=%s", name, source, user_id)
    now = datetime.now(tz=timezone.utc)

    with SessionLocal() as session:
        lead = Lead(
            name=name,
            user_id=user_id,
            source=source,
            status="new",
            followup_stage=0,
            created_at=now,
            updated_at=now,
            replied_after_last_outbound=False,
            followups_cancelled=False,
        )
        session.add(lead)
        session.commit()
        session.refresh(lead)
        return _lead_to_dict(lead)


def add_message(lead_id: str, text: str, sender: str) -> dict[str, Any]:
    logger.info("CRM add_message called | lead_id=%s sender=%s", lead_id, sender)
    now = datetime.now(tz=timezone.utc)

    with SessionLocal() as session:
        lead = session.execute(select(Lead).where(Lead.id == lead_id)).scalar_one_or_none()

        message = Message(
            lead_id=lead_id,
            text=text,
            sender=sender,
            timestamp=now,
        )
        session.add(message)

        if lead is not None:
            lead.updated_at = now
            if sender == "customer":
                lead.last_customer_message_at = now
                if lead.last_agent_message_at is not None:
                    lead.replied_after_last_outbound = True
                lead.followups_cancelled = True
            elif sender in {"agent", "assistant"}:
                lead.last_agent_message_at = now
                lead.replied_after_last_outbound = False

        session.commit()

    return {
        "lead_id": lead_id,
        "text": text,
        "sender": sender,
        "timestamp": now,
    }


def update_lead_status(lead_id: str, status: str) -> dict[str, str]:
    logger.info("CRM update_lead_status called | lead_id=%s status=%s", lead_id, status)
    with SessionLocal() as session:
        lead = session.execute(select(Lead).where(Lead.id == lead_id)).scalar_one_or_none()
        if lead is not None:
            lead.status = status
            lead.updated_at = datetime.now(tz=timezone.utc)
            session.commit()
    return {"lead_id": lead_id, "status": status}


def list_leads() -> list[dict[str, Any]]:
    logger.info("CRM list_leads called")
    with SessionLocal() as session:
        leads = session.execute(select(Lead).order_by(Lead.updated_at.desc())).scalars().all()
        return [_lead_to_dict(lead) for lead in leads]


def set_followup_stage(lead_id: str, stage: int) -> dict[str, Any]:
    logger.info("CRM set_followup_stage called | lead_id=%s stage=%s", lead_id, stage)
    with SessionLocal() as session:
        lead = session.execute(select(Lead).where(Lead.id == lead_id)).scalar_one_or_none()
        if lead is None:
            return {"lead_id": lead_id, "followup_stage": stage}
        lead.followup_stage = stage
        lead.updated_at = datetime.now(tz=timezone.utc)
        session.commit()
    return {"lead_id": lead_id, "followup_stage": stage}


def cancel_pending_followups(lead_id: str) -> dict[str, Any]:
    logger.info("CRM cancel_pending_followups called | lead_id=%s", lead_id)
    with SessionLocal() as session:
        lead = session.execute(select(Lead).where(Lead.id == lead_id)).scalar_one_or_none()
        if lead is None:
            return {"lead_id": lead_id, "followups_cancelled": True}
        lead.followups_cancelled = True
        lead.updated_at = datetime.now(tz=timezone.utc)
        session.commit()
    return {"lead_id": lead_id, "followups_cancelled": True}


def list_messages(lead_id: str | None = None) -> list[dict[str, Any]]:
    logger.info("CRM list_messages called | lead_id=%s", lead_id)
    with SessionLocal() as session:
        query = select(Message)
        if lead_id:
            query = query.where(Message.lead_id == lead_id)
        messages = session.execute(query.order_by(Message.timestamp.asc())).scalars().all()

    return [
        {
            "lead_id": message.lead_id,
            "text": message.text,
            "sender": message.sender,
            "timestamp": message.timestamp,
        }
        for message in messages
    ]

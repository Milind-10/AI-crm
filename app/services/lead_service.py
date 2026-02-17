from __future__ import annotations

import logging
from typing import Any

from app.integrations import crm_api
from app.integrations.messaging_api import send_message
from app.services.ai_service import analyze_message_context, generate_reply
from app.services.analytics_service import track_event
from app.services.message_normalizer import NormalizedMessage
from app.services.notification_service import notify_team_customer_message

logger = logging.getLogger(__name__)
AUTO_CLOSE_KEYWORDS = {
    "no further queries",
    "no more questions",
    "that's all",
    "thats all",
    "resolved",
    "issue resolved",
}


def _build_fallback_reply(user_message: str, context: dict[str, str]) -> str:
    summary = context.get("summary", "").strip()
    urgency = context.get("urgency", "medium")

    if summary:
        return (
            f"Thanks for sharing. I noted this: {summary}. "
            f"Our team will contact you shortly. "
            f"Could you share your preferred time to connect?"
        )
    if urgency == "high":
        return (
            "Thanks for your message. I understand this is urgent. "
            "Our team will contact you shortly. "
            "Could you share the best number and time to reach you?"
        )
    if user_message.strip():
        return (
            "Thanks for your message. Our team will contact you shortly. "
            "Could you share one more detail about what you need?"
        )
    return "Thanks for your message. Our team will contact you shortly."


def _to_llm_history(messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    history: list[dict[str, str]] = []
    for message in messages:
        sender = str(message.get("sender", "customer"))
        role = "assistant" if sender in {"assistant", "agent"} else "user"
        history.append(
            {
                "role": role,
                "content": str(message.get("text", "")),
            }
        )
    return history


async def handle_normalized_message(normalized_message: NormalizedMessage) -> dict[str, Any]:
    """Find or create lead, generate AI reply, then store customer/assistant messages."""
    user_id = normalized_message["user_id"]
    text = normalized_message["text"]
    platform = normalized_message["platform"]

    lead = crm_api.find_lead_by_contact(user_id=user_id, platform=platform)
    if lead is None:
        lead = crm_api.create_lead(
            name=user_id or "Unknown",
            user_id=user_id,
            source=platform,
        )
        logger.info("Created new lead for user_id=%s platform=%s", user_id, platform)
        track_event("lead_created", lead_id=str(lead["id"]), metadata={"platform": platform, "user_id": user_id})

    lead_id = str(lead.get("id") or user_id)
    history = _to_llm_history(crm_api.list_messages(lead_id=lead_id))
    context: dict[str, str] = {
        "intent": "unclear",
        "urgency": "medium",
        "tone": "neutral",
        "summary": text[:120],
    }
    ai_mode = "openai"
    try:
        context = await analyze_message_context(user_message=text, history=history)
    except Exception:
        logger.exception("AI context analysis failed for lead_id=%s", lead_id)

    try:
        ai_reply = await generate_reply(user_message=text, history=history, context=context)
    except Exception:
        logger.exception("AI reply generation failed for lead_id=%s", lead_id)
        ai_reply = _build_fallback_reply(user_message=text, context=context)
        ai_mode = "fallback"

    intent = context.get("intent", "unclear")
    urgency = context.get("urgency", "medium")

    send_message(user_id=user_id, text=ai_reply)
    crm_api.add_message(lead_id=lead_id, text=text, sender="customer")
    crm_api.add_message(lead_id=lead_id, text=ai_reply, sender="assistant")

    normalized_text = text.strip().lower()
    should_auto_close = any(keyword in normalized_text for keyword in AUTO_CLOSE_KEYWORDS)

    if should_auto_close:
        crm_api.update_lead_status(lead_id=lead_id, status="CLOSED")
        crm_api.cancel_pending_followups(lead_id=lead_id)
    elif intent == "not_interested":
        crm_api.update_lead_status(lead_id=lead_id, status="LOST")
        crm_api.cancel_pending_followups(lead_id=lead_id)
    else:
        crm_api.update_lead_status(lead_id=lead_id, status="ACTIVE")
        if intent == "interested":
            crm_api.cancel_pending_followups(lead_id=lead_id)
            notify_team_customer_message(lead_id=lead_id, user_id=user_id, text=text)
        else:
            crm_api.cancel_pending_followups(lead_id=lead_id)
            notify_team_customer_message(lead_id=lead_id, user_id=user_id, text=text)

    track_event(
        "lead_replied",
        lead_id=lead_id,
        metadata={
            "platform": platform,
            "user_id": user_id,
            "intent": intent,
            "urgency": urgency,
            "tone": context.get("tone", "neutral"),
            "ai_mode": ai_mode,
        },
    )

    return crm_api.find_lead_by_contact(user_id=user_id, platform=platform) or lead

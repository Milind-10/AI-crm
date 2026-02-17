from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from app.core.config import settings

_async_openai_client: AsyncOpenAI | None = None


MOCK_INTENT_KEYWORDS = {
    "not_interested": ["not interested", "stop", "don't contact", "do not contact", "leave me"],
    "question": ["?", "how", "what", "when", "where", "can you", "could you"],
    "spam": ["free money", "crypto", "win now", "click here", "loan approved"],
    "interested": ["interested", "buy", "price", "demo", "quote", "need help", "plan"],
}


def _is_mock_mode() -> bool:
    return settings.ai_mode != "openai"


def _mock_intent(message: str) -> str:
    text = message.lower()
    for intent, keys in MOCK_INTENT_KEYWORDS.items():
        if any(k in text for k in keys):
            return intent
    return "unclear"


def _mock_urgency(message: str) -> str:
    text = message.lower()
    if any(k in text for k in ["urgent", "asap", "immediately", "right now", "today"]):
        return "high"
    if any(k in text for k in ["soon", "tomorrow", "this week"]):
        return "medium"
    return "low"


def _mock_tone(message: str) -> str:
    text = message.lower()
    if any(k in text for k in ["thanks", "great", "good", "awesome"]):
        return "positive"
    if any(k in text for k in ["angry", "bad", "worst", "upset", "frustrated"]):
        return "negative"
    return "neutral"


def get_async_openai_client() -> AsyncOpenAI:
    global _async_openai_client

    if _async_openai_client is None:
        api_key = settings.openai_api_key
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set in environment.")
        _async_openai_client = AsyncOpenAI(api_key=api_key)

    return _async_openai_client


async def close_async_openai_client() -> None:
    global _async_openai_client
    if _async_openai_client is not None:
        await _async_openai_client.close()
        _async_openai_client = None


async def test_llm() -> str:
    if _is_mock_mode():
        return "READY"

    client = get_async_openai_client()
    response = await client.responses.create(
        model="gpt-4.1-mini",
        input="Reply with the word READY",
    )
    return response.output_text.strip()


async def generate_reply(
    user_message: str,
    history: list[dict],
    context: dict[str, str] | None = None,
) -> str:
    if _is_mock_mode():
        intent = (context or {}).get("intent", "unclear")
        urgency = (context or {}).get("urgency", "medium")
        if intent == "not_interested":
            return "Understood. We will stop follow-ups. If you change your mind, just message us."
        if intent == "question":
            return "Happy to help. Could you share which product or service you want to decide on?"
        if urgency == "high":
            return "Thanks for the details. We can prioritize this. What is the best number and time to call you today?"
        return "Thanks for reaching out. Could you share what outcome you want so we can guide you better?"

    client = get_async_openai_client()
    recent_history = history[-10:]
    input_messages = []
    for message in recent_history:
        role = str(message.get("role", "user"))
        content = str(message.get("content", ""))
        input_messages.append({"role": role, "content": content})
    input_messages.append({"role": "user", "content": user_message})

    context_line = ""
    if context:
        context_line = (
            f" Context: intent={context.get('intent','unclear')},"
            f" urgency={context.get('urgency','medium')},"
            f" tone={context.get('tone','neutral')},"
            f" summary={context.get('summary','')}."
        )

    response = await client.responses.create(
        model="gpt-4.1-mini",
        temperature=0.4,
        instructions=(
            "You are a helpful sales assistant. "
            "Keep replies short and natural. "
            "Ask a follow-up question when possible. "
            "Do not include emojis."
            + context_line
        ),
        input=input_messages,
    )
    return response.output_text.strip()


async def analyze_message_context(user_message: str, history: list[dict[str, Any]]) -> dict[str, str]:
    if _is_mock_mode():
        return {
            "intent": _mock_intent(user_message),
            "urgency": _mock_urgency(user_message),
            "tone": _mock_tone(user_message),
            "summary": user_message[:120],
        }

    client = get_async_openai_client()
    recent_history = history[-10:]
    payload = {
        "history": recent_history,
        "message": user_message,
    }
    response = await client.responses.create(
        model="gpt-4.1-mini",
        temperature=0.0,
        instructions=(
            "Analyze the customer message and conversation context. "
            "Return strict JSON only with keys: "
            "intent (interested|not_interested|question|spam|unclear), "
            "urgency (low|medium|high), "
            "tone (positive|neutral|negative), "
            "summary (short plain text)."
        ),
        input=json.dumps(payload),
    )
    text = response.output_text.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {
            "intent": "unclear",
            "urgency": "medium",
            "tone": "neutral",
            "summary": user_message[:120],
        }

    intent = str(parsed.get("intent", "unclear")).lower()
    urgency = str(parsed.get("urgency", "medium")).lower()
    tone = str(parsed.get("tone", "neutral")).lower()
    summary = str(parsed.get("summary", user_message[:120]))

    if intent not in {"interested", "not_interested", "question", "spam", "unclear"}:
        intent = "unclear"
    if urgency not in {"low", "medium", "high"}:
        urgency = "medium"
    if tone not in {"positive", "neutral", "negative"}:
        tone = "neutral"

    return {
        "intent": intent,
        "urgency": urgency,
        "tone": tone,
        "summary": summary,
    }


async def classify_lead_intent(message: str) -> str:
    if _is_mock_mode():
        return _mock_intent(message)

    client = get_async_openai_client()
    response = await client.responses.create(
        model="gpt-4.1-mini",
        temperature=0.0,
        instructions=(
            "Classify the user message intent. "
            "Return exactly one label and nothing else: "
            "interested, not_interested, question, spam, unclear."
        ),
        input=message,
    )
    label = response.output_text.strip().lower()
    allowed = {"interested", "not_interested", "question", "spam", "unclear"}
    if label not in allowed:
        return "unclear"
    return label

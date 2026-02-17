from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query

from app.core.config import settings
from app.services.lead_service import handle_normalized_message
from app.services.message_normalizer import normalize_message
from app.services.webhook_service import log_webhook_payload

router = APIRouter()


# Verification endpoint (Meta uses this)
@router.get("/instagram")
async def instagram_webhook_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.meta_verify_token:
        return int(hub_challenge)

    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/instagram", status_code=200)
async def instagram_webhook(payload: Any = Body(...)) -> dict[str, str]:
    log_webhook_payload(channel="instagram", payload=payload)
    normalized_message = normalize_message(payload=payload, platform="instagram")
    print(f"Normalized message: {normalized_message}")
    lead = await handle_normalized_message(normalized_message)
    print(f"Lead result: {lead}")
    return {"status": "ok"}


from fastapi import APIRouter

from app.api.webhooks.instagram import router as instagram_router
from app.api.webhooks.whatsapp import router as whatsapp_router

router = APIRouter(prefix="/webhook", tags=["webhooks"])
router.include_router(whatsapp_router)
router.include_router(instagram_router)

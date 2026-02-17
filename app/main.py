from __future__ import annotations

import asyncio
import os
from contextlib import suppress
from app.core.database import Base, engine
from dotenv import load_dotenv
from fastapi import FastAPI

# Load environment variables before importing app modules that read settings.
load_dotenv()

from app.api.dashboard import router as dashboard_router
from app.api.webhooks.router import router as webhook_router
from app.core.logging import setup_logging
from app.models.event import AnalyticsEvent  # noqa: F401
from app.models.lead import Lead  # noqa: F401
from app.models.message import Message  # noqa: F401
from app.workers.schedulers.followup_scheduler import run_followup_scheduler

setup_logging()

app = FastAPI(title=os.getenv("APP_NAME", "crm-ai-agent"))
app.include_router(webhook_router)
app.include_router(dashboard_router)


@app.on_event("startup")
async def startup_event() -> None:
    # 1️⃣ Create database tables
    try:
        Base.metadata.create_all(bind=engine)
        print("Database connected & tables ready")
    except Exception as e:
        print("Database connection failed:", e)

    # 2️⃣ Start scheduler (existing logic)
    app.state.followup_scheduler_task = asyncio.create_task(
        run_followup_scheduler(interval_seconds=60)
    )



@app.on_event("shutdown")
async def shutdown_event() -> None:
    task = getattr(app.state, "followup_scheduler_task", None)
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

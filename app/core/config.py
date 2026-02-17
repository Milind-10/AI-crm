from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

# Always load .env from project root (important for uvicorn reload)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    # tokens
    meta_verify_token: str = os.getenv("META_VERIFY_TOKEN", "antigravity_verify_token")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    ai_mode: str = os.getenv("AI_MODE", "mock").lower()

    # database
    DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT: int = int(os.getenv("DB_PORT", 3306))
    DB_USER: str = os.getenv("DB_USER", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    DB_NAME: str = os.getenv("DB_NAME", "crm_agent")
    followup_intervals_minutes_csv: str = os.getenv("FOLLOWUP_INTERVALS_MINUTES", "1,3,7")


settings = Settings()

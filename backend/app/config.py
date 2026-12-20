"""Application settings, read once from environment variables or backend/.env."""

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"
LOCAL_TZ = ZoneInfo("Asia/Kolkata")


class Settings(BaseSettings):
    # env_ignore_empty: "GROQ_MODEL=" in .env means "use the default", not "".
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    # SecretStr keeps these out of logs and reprs.
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str | None = None  # only used to point tests at a stub server
    admin_token: SecretStr | None = None
    database_url: str = "sqlite:///./messmate.db"
    cors_origins: str = "http://localhost:5173"

    # Fill in demo data at every start. Useful for a public demo, because a free host
    # restarts often and the menu must exist for today. Never overwrites a saved menu.
    seed_demo_data: bool = False

    llm_timeout_seconds: float = 15
    max_request_bytes: int = 64 * 1024
    max_history_turns: int = 10
    draft_ttl_minutes: int = 15
    chat_requests_per_minute: int = 30  # per address; a hostel may share one

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_configured(self) -> bool:
        return self.groq_api_key is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()


def local_today() -> date:
    """Today's date in the hostel (Asia/Kolkata), whatever the server's clock zone."""
    return datetime.now(LOCAL_TZ).date()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def days_from_today(days: int) -> date:
    return local_today() + timedelta(days=days)

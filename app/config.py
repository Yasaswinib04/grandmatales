from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Vaani
    VAANI_API_KEY: str = ""
    AGENT_ID_TELUGU: str = ""
    AGENT_ID_ENGLISH: str = ""

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # Sessions & limits
    SESSION_SECRET: str = "dev-only-change-me"
    SESSION_TTL_SECONDS: int = 240
    FREE_SESSIONS_PER_USER: int = 2
    MAX_DAILY_CREDIT_INR: float = 500.0

    # Admin
    ADMIN_PASSWORD: str = "change-me"

    # How Nannamma's live session is shown. "iframe" keeps her inside our
    # lamp screen; "tab" opens the Vaani window separately (fallback if the
    # embed refuses to load inside an iframe). Swappable via env, no deploy.
    EMBED_MODE: str = "iframe"

    # App / deploy
    ENV: str = "dev"  # "dev" or "prod"
    BASE_URL: str = "http://localhost:8000"  # used to build OAuth redirect URIs on Render
    DB_PATH: str = "./data/grannytales.sqlite"
    LOG_PATH: str = "./logs/app.log"

    # Cost model
    COST_INR_PER_MINUTE: float = 7.5

    @property
    def is_prod(self) -> bool:
        return self.ENV.lower() == "prod"

    @property
    def est_cost_per_session_inr(self) -> float:
        return (self.SESSION_TTL_SECONDS / 60.0) * self.COST_INR_PER_MINUTE

    @property
    def has_telugu(self) -> bool:
        return bool(self.AGENT_ID_TELUGU.strip())

    @property
    def has_english(self) -> bool:
        return bool(self.AGENT_ID_ENGLISH.strip())

    @property
    def available_languages(self) -> list[str]:
        langs = []
        if self.has_telugu:
            langs.append("te")
        if self.has_english:
            langs.append("en")
        return langs


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    Path(s.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    Path(s.LOG_PATH).parent.mkdir(parents=True, exist_ok=True)
    return s

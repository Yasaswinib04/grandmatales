from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Vaani
    VAANI_API_KEY: str = ""
    VAANI_BASE_URL: str = "https://api.vaanivoice.ai"
    VAANI_TIMEOUT: float = 30.0
    AGENT_ID_TELUGU: str = ""
    AGENT_ID_ENGLISH: str = ""
    # Grandmothers are never in a rush. 0.6–1.4 per Vaani; slightly under 1.
    VOICE_SPEED: float = 0.95

    # Optional. If the agent is set to close on a fixed phrase, naming it here
    # ends the story the moment she says it. Left empty, the story simply ends
    # when she stops talking — which lets each tale run its own natural length
    # instead of being padded or cut to fit a script.
    END_CALL_PHRASE: str = ""

    # How long her silence means "the story is over". Long enough to cover a
    # dramatic pause before the last line, short enough that nobody is billed
    # for a room where nothing is happening.
    STORY_QUIET_SECONDS: int = 12

    # A bedtime story is told, not discussed. With this off the browser never
    # opens the microphone: no permission prompt, and no chance of the room's
    # own noise being transcribed and answered as if the child had spoken.
    # Turn it on only if the agent's prompt is rewritten for back-and-forth.
    CHILD_CAN_SPEAK: bool = False

    # Fallback for an agent that won't start talking until it sees an inbound
    # audio track. Publishes a track carrying digital silence: the agent gets
    # its participant, hears nothing, and the browser still never asks for a
    # microphone. Ignored when CHILD_CAN_SPEAK is on.
    PUBLISH_SILENT_TRACK: bool = False

    # Per-call overrides are deep-merged over the agent's saved config. If a
    # partial section ever replaced rather than merged, the agent would lose
    # its persona and answer as a default assistant. Set false to send none
    # of them and prove whether they are the cause.
    SEND_MODIFY_AGENT: bool = True

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # Sessions & limits
    SESSION_SECRET: str = "dev-only-change-me"
    SESSION_TTL_SECONDS: int = 240
    FREE_SESSIONS_PER_USER: int = 1
    MAX_DAILY_CREDIT_INR: float = 500.0

    # Accounts that never run out of stories — your own, for testing on a real
    # phone against the real deployment. Comma-separated, case-insensitive.
    # These still count towards the daily spend cap, so a stuck test loop can
    # still only cost you MAX_DAILY_CREDIT_INR.
    UNLIMITED_EMAILS: str = ""

    # UPI payments. No gateway: the buyer pays this VPA, then reports the
    # transaction id, and the admin approves it after seeing the money land.
    # Leave UPI_VPA empty and /buy shows "not open yet" instead of a QR.
    UPI_VPA: str = ""
    UPI_PAYEE_NAME: str = "Granny Tales"
    STORY_PRICE_INR: int = 10

    # Admin
    ADMIN_PASSWORD: str = "change-me"

    # App / deploy
    ENV: str = "dev"  # "dev" or "prod"
    BASE_URL: str = "http://localhost:8000"  # used to build OAuth redirect URIs on Render
    DB_PATH: str = "./data/grannytales.sqlite"
    LOG_PATH: str = "./logs/app.log"

    # Cost model
    COST_INR_PER_MINUTE: float = 7.5

    @property
    def payments_open(self) -> bool:
        return bool(self.UPI_VPA.strip())

    @property
    def is_prod(self) -> bool:
        return self.ENV.lower() == "prod"

    @property
    def unlimited_emails(self) -> set[str]:
        return {e.strip().lower() for e in self.UNLIMITED_EMAILS.split(",") if e.strip()}

    def is_unlimited(self, email: str | None) -> bool:
        return bool(email) and email.strip().lower() in self.unlimited_emails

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

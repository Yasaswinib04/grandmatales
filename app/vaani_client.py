from dataclasses import dataclass
from typing import Optional

from vaani_sdk import VaaniClient
from vaani_sdk.exceptions import InsufficientBalanceError, VaaniError  # type: ignore

from .config import get_settings
from .util import get_logger

log = get_logger()


@dataclass
class CreatedSession:
    session_url: str
    session_token: Optional[str]


class OutOfCreditError(Exception):
    """Raised when Vaani reports insufficient balance."""


class VaaniFailure(Exception):
    """Any other Vaani-side failure — user-facing generic error."""


_client: Optional[VaaniClient] = None


def _get_client() -> VaaniClient:
    global _client
    if _client is None:
        s = get_settings()
        _client = VaaniClient(api_key=s.VAANI_API_KEY)
    return _client


def create_session(
    agent_id: str,
    child_name: str,
    language: str,
    story_id: str | None = None,
    story_title: str | None = None,
) -> CreatedSession:
    s = get_settings()
    metadata = {"child_name": child_name, "language": language}
    # The app picks tonight's tale so the reveal card can name it.
    # The agent's prompt must read these keys and tell that story.
    if story_id:
        metadata["story_id"] = story_id
    if story_title:
        metadata["story_title"] = story_title
    try:
        resp = _get_client().sessions.create(
            agent_id=agent_id,
            session_ttl=s.SESSION_TTL_SECONDS,
            metadata=metadata,
        )
    except InsufficientBalanceError as e:
        log.warning("vaani insufficient balance: %s", e)
        raise OutOfCreditError(str(e)) from e
    except VaaniError as e:
        log.exception("vaani error creating session (status=%s): %s", getattr(e, "status_code", "?"), e)
        raise VaaniFailure(str(e)) from e
    except Exception as e:
        log.exception("unexpected error creating vaani session: %s", e)
        raise VaaniFailure(str(e)) from e

    session_url = _extract(resp, "session_url")
    session_token = _extract(resp, "session_token", required=False)
    if not session_url:
        log.error("vaani response missing session_url: %r", resp)
        raise VaaniFailure("session_url missing in Vaani response")
    return CreatedSession(session_url=session_url, session_token=session_token)


def _extract(resp, key: str, required: bool = True) -> Optional[str]:
    val = None
    if hasattr(resp, key):
        val = getattr(resp, key)
    elif isinstance(resp, dict):
        val = resp.get(key)
    if required and not val:
        return None
    return val

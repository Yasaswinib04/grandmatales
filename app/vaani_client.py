"""Vaani's REST API, called directly — no SDK.

One endpoint does the work: POST /api/trigger-call/ with medium="webrtc".
It dispatches the agent into a LiveKit room and hands back the credentials the
browser needs to join:

    token           short-lived participant JWT (safe to give the browser)
    connection_url  the LiveKit server, wss://rtc.vaanivoice.ai
    room_name       the room the agent was dispatched to
    live_captions_url  websocket of live events — transcripts, call_ended

The API key authenticates *us*, never the browser: it stays on the server and
only the room-scoped token is sent down. Per-session behaviour (the greeting,
the language, how long she may talk) rides along in `modify_agent`, which is
deep-merged over the agent's saved config for this call only.
"""

from dataclasses import dataclass
from typing import Any, Optional

import httpx

from .config import get_settings
from .util import get_logger

log = get_logger()

_TRIGGER_PATH = "/api/trigger-call/"


@dataclass
class CreatedSession:
    """Everything the browser needs to join, plus what we log against."""

    token: str
    connection_url: str
    room_name: str
    live_captions_url: Optional[str]
    agent_name: Optional[str]


class OutOfCreditError(Exception):
    """Vaani reports insufficient balance — a billing problem, not a bug."""


class VaaniFailure(Exception):
    """Any other Vaani-side failure — shown to the user as a generic wobble."""


def _headers() -> dict[str, str]:
    return {
        "X-API-Key": get_settings().VAANI_API_KEY,
        "Content-Type": "application/json",
    }


def _greeting(child_name: str, language: str) -> str:
    """The first thing she says. Set per session so the child hears their own
    name immediately, rather than hoping the agent's prompt reaches for it."""
    if language == "te":
        if child_name and child_name != "మిత్రమా":
            return f"{child_name}, వచ్చావా కన్నా! కూర్చో, ఈ రాత్రికి ఒక కథ చెప్తాను."
        return "వచ్చావా కన్నా! కూర్చో, ఈ రాత్రికి ఒక కథ చెప్తాను."
    if child_name and child_name != "friend":
        return f"There you are, {child_name}. Sit close — I have a story for tonight."
    return "There you are, my dear. Sit close — I have a story for tonight."


def _modify_agent(
    child_name: str,
    language: str,
    story_id: Optional[str],
    story_title: Optional[str],
    story_synopsis: Optional[str],
    ttl_seconds: int,
) -> dict[str, Any]:
    """Per-session overrides, deep-merged over the agent's saved config.

    `persona.metadata` are the template variables the agent's prompt refers to
    as {{child_name}} / {{story_title}} — that binding is configured on Vaani's
    side, so the prompt there must actually use them.

    The call-duration cap belongs here rather than in our timer alone: the
    server should be the one that ends the call, so she can be told to finish
    before it does.
    """
    meta: dict[str, str] = {
        "child_name": child_name,
        "language": language,
        # The prompt addresses her as {{grandma_name}} — without it she is
        # introduced by an empty string.
        "grandma_name": "Nannamma",
    }
    if story_id:
        meta["story_id"] = story_id
    if story_title:
        meta["story_title"] = story_title
    # The tale itself travels with the call. The agent prompt then only has to
    # say "tell {{story_title}}, whose plot is {{story_synopsis}}" instead of
    # carrying all five stories — which is what made it hit its length limit
    # and get cut off mid-sentence.
    if story_synopsis:
        meta["story_synopsis"] = story_synopsis

    return {
        "persona": {"metadata": meta},
        "experience": {
            "settings": {
                # Minutes, per Vaani's docs. Round up so the server cap never
                # lands before our own countdown does.
                "call_settings": {"max_call_duration": max(1, -(-ttl_seconds // 60))},
                # A child going quiet is the story working, not a dead call —
                # and with no microphone the child is silent throughout, so
                # any idle hang-up would end every story early.
                "idle_conversation_settings": {
                    "idle_call_hangup_timeout": max(60, ttl_seconds),
                    "end_conversation_on_idle": False,
                    "pulse_check": False,
                },
            }
        },
    }


def create_session(
    agent_id: str,
    child_name: str,
    language: str,
    story_id: str | None = None,
    story_title: str | None = None,
    story_synopsis: str | None = None,
) -> CreatedSession:
    s = get_settings()
    payload: dict[str, Any] = {
        "agent_id": agent_id,
        "medium": "webrtc",
        "metadata": {"child_name": child_name, "language": language},
        "primary_language": language,
        "secondary_language": "en",
        "welcome_message": _greeting(child_name, language),
        # Nothing should cut her off when no one is meant to be talking back.
        "welcome_interruptible": s.CHILD_CAN_SPEAK,
        "voice_speed": s.VOICE_SPEED,
    }
    if s.SEND_MODIFY_AGENT:
        payload["modify_agent"] = _modify_agent(
            child_name, language, story_id, story_title, story_synopsis, s.SESSION_TTL_SECONDS
        )

    # Which agent, and what we asked of it. The answer to "why is she a
    # customer service bot" is almost always one of these two lines.
    log.info(
        "vaani dispatch: agent_id=%s lang=%s greeting=%r modify_agent=%s",
        agent_id,
        language,
        payload["welcome_message"][:40],
        "yes" if s.SEND_MODIFY_AGENT else "no",
    )

    url = s.VAANI_BASE_URL.rstrip("/") + _TRIGGER_PATH
    try:
        resp = httpx.post(url, headers=_headers(), json=payload, timeout=s.VAANI_TIMEOUT)
    except httpx.RequestError as e:
        log.exception("vaani unreachable: %s", e)
        raise VaaniFailure(f"could not reach Vaani: {e}") from e

    if resp.status_code == 402:
        log.warning("vaani insufficient balance: %s", _detail(resp))
        raise OutOfCreditError(_detail(resp))
    if resp.status_code >= 400:
        log.error("vaani %s from %s: %s", resp.status_code, _TRIGGER_PATH, _detail(resp))
        raise VaaniFailure(f"Vaani returned {resp.status_code}: {_detail(resp)}")

    try:
        data = resp.json()
    except ValueError as e:
        log.error("vaani returned non-JSON (%s): %r", resp.status_code, resp.text[:300])
        raise VaaniFailure("Vaani returned a non-JSON response") from e

    token = data.get("token")
    connection_url = data.get("connection_url")
    room_name = data.get("room_name")
    if not (token and connection_url and room_name):
        # Never log `data` wholesale — it carries the participant JWT.
        log.error("vaani webrtc response missing fields; keys=%s", sorted(data.keys()))
        raise VaaniFailure("Vaani response missing token/connection_url/room_name")

    # agent_name is Vaani telling us which agent it actually dispatched. If
    # this is not the Nannamma agent, nothing else is worth debugging.
    log.info(
        "vaani webrtc session: room=%s dispatched_agent=%s server=%s captions=%s",
        room_name,
        data.get("agent_name"),
        connection_url,
        "yes" if data.get("live_captions_url") else "no",
    )
    return CreatedSession(
        token=token,
        connection_url=connection_url,
        room_name=room_name,
        live_captions_url=data.get("live_captions_url"),
        agent_name=data.get("agent_name"),
    )


def _detail(resp: httpx.Response) -> str:
    """Best-effort human-readable error out of a Vaani error response."""
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:300]
    if isinstance(body, dict):
        for key in ("detail", "message", "error"):
            val = body.get(key)
            if isinstance(val, str) and val:
                return val
            if val:  # 422 returns a list of validation errors
                return str(val)[:300]
    return str(body)[:300]

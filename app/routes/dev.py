"""Dev-only routes for looking at screens without OAuth or a paid session.

Mounted only when ENV != "prod" (see main.py), and every handler re-checks —
two independent gates, because a story screen that anyone could summon in
production would hand out free sessions.
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..catalog import STORIES, get_story
from ..config import get_settings
from ..db import upsert_user
from ..main_deps import templates

router = APIRouter(prefix="/dev")


def _guard() -> None:
    if get_settings().is_prod:
        raise HTTPException(status_code=404)


@router.get("/login")
async def dev_login(request: Request):
    """Sign in as a fake local user, so the real flow can be walked through."""
    _guard()
    sub = "dev-local-user"
    upsert_user(google_sub=sub, email="dev@localhost", name="Dev")
    request.session["google_sub"] = sub
    request.session["email"] = "dev@localhost"
    request.session["name"] = "Dev"
    return RedirectResponse("/", status_code=302)


@router.get("/story", response_class=HTMLResponse)
async def dev_story(request: Request, story_id: str = "", secs: int = 0):
    """Render the story screen with a stubbed session — no Vaani call, no cost.

    ?story_id= picks a tale (default: the first). ?secs= overrides the TTL so
    the goodnight transition can be watched without waiting out a real one.
    """
    _guard()
    s = get_settings()
    story = get_story(story_id) or STORIES[0]
    ttl = secs or s.SESSION_TTL_SECONDS
    return templates.TemplateResponse(
        "story_ready.html",
        {
            "request": request,
            "user": {"google_sub": "dev", "email": "dev@localhost", "name": "Dev"},
            # No credentials: app.js finds no token and shows the "she's dozed
            # off" state, so the layout is testable without a paid session.
            "lk_token": "",
            "lk_url": "",
            "room_name": "dev-room",
            "captions_url": "",
            "session_id": 0,
            "child_name": "Ira",
            "language": "te",
            "sessions_remaining": 1,
            "ttl_minutes": max(1, round(ttl / 60)),
            "ttl_seconds": ttl,
            "story": story,
            "child_can_speak": s.CHILD_CAN_SPEAK,
            "silent_track": s.PUBLISH_SILENT_TRACK,
            "end_phrase": s.END_CALL_PHRASE,
            "quiet_seconds": s.STORY_QUIET_SECONDS,
            "hide_nav": True,
        },
    )

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ..auth import current_user
from ..catalog import get_story
from ..config import get_settings
from ..db import get_user, sessions_remaining, stories_heard
from ..main_deps import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    user = current_user(request)
    s = get_settings()
    if not user:
        return templates.TemplateResponse(
            "landing.html",
            {"request": request, "user": None, "has_telugu": s.has_telugu, "has_english": s.has_english},
        )
    row = get_user(user["google_sub"])
    remaining = sessions_remaining(row)
    return templates.TemplateResponse(
        "setup.html",
        {
            "request": request,
            "user": user,
            "sessions_remaining": remaining,
            "free_total": s.FREE_SESSIONS_PER_USER,
            "has_telugu": s.has_telugu,
            "has_english": s.has_english,
            "heard_count": len(stories_heard(user["google_sub"])),
        },
    )


@router.get("/shelf", response_class=HTMLResponse)
async def shelf(request: Request):
    """The tales she has told this child, kept — plus the note she left."""
    user = current_user(request)
    if not user:
        return HTMLResponse('<meta http-equiv="refresh" content="0; url=/">', status_code=401)

    heard = stories_heard(user["google_sub"])
    told = [s for s in (get_story(sid) for sid in heard) if s]
    row = get_user(user["google_sub"])

    return templates.TemplateResponse(
        "shelf.html",
        {
            "request": request,
            "user": user,
            "told": told,
            "last_story": told[-1] if told else None,
            "sessions_remaining": sessions_remaining(row),
        },
    )

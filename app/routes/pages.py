from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ..auth import current_user
from ..config import get_settings
from ..db import get_user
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
    sessions_used = row["sessions_used"] if row else 0
    remaining = max(0, s.FREE_SESSIONS_PER_USER - sessions_used)
    return templates.TemplateResponse(
        "setup.html",
        {
            "request": request,
            "user": user,
            "sessions_remaining": remaining,
            "free_total": s.FREE_SESSIONS_PER_USER,
            "has_telugu": s.has_telugu,
            "has_english": s.has_english,
        },
    )

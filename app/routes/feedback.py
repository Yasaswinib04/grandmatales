from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..auth import current_user
from ..config import get_settings
from ..db import get_user, insert_feedback, insert_waitlist, waitlist_position
from ..main_deps import templates
from ..util import get_logger

router = APIRouter()
log = get_logger()


@router.get("/waitlist", response_class=HTMLResponse)
async def waitlist_page(request: Request):
    """The full waitlist page, so every 'join the list' path collects the
    willingness-to-pay answers rather than an email on its own."""
    user = current_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse(
        "waitlist.html", {"request": request, "user": user, "email": user["email"]}
    )


@router.post("/feedback", response_class=HTMLResponse)
async def submit_feedback(
    request: Request,
    session_id: Optional[int] = Form(None),
    rating: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    would_pay_49: Optional[str] = Form(None),
    wants_own_voice: Optional[str] = Form(None),
    contact: Optional[str] = Form(None),
    whatsapp_ok: Optional[str] = Form(None),
):
    user = current_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=302)

    insert_feedback(
        google_sub=user["google_sub"],
        session_id=session_id,
        rating=rating,
        notes=(notes or "").strip() or None,
        would_pay_49=would_pay_49,
        wants_own_voice=wants_own_voice,
        contact=(contact or "").strip() or None,
        whatsapp_ok=bool(whatsapp_ok),
    )
    log.info("feedback saved user=%s session_id=%s rating=%s", user["google_sub"], session_id, rating)

    s = get_settings()
    row = get_user(user["google_sub"])
    remaining = max(0, s.FREE_SESSIONS_PER_USER - (row["sessions_used"] if row else 0))
    return templates.TemplateResponse(
        "thanks.html",
        {"request": request, "user": user, "sessions_remaining": remaining, "free_total": s.FREE_SESSIONS_PER_USER},
    )


@router.post("/waitlist", response_class=HTMLResponse)
async def submit_waitlist(
    request: Request,
    email: str = Form(...),
    would_pay_49: Optional[str] = Form(None),
    wants_own_voice: Optional[str] = Form(None),
    whatsapp: Optional[str] = Form(None),
):
    user = current_user(request)
    google_sub = user["google_sub"] if user else None
    insert_waitlist(
        google_sub=google_sub,
        email=email.strip(),
        would_pay_49=would_pay_49,
        wants_own_voice=wants_own_voice,
        whatsapp=(whatsapp or "").strip() or None,
    )
    log.info("waitlist joined email=%s google_sub=%s", email, google_sub)
    position = waitlist_position(email.strip())
    s = get_settings()
    share_plain = (
        "My mother tells Akbar–Birbal stories to my kids in Telugu, in her own "
        f"voice. Meet Nannamma: {s.BASE_URL.rstrip('/')}/"
    )
    return templates.TemplateResponse(
        "waitlist_thanks.html",
        {
            "request": request,
            "user": user,
            "email": email,
            "queue_position": position or None,
            "queue_suffix": _ordinal_suffix(position),
            "share_plain": share_plain,
            "share_text": quote(share_plain),
        },
    )


def _ordinal_suffix(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")

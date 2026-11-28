import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ..config import get_settings
from ..db import (
    admin_stats,
    decide_payment,
    grant_sessions,
    pending_payments,
    recent_users,
    sessions_remaining,
)
from ..main_deps import templates
from ..util import choose_agent_id, get_logger
from ..vaani_client import create_session

router = APIRouter()
_security = HTTPBasic()


def _auth(creds: HTTPBasicCredentials = Depends(_security)) -> str:
    s = get_settings()
    ok_user = secrets.compare_digest(creds.username, "admin")
    ok_pass = secrets.compare_digest(creds.password, s.ADMIN_PASSWORD)
    if not (ok_user and ok_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authorized",
            headers={"WWW-Authenticate": "Basic"},
        )
    return creds.username


@router.get("/admin/stats", response_class=HTMLResponse)
async def stats(request: Request, _: str = Depends(_auth), granted: str = "", missing: str = ""):
    data = admin_stats()
    users = [
        {
            "email": r["email"],
            "name": r["name"],
            "used": r["sessions_used"],
            "remaining": sessions_remaining(r),
            "created_at": r["created_at"],
        }
        for r in recent_users()
    ]
    return templates.TemplateResponse(
        "admin_stats.html",
        {
            "request": request,
            "users": users,
            "granted": granted,
            "missing": missing,
            "payments": pending_payments(),
            **data,
        },
    )


@router.get("/admin/audio-check", response_class=HTMLResponse)
async def audio_check(request: Request, _: str = Depends(_auth)):
    """Run the real audio path and narrate every step.

    Costs one live session, which is the point: it exercises exactly what the
    story screen does, so the first failing line is the actual fault rather
    than a guess. Behind admin auth because it spends money.
    """
    s = get_settings()
    agent_id = choose_agent_id("te") or choose_agent_id("en")
    ctx = {"request": request, "user": None, "silent_track": s.PUBLISH_SILENT_TRACK}
    if not agent_id:
        return templates.TemplateResponse(
            "audio_check.html", {**ctx, "lk_token": "", "lk_url": "", "captions_url": ""}
        )
    try:
        created = create_session(
            agent_id=agent_id, child_name="Ira", language="te",
            story_id="thiefs-stick", story_title="The Thief's Walking Stick",
            story_synopsis=None,
        )
    except Exception as e:  # noqa: BLE001 — the page reports whatever went wrong
        get_logger().exception("audio-check could not create a session: %s", e)
        return templates.TemplateResponse(
            "audio_check.html", {**ctx, "lk_token": "", "lk_url": "", "captions_url": ""}
        )
    return templates.TemplateResponse(
        "audio_check.html",
        {
            **ctx,
            "lk_token": created.token,
            "lk_url": created.connection_url,
            "captions_url": created.live_captions_url or "",
        },
    )


@router.post("/admin/grant")
async def grant(
    request: Request,
    _: str = Depends(_auth),
    email: str = Form(...),
    count: int = Form(...),
):
    """Give an account more stories — a paid pack, or an apology.

    The account must already exist: credits attach to a Google sign-in, so the
    person has to have signed in at least once before they can be topped up.
    """
    count = max(1, min(count, 100))
    who = grant_sessions(email, count)
    get_logger().info("admin grant email=%r count=%s found=%s", email, count, bool(who))
    if who:
        return RedirectResponse(f"/admin/stats?granted={who}", status_code=303)
    return RedirectResponse(f"/admin/stats?missing={email.strip()}", status_code=303)


@router.post("/admin/payment/{payment_id}")
async def decide(payment_id: int, _: str = Depends(_auth), action: str = Form(...)):
    """Approve a UPI payment once you have seen the money in the bank app, or
    reject it. Approving credits the stories; it can only happen once."""
    approve = action == "approve"
    who = decide_payment(payment_id, approve)
    get_logger().info("admin payment id=%s action=%s found=%s", payment_id, action, bool(who))
    if who and approve:
        return RedirectResponse(f"/admin/stats?granted={who}", status_code=303)
    return RedirectResponse("/admin/stats", status_code=303)

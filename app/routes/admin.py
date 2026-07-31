import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ..config import get_settings
from ..db import admin_stats, grant_sessions, recent_users, sessions_remaining
from ..main_deps import templates
from ..util import get_logger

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
        {"request": request, "users": users, "granted": granted, "missing": missing, **data},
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

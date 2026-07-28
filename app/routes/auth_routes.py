from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException

from ..auth import get_oauth
from ..db import upsert_user
from ..util import get_logger

router = APIRouter()
log = get_logger()


@router.get("/auth/google")
async def login(request: Request):
    oauth = get_oauth()
    redirect_uri = request.url_for("auth_callback")
    # url_for returns an http URL if the app doesn't know it's behind a proxy;
    # ProxyHeadersMiddleware + trust_forwarded=True fixes this in main.py.
    return await oauth.google.authorize_redirect(request, str(redirect_uri))


@router.get("/auth/google/callback", name="auth_callback")
async def callback(request: Request):
    oauth = get_oauth()
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as e:
        log.exception("oauth callback failed: %s", e)
        raise HTTPException(status_code=400, detail="OAuth failed. Try again.")

    userinfo = token.get("userinfo")
    if not userinfo:
        try:
            userinfo = await oauth.google.parse_id_token(request, token)
        except Exception:
            userinfo = None
    if not userinfo or "sub" not in userinfo:
        raise HTTPException(status_code=400, detail="Google did not return a profile.")

    google_sub = userinfo["sub"]
    email = userinfo.get("email", "")
    name = userinfo.get("name", "")

    upsert_user(google_sub=google_sub, email=email, name=name)

    request.session["google_sub"] = google_sub
    request.session["email"] = email
    request.session["name"] = name

    log.info("login google_sub=%s email=%s", google_sub, email)
    return RedirectResponse(url="/", status_code=302)


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=302)

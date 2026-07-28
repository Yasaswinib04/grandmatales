import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from ..config import get_settings
from ..db import admin_stats
from ..main_deps import templates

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
async def stats(request: Request, _: str = Depends(_auth)):
    data = admin_stats()
    return templates.TemplateResponse("admin_stats.html", {"request": request, **data})

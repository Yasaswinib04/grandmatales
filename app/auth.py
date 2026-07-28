from typing import Optional

from authlib.integrations.starlette_client import OAuth
from fastapi import Request

from .config import get_settings

_oauth: Optional[OAuth] = None


def get_oauth() -> OAuth:
    global _oauth
    if _oauth is None:
        s = get_settings()
        oauth = OAuth()
        oauth.register(
            name="google",
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_id=s.GOOGLE_CLIENT_ID,
            client_secret=s.GOOGLE_CLIENT_SECRET,
            client_kwargs={"scope": "openid email profile"},
        )
        _oauth = oauth
    return _oauth


def current_user(request: Request) -> Optional[dict]:
    """Returns {'google_sub','email','name'} or None."""
    sub = request.session.get("google_sub")
    if not sub:
        return None
    return {
        "google_sub": sub,
        "email": request.session.get("email", ""),
        "name": request.session.get("name", ""),
    }


def require_user(request: Request) -> Optional[dict]:
    return current_user(request)

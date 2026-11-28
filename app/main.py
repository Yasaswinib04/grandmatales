from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import get_settings
from .db import init_db
from .routes import admin as admin_routes
from .routes import auth_routes, feedback, pages, pay, stories
from .util import get_logger

log = get_logger()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app() -> FastAPI:
    s = get_settings()
    init_db()
    app = FastAPI(title="Granny Tales", docs_url=None, redoc_url=None)

    app.add_middleware(
        SessionMiddleware,
        secret_key=s.SESSION_SECRET,
        session_cookie="grannytales_session",
        same_site="lax",
        https_only=s.is_prod,
        max_age=60 * 60 * 24 * 30,  # 30 days
    )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    app.include_router(pages.router)
    app.include_router(auth_routes.router)
    app.include_router(stories.router)
    app.include_router(feedback.router)
    app.include_router(pay.router)
    app.include_router(admin_routes.router)

    if not s.is_prod:
        from .routes import dev as dev_routes

        app.include_router(dev_routes.router)
        log.warning("dev routes mounted (/dev/login, /dev/story) — ENV is not prod")

    log.info("app started env=%s", s.ENV)
    return app


app = create_app()

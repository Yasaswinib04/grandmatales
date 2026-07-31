from pathlib import Path

from fastapi.templating import Jinja2Templates

from .config import get_settings

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# base_url feeds the og: tags in base.html on every page, so make it a Jinja
# global rather than threading it through every route's context.
templates.env.globals["base_url"] = get_settings().BASE_URL.rstrip("/")

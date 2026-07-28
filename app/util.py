import logging
import re
import unicodedata
from logging.handlers import RotatingFileHandler

from .config import get_settings

_MAX_CHILD_NAME = 30
_ANGLE = re.compile(r"[<>]")
_WHITESPACE = re.compile(r"\s+")

_LOGGER_CONFIGURED = False


def get_logger() -> logging.Logger:
    global _LOGGER_CONFIGURED
    logger = logging.getLogger("grannytales")
    if _LOGGER_CONFIGURED:
        return logger
    s = get_settings()
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    logger.addHandler(stream)
    try:
        fh = RotatingFileHandler(s.LOG_PATH, maxBytes=1_000_000, backupCount=3)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except Exception:
        pass
    logger.propagate = False
    _LOGGER_CONFIGURED = True
    return logger


def sanitize_child_name(raw: str, language: str) -> str:
    if not raw:
        return _fallback_name(language)
    # Strip control chars and non-printables via unicode category filter
    cleaned = "".join(ch for ch in raw if unicodedata.category(ch)[0] != "C")
    cleaned = _ANGLE.sub("", cleaned)
    cleaned = _WHITESPACE.sub(" ", cleaned).strip()
    if not cleaned:
        return _fallback_name(language)
    return cleaned[:_MAX_CHILD_NAME]


def _fallback_name(language: str) -> str:
    return "మిత్రమా" if language == "te" else "friend"


def choose_agent_id(language: str) -> str:
    s = get_settings()
    if language == "te":
        return s.AGENT_ID_TELUGU
    return s.AGENT_ID_ENGLISH

"""Pay ₹10 a story over UPI, without a payment gateway.

The buyer scans a QR (or taps a button that opens their UPI app), pays, then
tells us the 12-digit UTR from the receipt. We record it as pending; an admin
checks the bank app and approves it, which credits the stories. The UTR is
unique, so the same payment cannot be claimed twice.
"""

import io
import re
from urllib.parse import quote

import segno
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..auth import current_user
from ..config import get_settings
from ..db import (
    get_user,
    sessions_remaining,
    submit_payment,
    user_pending_payments,
)
from ..main_deps import templates
from ..util import get_logger

router = APIRouter()
log = get_logger()

# What a buyer can pick. Same price per story either way — the pack is just
# one payment instead of five.
PACKS = (1, 5)

# UPI transaction references are 12 digits.
_UTR = re.compile(r"^\d{12}$")


def upi_link(vpa: str, payee: str, amount: int, note: str) -> str:
    return (
        f"upi://pay?pa={quote(vpa, safe='@')}&pn={quote(payee)}"
        f"&am={amount}&cu=INR&tn={quote(note)}"
    )


def _qr_svg(data: str) -> str:
    buf = io.BytesIO()
    segno.make(data, error="m").save(buf, kind="svg", scale=6, border=2, dark="#1C1720", xmldecl=False, svgns=True, nl=False)
    return buf.getvalue().decode()


def _page(request: Request, user: dict, stories: int, error: str = "", submitted: bool = False):
    s = get_settings()
    row = get_user(user["google_sub"])
    ctx = {
        "request": request,
        "user": user,
        "open": s.payments_open,
        "packs": PACKS,
        "stories": stories,
        "price": s.STORY_PRICE_INR,
        "amount": stories * s.STORY_PRICE_INR,
        "sessions_remaining": sessions_remaining(row),
        "pending": user_pending_payments(user["google_sub"]),
        "error": error,
        "submitted": submitted,
    }
    if s.payments_open:
        link = upi_link(s.UPI_VPA, s.UPI_PAYEE_NAME, ctx["amount"], "Nannamma stories")
        ctx.update(upi_link=link, qr=_qr_svg(link), vpa=s.UPI_VPA)
    return templates.TemplateResponse("buy.html", ctx)


@router.get("/buy", response_class=HTMLResponse)
async def buy(request: Request, stories: int = 5):
    user = current_user(request)
    if not user:
        return RedirectResponse("/", status_code=302)
    return _page(request, user, stories if stories in PACKS else 5)


@router.post("/buy", response_class=HTMLResponse)
async def buy_submit(request: Request, utr: str = Form(""), stories: int = Form(5)):
    user = current_user(request)
    if not user:
        return RedirectResponse("/", status_code=302)
    s = get_settings()
    if not s.payments_open:
        return _page(request, user, 5)
    stories = stories if stories in PACKS else 5
    utr = re.sub(r"\s+", "", utr)
    if not _UTR.match(utr):
        return _page(
            request, user, stories,
            error="That doesn't look right — the transaction ID is 12 digits, shown on your payment receipt.",
        )
    result = submit_payment(user["google_sub"], utr, stories, stories * s.STORY_PRICE_INR)
    if result == "duplicate":
        log.warning("duplicate utr user=%s utr=%s", user["google_sub"], utr)
        return _page(
            request, user, stories,
            error="That transaction ID has already been used. If you think that's a mistake, WhatsApp us.",
        )
    log.info("payment submitted user=%s utr=%s stories=%s", user["google_sub"], utr, stories)
    return _page(request, user, stories, submitted=True)

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse

from ..auth import current_user
from ..catalog import choose_story
from ..config import get_settings
from ..db import (
    create_session_row,
    get_user,
    refund_session,
    sessions_remaining,
    set_outcome,
    stories_heard,
    today_spend_inr,
)
from ..main_deps import templates
from ..util import choose_agent_id, get_logger, sanitize_child_name
from ..vaani_client import OutOfCreditError, VaaniFailure, create_session

router = APIRouter()
log = get_logger()


@router.post("/start-story", response_class=HTMLResponse)
async def start_story(request: Request, language: str = Form(...), child_name: str = Form("")):
    user = current_user(request)
    if not user:
        return HTMLResponse(
            '<meta http-equiv="refresh" content="0; url=/">Please sign in.', status_code=401
        )

    s = get_settings()

    if language not in ("te", "en"):
        language = "en"

    row = get_user(user["google_sub"])
    if sessions_remaining(row) <= 0:
        return templates.TemplateResponse(
            "waitlist.html",
            {"request": request, "user": user, "email": user["email"]},
        )

    # Kill-switch: reject if adding this session would exceed today's budget
    projected = today_spend_inr() + s.est_cost_per_session_inr
    if projected > s.MAX_DAILY_CREDIT_INR:
        log.warning(
            "kill-switch tripped: today_spend=%s projected=%s cap=%s user=%s",
            today_spend_inr(),
            projected,
            s.MAX_DAILY_CREDIT_INR,
            user["google_sub"],
        )
        return templates.TemplateResponse(
            "out_of_credit.html", {"request": request, "user": user}
        )

    clean_name = sanitize_child_name(child_name, language)
    agent_id = choose_agent_id(language)
    if not agent_id:
        log.error("missing agent_id for language=%s", language)
        return templates.TemplateResponse(
            "error.html",
            {"request": request, "user": user, "message": "Nannamma is resting. Please try again shortly."},
            status_code=500,
        )

    # The app picks tonight's tale — never one she's told this child before.
    story = choose_story(stories_heard(user["google_sub"]))

    log.info(
        "starting session user=%s lang=%s agent=%s name=%r story=%s",
        user["google_sub"],
        language,
        agent_id,
        clean_name,
        story["id"],
    )

    try:
        created = create_session(
            agent_id=agent_id,
            child_name=clean_name,
            language=language,
            story_id=story["id"],
            story_title=story["title"],
            story_synopsis=story.get("synopsis"),
        )
    except OutOfCreditError:
        return templates.TemplateResponse(
            "out_of_credit.html", {"request": request, "user": user}
        )
    except VaaniFailure:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "user": user,
                "message": "Something interrupted Nannamma. Please try again.",
            },
            status_code=502,
        )

    session_id = create_session_row(
        google_sub=user["google_sub"],
        agent_id=agent_id,
        child_name=clean_name,
        language=language,
        session_token=created.room_name,
        est_cost_inr=s.est_cost_per_session_inr,
        story_id=story["id"],
    )

    log.info(
        "session created id=%s user=%s room=%s",
        session_id,
        user["google_sub"],
        created.room_name,
    )

    # Recompute remaining after increment
    remaining = sessions_remaining(get_user(user["google_sub"]))

    return templates.TemplateResponse(
        "story_ready.html",
        {
            "request": request,
            "user": user,
            "lk_token": created.token,
            "lk_url": created.connection_url,
            "room_name": created.room_name,
            "captions_url": created.live_captions_url or "",
            "session_id": session_id,
            "child_name": clean_name,
            "language": language,
            "sessions_remaining": remaining,
            "ttl_minutes": max(1, round(s.SESSION_TTL_SECONDS / 60)),
            "ttl_seconds": s.SESSION_TTL_SECONDS,
            "story": story,
            "child_can_speak": s.CHILD_CAN_SPEAK,
            "silent_track": s.PUBLISH_SILENT_TRACK,
            "end_phrase": s.END_CALL_PHRASE,
            "quiet_seconds": s.STORY_QUIET_SECONDS,
            # No wandering off mid-story — the only ways out are hers.
            "hide_nav": True,
        },
    )


@router.post("/story-outcome")
async def story_outcome(
    request: Request,
    session_id: int = Form(...),
    outcome: str = Form("reported"),
):
    """Record how a story ended, and hand the credit back if it didn't.

    `complete`   — she said her closing line; the tale was told.
    `unfinished` — the session ended without it. Truncated by the token
                   ceiling, cut off by the duration cap, or dropped.
    `reported`   — the grown-up pressed "something's wrong".

    Two free stories is all anyone gets, so anything but `complete` is
    refunded. Refunds are once per session and owner-checked, so replaying
    this cannot mint credit.
    """
    user = current_user(request)
    if not user:
        return JSONResponse({"ok": False}, status_code=401)

    if outcome not in ("complete", "unfinished", "reported"):
        outcome = "reported"

    set_outcome(user["google_sub"], session_id, outcome)
    refunded = False
    if outcome != "complete":
        refunded = refund_session(user["google_sub"], session_id)
        # Loud enough to find in the logs — this is the line that says a
        # child was left without an ending.
        log.warning(
            "story did not finish: session=%s user=%s outcome=%s refunded=%s",
            session_id,
            user["google_sub"],
            outcome,
            refunded,
        )
    else:
        log.info("story complete: session=%s user=%s", session_id, user["google_sub"])

    remaining = sessions_remaining(get_user(user["google_sub"]))
    return JSONResponse({"ok": True, "refunded": refunded, "remaining": remaining})

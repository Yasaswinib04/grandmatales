import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional

from .config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    google_sub    TEXT PRIMARY KEY,
    email         TEXT NOT NULL,
    name          TEXT,
    created_at    TEXT NOT NULL,
    sessions_used INTEGER NOT NULL DEFAULT 0,
    on_waitlist   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    google_sub     TEXT NOT NULL,
    agent_id       TEXT NOT NULL,
    child_name     TEXT,
    language       TEXT NOT NULL,
    started_at     TEXT NOT NULL,
    session_token  TEXT,
    est_cost_inr   REAL NOT NULL,
    FOREIGN KEY (google_sub) REFERENCES users(google_sub)
);
CREATE INDEX IF NOT EXISTS idx_sessions_started_at ON sessions(started_at);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(google_sub);

CREATE TABLE IF NOT EXISTS feedback (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    google_sub     TEXT NOT NULL,
    session_id     INTEGER,
    rating         TEXT,
    notes          TEXT,
    would_pay_49   TEXT,
    wants_own_voice TEXT,
    contact        TEXT,
    whatsapp_ok    INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL,
    FOREIGN KEY (google_sub) REFERENCES users(google_sub),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    google_sub  TEXT NOT NULL,
    utr         TEXT NOT NULL UNIQUE,
    stories     INTEGER NOT NULL,
    amount_inr  INTEGER NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TEXT NOT NULL,
    decided_at  TEXT,
    FOREIGN KEY (google_sub) REFERENCES users(google_sub)
);
CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status);

CREATE TABLE IF NOT EXISTS waitlist (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    google_sub     TEXT,
    email          TEXT NOT NULL,
    would_pay_49   TEXT,
    wants_own_voice TEXT,
    whatsapp       TEXT,
    created_at     TEXT NOT NULL
);
"""


def _connect() -> sqlite3.Connection:
    s = get_settings()
    conn = sqlite3.connect(s.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(SCHEMA)
        # Migration: sessions.story_id records which tale she told, so
        # "never the same one twice" can be enforced per user.
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "story_id" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN story_id TEXT")
        # A session that broke must never cost the child a story.
        if "refunded" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN refunded INTEGER NOT NULL DEFAULT 0")
        # How the story actually ended: 'complete' when she said her closing
        # line, 'unfinished' when she stopped without it, 'reported' when the
        # grown-up told us it was broken. NULL means we never heard back.
        if "outcome" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN outcome TEXT")
        # Credits granted by hand (a paid pack, an apology, a friend of the family).
        ucols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "granted_sessions" not in ucols:
            conn.execute("ALTER TABLE users ADD COLUMN granted_sessions INTEGER NOT NULL DEFAULT 0")
        conn.commit()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def upsert_user(google_sub: str, email: str, name: Optional[str]) -> None:
    with get_conn() as conn:
        row = conn.execute("SELECT google_sub FROM users WHERE google_sub=?", (google_sub,)).fetchone()
        if row:
            conn.execute("UPDATE users SET email=?, name=? WHERE google_sub=?", (email, name, google_sub))
        else:
            conn.execute(
                "INSERT INTO users (google_sub, email, name, created_at, sessions_used, on_waitlist) VALUES (?, ?, ?, ?, 0, 0)",
                (google_sub, email, name, now_iso()),
            )


def get_user(google_sub: str) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM users WHERE google_sub=?", (google_sub,)).fetchone()


def today_spend_inr() -> float:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(est_cost_inr), 0.0) AS s FROM sessions WHERE substr(started_at, 1, 10) = strftime('%Y-%m-%d', 'now')"
        ).fetchone()
        return float(row["s"] or 0.0)


def create_session_row(
    google_sub: str,
    agent_id: str,
    child_name: str,
    language: str,
    session_token: Optional[str],
    est_cost_inr: float,
    story_id: Optional[str] = None,
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO sessions (google_sub, agent_id, child_name, language, started_at, session_token, est_cost_inr, story_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (google_sub, agent_id, child_name, language, now_iso(), session_token, est_cost_inr, story_id),
        )
        conn.execute("UPDATE users SET sessions_used = sessions_used + 1 WHERE google_sub=?", (google_sub,))
        return int(cur.lastrowid)


def _col(row: Optional[sqlite3.Row], name: str, default: int = 0) -> int:
    """Read a column that may predate a migration on an old row."""
    if row is None:
        return default
    try:
        val = row[name]
    except (IndexError, KeyError):
        return default
    return default if val is None else int(val)


UNLIMITED = 999_999


def sessions_remaining(row: Optional[sqlite3.Row]) -> int:
    """Free allowance plus anything granted by hand, minus what's been used.

    Test accounts listed in UNLIMITED_EMAILS never run out. They are still
    written to the sessions table, so their spend counts against the daily
    cap — an exemption from the story limit, not from the money guard.
    """
    s = get_settings()
    if row is None:
        return s.FREE_SESSIONS_PER_USER
    try:
        if s.is_unlimited(row["email"]):
            return UNLIMITED
    except (IndexError, KeyError):
        pass
    allowance = s.FREE_SESSIONS_PER_USER + _col(row, "granted_sessions")
    return max(0, allowance - _col(row, "sessions_used"))


def grant_sessions(email: str, count: int) -> Optional[str]:
    """Give this account `count` more stories. Returns the email on success,
    None if no such user. Idempotency is the caller's problem — granting twice
    grants twice, which is what "add 5 more" should do."""
    with get_conn() as conn:
        row = conn.execute("SELECT google_sub FROM users WHERE lower(email)=lower(?)", (email.strip(),)).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE users SET granted_sessions = granted_sessions + ? WHERE google_sub=?",
            (count, row["google_sub"]),
        )
        return email.strip()


def submit_payment(google_sub: str, utr: str, stories: int, amount_inr: int) -> str:
    """Record a payment the buyer says they made. Returns 'ok' or 'duplicate'.

    The UTR is UNIQUE, so one bank transaction can only ever be claimed once —
    that is the whole anti-fraud mechanism, short of reading the bank statement.
    Nothing is credited here; an admin approves it after seeing the money.
    """
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO payments (google_sub, utr, stories, amount_inr, status, created_at) "
                "VALUES (?, ?, ?, ?, 'pending', ?)",
                (google_sub, utr, stories, amount_inr, now_iso()),
            )
        return "ok"
    except sqlite3.IntegrityError:
        return "duplicate"


def pending_payments() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT p.*, u.email FROM payments p LEFT JOIN users u ON u.google_sub = p.google_sub "
            "WHERE p.status='pending' ORDER BY p.id"
        ).fetchall()


def user_pending_payments(google_sub: str) -> int:
    """Stories this user has paid for and is waiting to have approved."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(stories), 0) AS n FROM payments WHERE google_sub=? AND status='pending'",
            (google_sub,),
        ).fetchone()
        return int(row["n"] or 0)


def decide_payment(payment_id: int, approve: bool) -> Optional[str]:
    """Approve (credit the stories) or reject a pending payment. Returns the
    buyer's email, or None if it was not pending — so approving twice, or
    approving a rejected one, cannot credit anyone a second time."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT p.*, u.email FROM payments p LEFT JOIN users u ON u.google_sub = p.google_sub "
            "WHERE p.id=? AND p.status='pending'",
            (payment_id,),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE payments SET status=?, decided_at=? WHERE id=? AND status='pending'",
            ("approved" if approve else "rejected", now_iso(), payment_id),
        )
        if approve:
            conn.execute(
                "UPDATE users SET granted_sessions = granted_sessions + ? WHERE google_sub=?",
                (row["stories"], row["google_sub"]),
            )
        return row["email"]


def set_outcome(google_sub: str, session_id: int, outcome: str) -> bool:
    """Record how a story ended. Only ever tightens: a session already marked
    unfinished is not talked back into being complete by a late event."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT outcome FROM sessions WHERE id=? AND google_sub=?",
            (session_id, google_sub),
        ).fetchone()
        if not row:
            return False
        current = row["outcome"] if "outcome" in row.keys() else None
        if current in ("unfinished", "reported"):
            return False
        conn.execute("UPDATE sessions SET outcome=? WHERE id=?", (outcome, session_id))
        return True


def refund_session(google_sub: str, session_id: int) -> bool:
    """Hand back the credit for a session that broke. Only ever once per
    session, and only for the user's own session."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, refunded FROM sessions WHERE id=? AND google_sub=?",
            (session_id, google_sub),
        ).fetchone()
        if not row or _col(row, "refunded"):
            return False
        conn.execute("UPDATE sessions SET refunded=1 WHERE id=?", (session_id,))
        conn.execute(
            "UPDATE users SET sessions_used = MAX(0, sessions_used - 1) WHERE google_sub=?",
            (google_sub,),
        )
        return True


def recent_users(limit: int = 50) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()


def stories_heard(google_sub: str) -> list[str]:
    """Story ids this user has actually been told, oldest first. A refunded
    session is one that broke — she never got to tell it, so it doesn't count
    and she may choose it again."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT story_id FROM sessions WHERE google_sub=? AND story_id IS NOT NULL "
            "AND refunded=0 ORDER BY id",
            (google_sub,),
        ).fetchall()
        return [r["story_id"] for r in rows]


def insert_feedback(
    google_sub: str,
    session_id: Optional[int],
    rating: Optional[str],
    notes: Optional[str],
    would_pay_49: Optional[str],
    wants_own_voice: Optional[str],
    contact: Optional[str],
    whatsapp_ok: bool,
) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO feedback (google_sub, session_id, rating, notes, would_pay_49, wants_own_voice, contact, whatsapp_ok, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (google_sub, session_id, rating, notes, would_pay_49, wants_own_voice, contact, 1 if whatsapp_ok else 0, now_iso()),
        )


def insert_waitlist(
    google_sub: Optional[str],
    email: str,
    would_pay_49: Optional[str],
    wants_own_voice: Optional[str],
    whatsapp: Optional[str],
) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO waitlist (google_sub, email, would_pay_49, wants_own_voice, whatsapp, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (google_sub, email, would_pay_49, wants_own_voice, whatsapp, now_iso()),
        )
        if google_sub:
            conn.execute("UPDATE users SET on_waitlist = 1 WHERE google_sub=?", (google_sub,))


def waitlist_position(email: str) -> int:
    """1-based position of this email's first waitlist entry."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM waitlist WHERE id <= (SELECT MIN(id) FROM waitlist WHERE email = ?)",
            (email,),
        ).fetchone()
        return int(row["c"] or 0)


def admin_stats() -> dict:
    with get_conn() as conn:
        today_sessions = conn.execute(
            "SELECT COUNT(*) AS c FROM sessions WHERE substr(started_at, 1, 10) = strftime('%Y-%m-%d', 'now')"
        ).fetchone()["c"]
        today_spend = conn.execute(
            "SELECT COALESCE(SUM(est_cost_inr), 0.0) AS s FROM sessions WHERE substr(started_at, 1, 10) = strftime('%Y-%m-%d', 'now')"
        ).fetchone()["s"]
        total_users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        # How stories actually ended. 'unfinished' is the one that matters:
        # a child who didn't get an ending.
        outcomes = {
            r["k"]: r["c"]
            for r in conn.execute(
                "SELECT COALESCE(outcome, 'unknown') AS k, COUNT(*) AS c "
                "FROM sessions GROUP BY k"
            ).fetchall()
        }
        told = sum(outcomes.values())
        finished = outcomes.get("complete", 0)
        unfinished = outcomes.get("unfinished", 0)
        reported = outcomes.get("reported", 0)
        recent_unfinished = conn.execute(
            "SELECT s.id, s.started_at, s.story_id, s.outcome, u.email "
            "FROM sessions s LEFT JOIN users u ON u.google_sub = s.google_sub "
            "WHERE s.outcome IN ('unfinished','reported') ORDER BY s.id DESC LIMIT 20"
        ).fetchall()
        waitlist_count = conn.execute("SELECT COUNT(*) AS c FROM waitlist").fetchone()["c"]
        recent_feedback = conn.execute(
            "SELECT f.*, u.email FROM feedback f LEFT JOIN users u ON u.google_sub = f.google_sub ORDER BY f.id DESC LIMIT 50"
        ).fetchall()
        return {
            "today_sessions": today_sessions,
            "today_spend": round(float(today_spend), 2),
            "total_users": total_users,
            "waitlist_count": waitlist_count,
            "recent_feedback": recent_feedback,
            "stories_told": told,
            "stories_finished": finished,
            "stories_unfinished": unfinished,
            "stories_reported": reported,
            "finish_rate": round(100.0 * finished / told) if told else None,
            "recent_unfinished": recent_unfinished,
        }

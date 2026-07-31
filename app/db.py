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


def stories_heard(google_sub: str) -> list[str]:
    """Story ids this user has already been told, oldest first."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT story_id FROM sessions WHERE google_sub=? AND story_id IS NOT NULL ORDER BY id",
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
        }

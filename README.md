# Granny Tales

Bedtime AI storyteller. Wraps two Vaani agents (Telugu + English "Nannamma")
in a small FastAPI + Jinja app with Google login, a 2-free-story credit,
a daily kill-switch on spend, and a feedback/waitlist funnel.

## Run locally

You need Python 3.11.

```bash
git clone https://github.com/Yasaswinib04/grandmatales.git
cd grandmatales

python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Fill in .env with your real Vaani keys, Google OAuth client, etc.

uvicorn app.main:app --reload
```

Open <http://localhost:8000>.

For Google OAuth to work in local dev, register `http://localhost:8000/auth/google/callback`
as an authorized redirect URI in your Google Cloud OAuth client (see below).

## Environment variables

| Var | What it does |
| --- | --- |
| `ENV` | `dev` or `prod`. Enables secure cookies in prod. |
| `BASE_URL` | Public URL of the app. Used for OAuth redirect URIs. |
| `VAANI_API_KEY` | From <https://app.vaanivoice.ai> → Settings → API Keys. |
| `AGENT_ID_TELUGU` | Vaani agent ID for the Telugu Nannamma. |
| `AGENT_ID_ENGLISH` | Vaani agent ID for the English Nannamma. |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID. |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret. |
| `SESSION_SECRET` | Long random string for signing session cookies. |
| `SESSION_TTL_SECONDS` | Length of each Vaani session. Default `240` (4 min). |
| `FREE_SESSIONS_PER_USER` | Free credits per Google account. Default `2`. |
| `MAX_DAILY_CREDIT_INR` | Kill-switch. If today's projected spend exceeds this, block new sessions. |
| `COST_INR_PER_MINUTE` | Conservative cost estimate per minute of Vaani time. Default `7.5`. |
| `ADMIN_PASSWORD` | Password for `/admin/stats` (username is `admin`). |
| `DB_PATH` | SQLite path. On Render, `/var/data/grannytales.sqlite`. |
| `LOG_PATH` | App log path. Rotating file, 1 MB × 3. |

## Swapping Vaani agents

If you create new agents on Vaani (e.g. a new voice, new language), just
change the environment variables in the Render dashboard:

- `AGENT_ID_TELUGU` → new Telugu agent id
- `AGENT_ID_ENGLISH` → new English agent id

Restart the Render service (Render → your service → **Manual Deploy → Clear
build cache & deploy** is not needed; a **Restart** is enough since only env
vars changed). No code change.

## Adding demo audio files

Drop two files into `static/` for the landing-page players:

- `static/demo_telugu.mp3`
- `static/demo_english.mp3`

If they're absent, the audio controls simply won't play — nothing breaks.

## Admin stats

Visit `/admin/stats`. Basic-auth prompt: username `admin`, password is your
`ADMIN_PASSWORD` env var.

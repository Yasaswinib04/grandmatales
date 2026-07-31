# Granny Tales — Nannamma

A bedtime AI storyteller. Nannamma is a Telugu grandmother — a cloned recording
of a real voice — who tells Akbar–Birbal folk tales. **She picks the tale
herself; there is no menu.**

This app is only the wrapper around that: Google login, a two-story free
credit, a daily spend kill-switch, and a feedback/waitlist funnel. All the
voice and conversation lives in Vaani.

---

## Run it locally

Needs Python 3.11+.

```bash
git clone https://github.com/Yasaswinib04/grandmatales.git
cd grandmatales
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then fill in the real values
uvicorn app.main:app --reload
```

Open <http://localhost:8000>.

For Google login to work locally, `http://localhost:8000/auth/google/callback`
must be listed as an authorized redirect URI on your OAuth client.

---

## Environment variables

| Var | What it does |
| --- | --- |
| `ENV` | `dev` or `prod`. `prod` turns on secure-only cookies. |
| `BASE_URL` | Public URL of the app. |
| `VAANI_API_KEY` | app.vaanivoice.ai → Settings → API Keys. |
| `AGENT_ID_TELUGU` | Vaani agent id for the Telugu Nannamma. |
| `AGENT_ID_ENGLISH` | Vaani agent id for English. **Leave unset for a Telugu-only launch.** |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | From the Google OAuth client. |
| `SESSION_SECRET` | Long random string signing the login cookie. Render generates one. |
| `SESSION_TTL_SECONDS` | Length of each Vaani session. Default `240`. |
| `FREE_SESSIONS_PER_USER` | Free stories per Google account. Default `2`. |
| `MAX_DAILY_CREDIT_INR` | Kill-switch. Blocks new sessions once today's projected spend exceeds it. |
| `COST_INR_PER_MINUTE` | Cost estimate per minute. Default `7.5`. |
| `ADMIN_PASSWORD` | Password for `/admin/stats`. Username is always `admin`. |
| `DB_PATH` | SQLite file. On Render: `/var/data/grannytales.sqlite`. |
| `LOG_PATH` | Rotating app log, 1 MB × 3. |

---

## Swapping the Vaani agents

Agent ids are **only** environment variables — no code references them.

1. Render dashboard → your service → **Environment**
2. Change `AGENT_ID_TELUGU` (and/or `AGENT_ID_ENGLISH`) to the new id
3. **Save** — Render restarts automatically

### Adding English later

The UI follows the agents you actually have:

- **`AGENT_ID_ENGLISH` unset** → no language picker, English appears as a
  greyed "she is learning" chip, and the landing page hides the English sample.
- **`AGENT_ID_ENGLISH` set** → the Telugu/English picker appears on its own
  and English leaves the "learning" row.

No code change, no redeploy — just set the variable.

---

## Demo audio (optional)

The landing page's "Hear her voice first" button reveals sample clips read from:

- `static/demo_telugu.mp3`
- `static/demo_english.mp3`

These are **short pre-recorded samples**, not live Vaani calls — a stranger
should be able to hear her before signing in, without costing you a credit.
If the files are absent nothing breaks; the players are simply silent.

---

## The screens

| Screen | Where | Notes |
| --- | --- | --- |
| Welcome | `GET /` logged out | "Nannamma is awake" + Google login + voice sample |
| Setup | `GET /` logged in | Child's name + language |
| Her choice | after `POST /start-story` | The reveal card |
| Settling in | same page, after tapping | Masks Vaani's 15–40s connect |
| Goodnight | same page | Her sign-off, then the feedback form |
| Dozed off | on any Vaani error | Retry; never costs a story |
| Hoarse | daily cap hit | Come back tomorrow |
| Waitlist | `GET /waitlist` | Email + willingness-to-pay survey |
| In her queue | after joining | Real position from the DB |
| Admin | `GET /admin/stats` | Basic auth, `admin` + `ADMIN_PASSWORD` |

The live conversation itself — the waveform, "ask her something", the
transcript — is **Vaani's own UI**, opened in a new tab. This app renders the
screens on either side of it.

### Rules the UI runs on

1. **She always picks.** No menu, no browsing, anywhere.
2. **Latency is always an action** — she's pulling her chair over, finding her
   glasses, turning up the lamp. Never a spinner.
3. **Failures cost nothing.** `sessions_used` is incremented only *after* Vaani
   returns a session, and the error screens say so out loud.
4. **The wall is for the grown-up.** Nannamma says goodnight in character
   first; the form comes after, labelled for the adult.

---

## Deploying to Render

1. **New +** → **Blueprint** → connect `Yasaswinib04/grandmatales`
   (double-check the repo — the service should come up named **grannytales**,
   with a 1 GB disk. If it says anything else, it's the wrong repo.)
2. Render reads `render.yaml` and prompts for the secrets. Fill in
   `VAANI_API_KEY`, `AGENT_ID_TELUGU`, `GOOGLE_CLIENT_ID`,
   `GOOGLE_CLIENT_SECRET`, `ADMIN_PASSWORD`. Skip `AGENT_ID_ENGLISH`.
3. Deploy. You'll get a URL like `https://grannytales.onrender.com`.
4. **Settings → Custom Domains → Add** `grannytales.yomnita.com`, then add the
   CNAME record Render shows you at your DNS provider. Render issues the
   certificate automatically.

The SQLite file lives on the persistent disk at `/var/data`, so users,
sessions, feedback and the waitlist survive redeploys.

## Google OAuth setup

1. [console.cloud.google.com](https://console.cloud.google.com) — any project
   works; you don't need a new one.
2. **Google Auth Platform → Branding**: app name `Granny Tales`, your email as
   support and developer contact.
3. **Audience**: External. Add your own Gmail under **Test users** so you can
   log in while the app is unpublished.
4. **Clients → Create client** → **Web application**. Leave *Authorized
   JavaScript origins* empty (this app uses the server-side redirect flow) and
   add these **Authorized redirect URIs**:
   - `https://grannytales.yomnita.com/auth/google/callback`
   - `https://grannytales.onrender.com/auth/google/callback`
   - `http://localhost:8000/auth/google/callback`
5. Copy the client id and secret into Render.

Users are identified by the Google `sub` (a stable id), never by email —
so changing your Gmail address doesn't create a second account.

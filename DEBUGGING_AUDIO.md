# Debugging: "I can't hear her" / "she sounds like a sales bot"

Notes from a live debugging session. Written down so the next round starts
where this one stopped, instead of from scratch.

## Read this first

There are **two separate faults** and they get confused with each other:

1. **No sound at all** — a browser / LiveKit / dispatch problem.
2. **The wrong agent speaks** ("hi, welcome to customer service…", then a long
   pause, then the call dies) — an agent-selection or idle-timeout problem.

Fixing (1) only lets you hear (2) more clearly. Settle (2) first: it is
answered by two log lines, costs nothing, and takes a minute.

## The two log lines that answer most of it

Every call prints these from `app/vaani_client.py`:

```
vaani dispatch: agent_id=... lang=... greeting='There you are...' modify_agent=yes|no
vaani webrtc session: room=... dispatched_agent=... server=... captions=yes|no
```

Read them on Render → the `grannytales` service → Logs.

| What you see | What it means | Fix |
| --- | --- | --- |
| `agent_id=` empty or not the Nannamma id | `AGENT_ID_TELUGU` is unset/wrong on Render | Set it in Render → Environment. It is `sync: false`, so it is never in the repo, and there is no English fallback (`AGENT_ID_ENGLISH` is intentionally omitted for the Telugu-only launch). |
| `dispatched_agent=` is some other agent | We asked for the right agent, Vaani ran a different one | Vaani-side. Take the room name and the agent id to their support. |
| `modify_agent=no` | Per-session overrides are switched off | Turn on `SEND_MODIFY_AGENT`. See the idle-hangup note below — this is the likely cause of the ~40s dead call. |
| Greeting in the log is the warm "There you are…" line but you *heard* a customer-service line | `welcome_message` is being ignored | Vaani-side. |

## The ~40-second silence, explained

The saved agent config has:

```
idle_conversation_settings.idle_call_hangup_timeout = 11   # seconds
```

Our website never opens a microphone — the child only listens — so from the
agent's side the caller is **silent for the entire call**. A normal voice agent
reads that as "nobody is there" and hangs up.

`app/vaani_client.py::_modify_agent` overrides this per call
(`end_conversation_on_idle: false`, timeout raised to the session TTL) — but
**only when `SEND_MODIFY_AGENT` is on**. With it off, the baseline 11s applies
and every story dies shortly after the greeting.

Worth raising `idle_call_hangup_timeout` in the saved Vaani config too, so the
published baseline is safe on its own rather than depending on our override.

## The diagnostics page

`/admin/audio-check` (`app/routes/admin.py`) runs the exact same path as the
story screen and marks each step:

```
lib → creds → connect → agent → track → playback → sound
```

The first red line is the fault:

- **`creds`** — our server called Vaani but got no token/url back. Server-side,
  not audio. Usually a missing `AGENT_ID_TELUGU`, or Vaani returned an error
  (a traceback is logged).
- **`connect`** — token expired or the server url is wrong.
- **`agent`** ("no one else joined within 12s") — we joined the room fine but
  Vaani never dispatched the agent into it. Check `dispatched_agent=` above.
- **`playback`** — browser autoplay policy blocked sound. The tap-to-unlock
  button (`room.startAudio()`) is the fix; the story screen already does this.
- **`sound`** ("track connected but carrying silence") — the agent joined and
  published a track but is not speaking. Agent-side: TTS failing, or the agent
  is waiting for inbound audio (that is what `PUBLISH_SILENT_TRACK` is for).

Notes on using it:

- It **spends one real session** each time it loads. Do not refresh it in a loop.
- Open it **on the device where you hear nothing** — usually the phone.
  Autoplay rules differ per browser; a laptop can pass while the phone fails.
- It is behind Basic Auth: username is literally `admin`, password is
  `ADMIN_PASSWORD` from Render → Environment (also `sync: false`).

### If it returns `{"detail":"Not Found"}`

That is FastAPI's 404 — the route does not exist on the running instance. The
giveaway is that **it never asked for a password**. The code is on `main`
(commit `850e7f7`), so the deploy is behind: Render → the service → Manual
Deploy → "Deploy latest commit", then reload.

## Things checked and ruled out

- **The LiveKit region JSON** (`ohyderabad1a`, `omumbai1a`, …) is *not* an
  error. Opening the LiveKit `connection_url` in a browser returns that region
  list to any plain GET. It only proves the server is reachable and that the
  client is in southern India. Not a lead.
- **`"published_at": null` in the agent config export** is not evidence of an
  unpublished draft — Vaani's dashboard has only "Save agent", no publish step,
  so treat that field as unused. (I raised this during the session and it was
  wrong; noting it so it does not get re-litigated.)
- **The agent config itself contains no customer-service text.** The system
  prompt is the Telugu grandmother, and `greeting_message.agent_message` is
  empty. So a customer-service greeting cannot be coming from this config — it
  points at a *different agent* being dispatched.

## Env vars that must be set by hand on Render

All `sync: false` in `render.yaml`, so none of them live in the repo:

- `VAANI_API_KEY`
- `AGENT_ID_TELUGU`
- `ADMIN_PASSWORD`
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
- `UNLIMITED_EMAILS`

Note `BASE_URL` in `render.yaml` points at `https://grannytales.yomnita.com`.
Testing happens on `https://grannytales.onrender.com`; that mismatch does not
affect `/admin/*` (Basic Auth) but does affect the Google OAuth callback.

## Next step when picking this back up

1. Redeploy so `/admin/audio-check` exists.
2. Make one test call.
3. Grab the `vaani dispatch:` and `vaani webrtc session:` lines.
4. Note the first red step on the audio-check page.

Those three pieces together identify the fault without guessing.

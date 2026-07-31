# Ask Vaani today — the session won't start

**Symptom:** `sessions.create()` succeeds and returns a `session_url`. Opening
that URL shows Vaani's own page ("Vaani AI · Session · 00:00") which then fails
with **`Missing Authorization header`** and a Try Again button.

**This is not an iframe problem.** It fails the same way in a normal browser
tab, full window. So it is the session/auth flow, not embedding.

**What our app does today:** calls `client.sessions.create(agent_id, session_ttl,
metadata)` and sends the user to the returned `session_url`. That's all. It does
**not** call `sessions.connect()`.

---

## The four questions, in priority order

### 1. Does `session_url` work for a logged-out stranger?

This is the one that matters most. Our end users are parents who have never
heard of Vaani and will never log into it.

> "If I open a freshly created `session_url` in a private/incognito window,
> with no Vaani account and no cookies — should it work? Or does the hosted
> page need the viewer to be authenticated with Vaani?"

If it needs a Vaani login, the hosted page is unusable for us and we must build
our own UI (question 3). **Worth testing right there in an incognito window.**

### 2. Are we missing a required step?

The SDK docstring for `sessions.connect()` says:

> "This **must** be called after `create()` to obtain the LiveKit URL and
> participant token needed to actually join the room. The backend dispatches
> the AI agent at this point."

> "We never call `sessions.connect()` — we just hand the user `session_url`.
> For the hosted-page flow, is the page supposed to call connect itself, or
> must our backend call it first? And if our backend calls it, does that
> consume the token so the hosted page can no longer use it?"

### 3. Which integration are we supposed to be using?

> "Two paths seem to exist: (a) hand the user the hosted `session_url`, or
> (b) call `connect()` and drive LiveKit ourselves with `lk_url` / `lk_token`.
> Which is intended for a consumer product where users are anonymous?"

**Path (b) is likely better for us anyway** — it would let the story live inside
our own screen and, importantly, let us **detect when the call ends** (which we
currently cannot). Ask what LiveKit client version they recommend.

### 4. Does `ui_type` matter here?

We don't pass `ui_type`, so we get the default `"fullpage"`. The other option is
`"widget"`.

> "Does `ui_type="widget"` change how/where the session can be opened, and is
> it the right one for embedding in our own page?"

---

## Also confirm while you're there

- **Is the API key we're using currently valid?** If `create()` is succeeding,
  it is — but confirm the key in Render matches the one you expect, especially
  if you rotate it today. **Rotate it today regardless** — the old one was
  pasted into a chat.
- **`frame-ancestors` / `X-Frame-Options`** on the hosted page — if we do stay
  with the hosted page, ask them to allow `grannytales.yomnita.com` to frame it.
- **Cost per minute** — we estimate ₹7.5/min to drive the kill-switch. Confirm.

---

## What changes based on the answer

| Their answer | What we do |
|---|---|
| Hosted page works anonymously; we just missed a step | Small fix, ship tonight |
| Hosted page needs a Vaani login | Build our own LiveKit UI (path b) — bigger, but fixes call-end detection too |
| `ui_type="widget"` is required for embedding | One-line change |

Send me the answer and I'll implement whichever it is.

# Fixing the Nannamma agent in the Vaani portal

Diagnosed from `yomnitanannammaproduction_config.json` (exported 2026-07-29).
Four problems, in the order they break things.

---

## 1. PUBLISH THE AGENT ← do this first

```json
"last_edited_at": "2026-07-29T03:18:25",
"published_at": null
```

The agent has **never been published**. Vaani serves the last *published*
version, so every call so far has hit a stock default agent — that is where
*"Hi! you have reached our customer service"* comes from. None of your Telugu
rules, none of the cloned voice, none of the persona is live.

**Nothing else on this list matters until this is done.**

## 2. Raise `max_tokens` to its maximum — 2000

```json
"brain.llm.primary": { "model": "gemini-3.5-flash", "max_tokens": 200 }
"brain.llm.fallback": { "model": "gpt-5.2",         "max_tokens": 500 }
```

200 tokens is roughly 150 words — well under a minute of speech. **Set both
to 2000**, which is as high as the portal allows.

That ceiling then sets the story length, not the other way round. Telugu
costs roughly 3.5 tokens a word, so 2000 tokens is about 570 words — five
minutes — and you do not want to sit at the very edge of it. The prompt in
`AGENT_PROMPT.txt` asks for **about 450 words, roughly four minutes**, which
lands near 1,600 tokens and leaves a fifth of the budget spare.

The story catalogue has been retimed to match, so the card never promises
six minutes of a tale she has only four minutes of room for.

`max_tokens` is a *ceiling, not a target* — it does not make her talk longer
or leave a pause at the end. It only stops her being cut off.

## 3. The system prompt is truncated

The stored prompt ends mid-sentence:

> ...Laugh it off as an old lady's slip — "అయ్యో, గొంతు ఆరిపోయింది, ఆగు" —
> and carry on from where you

Everything after that is gone, **including the story notes**. She has the
persona but no tales.

**You no longer need to paste the stories back in.** The app now sends the
chosen tale with every call (see §4). Re-add just the closing instruction and
a short story block that reads from the variables:

```
...and carry on from where you left off.

TONIGHT'S TALE
Tell exactly this story and no other:

  Title: {{story_title}}
  What happens: {{story_synopsis}}

The plot notes above are your memory, in English. Retell them in your own
warm Telugu words — never read them out, never mention them. Do not tell
any other story, even if asked. Finish inside five minutes, then say a soft
goodnight to {{child_name}} and stop.
```

## 4. Variable names must match what the app sends

The app sends these on every call, in `modify_agent.persona.metadata`:

| Variable             | Example                              |
| -------------------- | ------------------------------------ |
| `{{child_name}}`     | `Ira`                                |
| `{{grandma_name}}`   | `Nannamma`                           |
| `{{story_title}}`    | `The Thief's Walking Stick`          |
| `{{story_synopsis}}` | the full plot, ~400–700 characters   |
| `{{story_id}}`       | `thiefs-stick`                       |
| `{{language}}`       | `te`                                 |

Your prompt currently uses `{{grandma_name}}` and `{{child_name}}` — both are
now sent, so those are fine. **`{{story_title}}` and `{{story_synopsis}}` are
new** and must be added, or the app's story pick is ignored and the card
promises a tale she never tells.

The five ids the app can send: `thiefs-stick`, `birbals-khichdi`,
`counting-crows`, `well-and-water`, `shorter-line`.

---

## Also worth changing

- **`idle_call_hangup_timeout: 11`** — eleven seconds. A child listening
  quietly is the story working. The app overrides this to 120 per call, but
  fix the saved value too in case an override is ever dropped.
- **`greeting_message.agent_message` is empty** — fine, the app sends a
  greeting per call with the child's name in it. Leave it empty so the app's
  version wins.
- **`personality: {"male": "default personality"}`** while `agent_gender` is
  `female`. Probably harmless, but worth a glance in the portal.
- **`max_call_duration: 6`** — the app sends 7, which wins. No action needed.

---

## Then re-test

1. Publish.
2. Start a story from the app.
3. She should greet the child **by name in Telugu**, then tell **the tale on
   the card**, to a proper ending, inside ~6 minutes.

If she still greets in English about customer service, the publish did not
take. If she greets correctly but tells nothing, `max_tokens` is still low.

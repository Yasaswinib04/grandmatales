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

## 2. Raise `max_tokens` — she cannot physically tell a story

```json
"brain.llm.primary": { "model": "gemini-3.5-flash", "max_tokens": 200 }
"brain.llm.fallback": { "model": "gpt-5.2",         "max_tokens": 500 }
```

200 tokens is roughly 150 words — well under a minute of speech.

**Set both to 4000.** Not 2000: the whole story is generated as a single
response, a six-minute tale runs to about 800 words, and Telugu script costs
roughly 3–4 tokens per word where English costs about 1.3. That is ~2800
tokens before any margin.

`max_tokens` is a *ceiling, not a target* — it does not make her talk longer
or leave a pause at the end. It only stops her being cut off. She finishes
when the story finishes.

## 2b. Make her end the call herself, so there is no pause

Once she has said goodnight the agent has nothing left to do, and with no
microphone no one will ever speak to it. Left alone it would sit there until
the app's own countdown gave up — a long silence with the lamp still lit.

Your config already has the escape:

```json
"end_call": {
  "enabled": true,
  "end_call_phrase": "మిగతా కథలు తర్వాత చెప్తా చిన్నా. వెళ్ళొస్తా",
  "hangup_timeout": null
}
```

Vaani hangs up when she speaks that phrase. That sends `call_ended` down the
live-captions websocket, and **the app already listens for it** — the
goodnight screen appears the instant she stops.

So end the prompt by requiring that exact line, **word for word**. A
paraphrase will not match, and the call will hang instead:

```
After the moral, say a soft goodnight to {{child_name}}. Then close with
exactly this line, word for word, and say nothing at all afterwards:

  మిగతా కథలు తర్వాత చెప్తా చిన్నా. వెళ్ళొస్తా
```

If you ever reword the closing line, change it in **both** places — the
prompt and `end_call_phrase` — or the hangup stops working and every story
ends in a wait.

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

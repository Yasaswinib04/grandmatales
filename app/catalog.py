"""The five tales Nannamma keeps in her pocket.

The app — not the agent — decides tonight's tale, so the reveal card can name
it and "never the same one twice" can be enforced per child. The choice rides
to the agent in session metadata; the agent's prompt must honour it.

Blurbs tease without spoiling — the answer is Nannamma's to give.
"""

import random
from typing import Optional

STORIES = [
    {
        "id": "thiefs-stick",
        "title": "The Thief's Walking Stick",
        "blurb": "One stick grew an inch overnight. Guess whose.",
        "minutes": 6,
        "palette": "coral",  # cover art tint
        "motif": "stick",
        "note": "You asked me why the thief cut his stick. Because a guilty man "
                "always does something. Ask me again tomorrow — I have a better answer.",
    },
    {
        "id": "birbals-khichdi",
        "title": "Birbal's Khichdi",
        "blurb": "A pot of rice, a fire kept far, far away.",
        "minutes": 5,
        "palette": "amber",
        "motif": "pot",
        "note": "You wanted to know if the khichdi ever cooked. It did — the next "
                "day, on a proper fire, and Birbal ate every bit of it.",
    },
    {
        "id": "counting-crows",
        "title": "Counting the Crows",
        "blurb": "The king wanted a number. Birbal gave him one.",
        "minutes": 5,
        "palette": "indigo",
        "motif": "crow",
        "note": "You didn't believe the number. Neither did the king. That was "
                "rather the point, my dear.",
    },
    {
        "id": "well-and-water",
        "title": "The Well That Was Sold",
        "blurb": "The farmer bought the well — but not, it seems, the water.",
        "minutes": 6,
        "palette": "green",
        "motif": "well",
        "note": "You said it wasn't fair. You were right — and so was Birbal. "
                "Both can be true at once. Remember that one.",
    },
    {
        "id": "shorter-line",
        "title": "The Line That Grew Shorter",
        "blurb": "Make this line shorter — without touching it.",
        "minutes": 5,
        "palette": "coral",
        "motif": "line",
        "note": "You tried to rub out the line, didn't you? Everyone does. Draw a "
                "longer one beside it — that's the whole trick.",
    },
]

_BY_ID = {s["id"]: s for s in STORIES}


def get_story(story_id: str) -> Optional[dict]:
    return _BY_ID.get(story_id)


def choose_story(heard_ids: list[str]) -> dict:
    """Pick tonight's tale: an unheard one when possible, else any but the
    most recent — she never tells the same one twice in a row."""
    unheard = [s for s in STORIES if s["id"] not in heard_ids]
    if unheard:
        return random.choice(unheard)
    pool = [s for s in STORIES if not heard_ids or s["id"] != heard_ids[-1]]
    return random.choice(pool or STORIES)

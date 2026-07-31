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
        "minutes": 5,
        "palette": "coral",  # cover art tint
        "motif": "stick",
        "synopsis": (
            "A rich merchant's gold is stolen; the thief must be one of his own "
            "servants. Birbal lines them all up and gives each a walking stick of "
            "exactly the same length. He tells them the sticks are magic: by "
            "morning, the thief's stick will have grown an inch longer than the "
            "rest. In the night the guilty servant, terrified, cuts an inch off "
            "his own stick to hide the growth. At dawn Birbal finds the one stick "
            "that is shorter than all the others, and names the thief."
        ),
        "note": "You asked me why the thief cut his stick. Because a guilty man "
                "always does something. Ask me again tomorrow — I have a better answer.",
    },
    {
        "id": "birbals-khichdi",
        "title": "Birbal's Khichdi",
        "blurb": "A pot of rice, a fire kept far, far away.",
        "minutes": 4,
        "palette": "amber",
        "motif": "pot",
        "synopsis": (
            "Akbar promises a reward to anyone who can stand a whole winter night "
            "in the freezing lake. A poor man does it and survives. When he comes "
            "for his reward, the courtiers ask how — he says he kept his eyes on a "
            "lamp burning far away on the shore. They accuse him of taking warmth "
            "from that distant lamp and refuse to pay. Birbal does not argue. He "
            "simply fails to arrive at court the next day. When Akbar sends for "
            "him, Birbal is found cooking khichdi with the pot hung high in a tree "
            "and the fire on the ground far below. 'If a lamp a mile away can warm "
            "a man,' he says, 'this fire can surely cook my rice.' Akbar "
            "understands, laughs, and pays the poor man."
        ),
        "note": "You wanted to know if the khichdi ever cooked. It did — the next "
                "day, on a proper fire, and Birbal ate every bit of it.",
    },
    {
        "id": "counting-crows",
        "title": "Counting the Crows",
        "blurb": "The king wanted a number. Birbal gave him one.",
        "minutes": 4,
        "palette": "indigo",
        "motif": "crow",
        "synopsis": (
            "Idly watching crows from his balcony, Akbar wonders aloud how many "
            "crows there are in the whole kingdom, and asks Birbal — expecting him "
            "to be stumped. Birbal answers at once: ninety-five thousand, four "
            "hundred and sixty-three. Akbar demands to know how he can possibly be "
            "sure. Birbal says: have them counted. If there are more, it is because "
            "relatives have come visiting from neighbouring kingdoms; if there are "
            "fewer, some of ours have gone visiting theirs. Akbar cannot fault the "
            "logic and laughs."
        ),
        "note": "You didn't believe the number. Neither did the king. That was "
                "rather the point, my dear.",
    },
    {
        "id": "well-and-water",
        "title": "The Well That Was Sold",
        "blurb": "The farmer bought the well — but not, it seems, the water.",
        "minutes": 5,
        "palette": "green",
        "motif": "well",
        "synopsis": (
            "A farmer buys a well from his neighbour. When he goes to draw water, "
            "the neighbour stops him: 'I sold you the well, not the water in it. "
            "Pay me for the water.' The farmer takes the quarrel to Akbar's court, "
            "and Birbal hears it. Birbal turns to the neighbour and agrees with him "
            "entirely — the water is still his. 'In that case,' he says, 'you are "
            "storing your water in another man's well. Either pay him rent for the "
            "space, or take your water out today.' The neighbour gives up his claim."
        ),
        "note": "You said it wasn't fair. You were right — and so was Birbal. "
                "Both can be true at once. Remember that one.",
    },
    {
        "id": "shorter-line",
        "title": "The Line That Grew Shorter",
        "blurb": "Make this line shorter — without touching it.",
        "minutes": 4,
        "palette": "coral",
        "motif": "line",
        "synopsis": (
            "Akbar draws a line on the wall of his court and challenges his "
            "ministers: make this line shorter, without erasing any part of it, "
            "without touching it at all. One by one they stare at it and give up. "
            "Birbal walks up and, without laying a finger on the king's line, draws "
            "a second, much longer line beneath it. Beside the longer line, the "
            "king's line is now the shorter of the two. Akbar is delighted."
        ),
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

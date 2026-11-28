"""Short stories to read aloud. Scoring is intentionally soft.

A story's length and words follow the age it is pitched at. The oldest
readers get two sentences.
"""

import random

from .base import Puzzle, PuzzleSession, register
from .earn import DEFAULT_AGE
from .scoring import reading_score

STORIES = {
    "tiny": (
        "The cat sat on a mat.",
        "A big dog ran to me.",
        "I see a red ball.",
        "The sun is up today.",
        "My hat is on the bed.",
        "We can hop and run.",
        "The pig is in the mud.",
        "Mom has a big bag.",
    ),
    "early": (
        "The little frog jumped into the cold pond.",
        "Ben has a blue kite that can fly high.",
        "We went to the park to play with a ball.",
        "My dog likes to dig holes in the sand.",
        "The red bird sat on top of the tall tree.",
        "Anna gave her doll a cup of pretend tea.",
        "It is fun to splash in the rain with boots.",
        "The baby duck swam after its mother.",
    ),
    "small": (
        "Sam found a shiny shell by the blue sea and put it in a pocket.",
        "The little duck swam across the pond to find its mother.",
        "Maya baked a warm bun and shared it with her best friend.",
        "At night the moon looked like a soft white boat in the sky.",
        "Tom built a tall tower of blocks, and then his cat knocked it down.",
        "On Saturday we picked ripe apples and made a sweet pie for grandpa.",
        "The rabbit hid under the bush until the noisy truck drove away.",
        "Lily lost her first tooth and put it under her pillow that night.",
    ),
    "mid": (
        "After the rain, Leo followed a trail of snails across the garden path.",
        "Nina opened an old book and discovered a map to a hidden treehouse.",
        "The class planted seeds in cups and watched green shoots appear each morning.",
        "Omar told a joke so silly that even the quiet hamster seemed to laugh.",
        "The lighthouse keeper climbed ninety steps every evening to switch on the great lamp.",
        "Because the bridge was closed, the bus took a longer road beside the river.",
        "Ella trained her puppy to sit, wait, and fetch the newspaper without chewing it.",
        "During the science fair, a tiny volcano bubbled over and surprised the whole room.",
    ),
    "big": (
        "Crossing the creek on slippery stones, Priya kept her eyes on the far bank and did not rush.",
        "When the power went out, the kids lit a lantern and took turns inventing a spooky-but-kind story.",
        "Jordan practiced the trumpet softly so the neighbors would hear music, not noise.",
        "A stray kite tangled in the oak, and together they coaxed it free with a long stick and patience.",
        "Although the trail was steep and muddy, the hikers reached the summit just as the clouds drifted apart.",
        "The museum guide explained how ancient sailors used the stars to find their way across the open ocean.",
        "Before the concert began, Daniel tuned his violin carefully and took a slow breath to calm his nerves.",
        "Scientists believe that some birds travel thousands of kilometers each year, guided by the magnetic field of the earth.",
    ),
    "teen": (
        "The old clock tower had not chimed for a decade. When the apprentice finally repaired its rusted gears, the whole village stopped in the square to listen.",
        "Deep beneath the surface, the submarine drifted silently past a forest of kelp. Its crew watched curious seals circle the windows before vanishing into the darkness.",
        "Nobody expected the youngest player to take the final shot. She steadied herself, ignored the roaring crowd, and sent the ball curving neatly into the corner of the net.",
        "Engineers designed the bridge to sway slightly in strong wind. That flexibility, which looks alarming from the road, is exactly what keeps the structure from cracking.",
        "The library was closing, yet Marcus could not put the novel down. He memorized the page number, promised himself one more chapter tomorrow, and reluctantly walked home.",
        "Every autumn the valley fills with fog before sunrise. Farmers say the mist protects the late grapes from frost and gives the harvest its unusual sweetness.",
    ),
}

# (oldest age this band is for, band, seconds earned)
BANDS = (
    (5, "tiny", 60),
    (6, "early", 75),
    (8, "small", 90),
    (10, "mid", 120),
    (12, "big", 150),
    (99, "teen", 180),
)


def _band(age: int) -> tuple[str, int]:
    years = int(age) if age else DEFAULT_AGE
    for oldest, band, reward in BANDS:
        if years <= oldest:
            return band, reward
    return BANDS[-1][1], BANDS[-1][2]


class ReadingPuzzle(Puzzle):
    def __init__(self):
        super().__init__(
            kind="reading",
            label="Reading",
            description="Read a short story out loud",
        )

    def start(self, age: int) -> PuzzleSession:
        years = int(age) if age else DEFAULT_AGE
        band, reward = _band(years)
        story = random.choice(STORIES[band])
        return PuzzleSession(
            kind=self.kind,
            prompt=story,
            secret={"expected": story},
            reward_sec=reward,
            hint="Tap listen, then read the story out loud. Close is fine.",
            age=years,
        )

    def check(self, session: PuzzleSession, payload: dict) -> dict:
        heard = str(payload.get("transcript") or payload.get("text") or "")
        expected = str(session.secret.get("expected") or session.prompt or "")
        result = reading_score(expected, heard)
        return {
            "ok": result["ok"],
            "message": result["message"],
            "transcript": heard,
            "score": result["score"],
            # Silence is not a wrong reading.
            "skip": not heard.strip(),
        }


register(ReadingPuzzle())

"""Short stories to read aloud. Scoring is intentionally soft."""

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
    ),
    "small": (
        "Sam found a shiny shell by the blue sea and put it in a pocket.",
        "The little duck swam across the pond to find its mother.",
        "Maya baked a warm bun and shared it with her best friend.",
        "At night the moon looked like a soft white boat in the sky.",
    ),
    "mid": (
        "After the rain, Leo followed a trail of snails across the garden path.",
        "Nina opened an old book and discovered a map to a hidden treehouse.",
        "The class planted seeds in cups and watched green shoots appear each morning.",
        "Omar told a joke so silly that even the quiet hamster seemed to laugh.",
    ),
    "big": (
        "Crossing the creek on slippery stones, Priya kept her eyes on the far bank and did not rush.",
        "When the power went out, the kids lit a lantern and took turns inventing a spooky-but-kind story.",
        "Jordan practiced the trumpet softly so the neighbors would hear music, not noise.",
        "A stray kite tangled in the oak, and together they coaxed it free with a long stick and patience.",
    ),
}


def _band(age: int) -> str:
    years = int(age) if age else DEFAULT_AGE
    if years <= 5:
        return "tiny"
    if years <= 8:
        return "small"
    if years <= 11:
        return "mid"
    return "big"


class ReadingPuzzle(Puzzle):
    def __init__(self):
        super().__init__(
            kind="reading",
            label="Reading",
            description="Read a short story out loud",
        )

    def start(self, age: int) -> PuzzleSession:
        years = int(age) if age else DEFAULT_AGE
        band = _band(years)
        story = random.choice(STORIES[band])
        reward = {"tiny": 60, "small": 90, "mid": 120, "big": 150}[band]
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
        }


register(ReadingPuzzle())

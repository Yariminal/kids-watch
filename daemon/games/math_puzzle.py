"""Age-banded arithmetic. Wrong answers get another try; no penalties."""

import random

from .base import Puzzle, PuzzleSession, register
from .earn import DEFAULT_AGE


def _band(age: int) -> str:
    years = int(age) if age else DEFAULT_AGE
    if years <= 5:
        return "tiny"
    if years <= 8:
        return "small"
    if years <= 11:
        return "mid"
    return "big"


def _make_question(age: int) -> tuple[str, str, int]:
    band = _band(age)
    if band == "tiny":
        a = random.randint(1, 5)
        b = random.randint(1, 5)
        return f"What is {a} + {b}?", str(a + b), 45
    if band == "small":
        if random.random() < 0.55:
            a = random.randint(2, 12)
            b = random.randint(1, 10)
            return f"What is {a} + {b}?", str(a + b), 60
        a = random.randint(6, 18)
        b = random.randint(1, min(9, a - 1))
        return f"What is {a} − {b}?", str(a - b), 60
    if band == "mid":
        choice = random.choice(("add", "sub", "mul"))
        if choice == "mul":
            a = random.randint(2, 9)
            b = random.randint(2, 9)
            return f"What is {a} × {b}?", str(a * b), 75
        if choice == "add":
            a = random.randint(10, 40)
            b = random.randint(5, 30)
            return f"What is {a} + {b}?", str(a + b), 75
        a = random.randint(15, 50)
        b = random.randint(3, min(20, a - 1))
        return f"What is {a} − {b}?", str(a - b), 75
    # big
    choice = random.choice(("mul", "div", "mix"))
    if choice == "mul":
        a = random.randint(6, 14)
        b = random.randint(3, 12)
        return f"What is {a} × {b}?", str(a * b), 90
    if choice == "div":
        b = random.randint(2, 9)
        q = random.randint(2, 12)
        a = b * q
        return f"What is {a} ÷ {b}?", str(q), 90
    a = random.randint(20, 80)
    b = random.randint(10, 40)
    return f"What is {a} + {b}?", str(a + b), 90


class MathPuzzle(Puzzle):
    def __init__(self):
        super().__init__(
            kind="math",
            label="Math",
            description="Quick number questions for your age",
        )

    def start(self, age: int) -> PuzzleSession:
        years = int(age) if age else DEFAULT_AGE
        prompt, answer, reward = _make_question(years)
        return PuzzleSession(
            kind=self.kind,
            prompt=prompt,
            secret={"answer": answer},
            reward_sec=reward,
            hint="Type the number. Close is ok — try again if you miss.",
            age=years,
        )

    def check(self, session: PuzzleSession, payload: dict) -> dict:
        raw = str(payload.get("text") or payload.get("answer") or "").strip()
        cleaned = "".join(ch for ch in raw if ch.isdigit() or ch == "-")
        expected = str(session.secret.get("answer") or "")
        if not cleaned:
            return {"ok": False, "message": "Type a number"}
        if cleaned == expected:
            return {"ok": True, "message": "Nice work!"}
        # Forgiving: accept the right value with a trailing space or word.
        digits = "".join(ch for ch in raw if ch.isdigit() or ch == "-")
        if digits == expected:
            return {"ok": True, "message": "Nice work!"}
        return {"ok": False, "message": "Not quite — try again"}


register(MathPuzzle())

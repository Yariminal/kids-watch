"""Arithmetic pitched at one age at a time. Wrong answers get another try; no penalties.

Every answer is a whole number, zero or more, of at most six digits, because
the panel's number pad has digits only.
"""

import random

from .base import Puzzle, PuzzleSession, register
from .earn import DEFAULT_AGE

_r = random.randint


def _add(low_a, high_a, low_b, high_b):
    def make():
        a, b = _r(low_a, high_a), _r(low_b, high_b)
        return f"What is {a} + {b}?", a + b
    return make


def _sub(low_a, high_a, low_b, high_b):
    """a − b with b kept below a, so the answer is never negative."""
    def make():
        a = _r(low_a, high_a)
        b = _r(low_b, max(low_b, min(high_b, a - 1)))
        return f"What is {a} − {b}?", a - b
    return make


def _times(firsts, low_b, high_b):
    def make():
        a, b = random.choice(firsts), _r(low_b, high_b)
        if random.random() < 0.5:
            a, b = b, a
        return f"What is {a} × {b}?", a * b
    return make


def _divide(low_b, high_b, low_q, high_q):
    def make():
        b, q = _r(low_b, high_b), _r(low_q, high_q)
        return f"What is {b * q} ÷ {b}?", q
    return make


def _after(low, high):
    def make():
        n = _r(low, high)
        return f"What number comes after {n}?", n + 1
    return make


def _before(low, high):
    def make():
        n = _r(low, high)
        return f"What number comes before {n}?", n - 1
    return make


def _missing_addend(low_a, high_a, high_total):
    def make():
        a = _r(low_a, high_a)
        total = _r(a + 1, high_total)
        return f"What number is missing? {a} + ? = {total}", total - a
    return make


def _missing_factor(low_a, high_a, low_q, high_q):
    def make():
        a, q = _r(low_a, high_a), _r(low_q, high_q)
        return f"What number is missing? {a} × ? = {a * q}", q
    return make


def _double(low, high):
    def make():
        n = _r(low, high)
        return f"What is double {n}?", 2 * n
    return make


def _half(low, high):
    def make():
        n = 2 * _r(low, high)
        return f"What is half of {n}?", n // 2
    return make


def _count_up(steps, low_start, high_start):
    def make():
        step = random.choice(steps)
        start = step * _r(low_start, high_start)
        shown = ", ".join(str(start + step * i) for i in range(3))
        return f"What comes next? {shown}, ?", start + step * 3
    return make


def _count_down(steps, low_start, high_start):
    def make():
        step = random.choice(steps)
        start = step * _r(low_start, high_start)
        shown = ", ".join(str(start - step * i) for i in range(3))
        return f"What comes next? {shown}, ?", start - step * 3
    return make


def _times_then(sign):
    def make():
        a, b = _r(3, 9), _r(3, 9)
        if sign == "+":
            c = _r(4, 20)
            return f"What is {a} × {b} + {c}?", a * b + c
        c = _r(2, min(20, a * b - 1))
        return f"What is {a} × {b} − {c}?", a * b - c
    return make


def _plus_times():
    a, b, c = _r(5, 30), _r(3, 9), _r(3, 9)
    return f"What is {a} + {b} × {c}?", a + b * c


def _minus_times():
    b, c = _r(3, 9), _r(2, 6)
    a = b * c + _r(1, 40)
    return f"What is {a} − {b} × {c}?", a - b * c


def _brackets():
    a, b, c = _r(4, 15), _r(3, 12), _r(3, 9)
    return f"What is ({a} + {b}) × {c}?", (a + b) * c


def _fraction_of():
    word, part = random.choice((("half", 2), ("a third", 3), ("a quarter", 4), ("a fifth", 5)))
    n = part * _r(6, 30)
    return f"What is {word} of {n}?", n // part


def _percent(percents):
    def make():
        p = random.choice(percents)
        # Every percent here is a multiple of 5, so a multiple of 20 divides clean.
        n = 20 * _r(2, 25)
        return f"What is {p}% of {n}?", n * p // 100
    return make


def _square(low, high):
    def make():
        n = _r(low, high)
        return f"What is {n} squared?", n * n
    return make


def _cube():
    n = _r(2, 6)
    return f"What is {n} cubed?", n ** 3


def _power_of_two():
    n = _r(4, 10)
    return f"What is 2 to the power of {n}?", 2 ** n


def _solve_plus():
    x, a = _r(6, 60), _r(8, 60)
    return f"x + {a} = {x + a}. What is x?", x


def _solve_times():
    x, a = _r(4, 15), _r(3, 12)
    return f"{a} × x = {a * x}. What is x?", x


def _solve_two_step():
    x, a, b = _r(3, 15), _r(2, 9), _r(3, 30)
    return f"{a} × x + {b} = {a * x + b}. What is x?", x


def _average():
    middle, up, down = _r(10, 40), _r(1, 8), _r(1, 8)
    numbers = [middle - down, middle + up, middle + down - up]
    random.shuffle(numbers)
    return f"What is the average of {numbers[0]}, {numbers[1]} and {numbers[2]}?", middle


# (oldest age this row is for, seconds earned, question makers)
LEVELS = (
    (4, 45, (_add(1, 3, 1, 3), _after(1, 9))),
    (5, 45, (_add(1, 5, 1, 5), _sub(2, 7, 1, 6), _after(6, 29), _before(2, 15))),
    (6, 60, (_add(3, 12, 2, 8), _sub(6, 14, 2, 12), _missing_addend(1, 8, 10), _double(2, 10))),
    (7, 60, (
        _add(14, 48, 4, 9), _sub(21, 50, 3, 9), _missing_addend(4, 14, 20),
        _count_up((2, 5, 10), 1, 5), _times((2, 5, 10), 2, 10),
    )),
    (8, 75, (
        _add(15, 58, 12, 40), _sub(40, 99, 12, 60), _times((2, 3, 4, 5, 10), 2, 10),
        _half(6, 40), _count_up((3, 4), 1, 6), _count_down((2, 5), 6, 10),
    )),
    (9, 75, (
        _times((3, 4, 6, 7, 8, 9), 3, 9), _divide(2, 9, 2, 10), _add(120, 480, 25, 95),
        _sub(120, 500, 15, 95), _missing_factor(3, 9, 2, 9),
    )),
    (10, 90, (
        _times_then("+"), _times_then("-"), _times((3, 4, 6, 7, 8, 9), 12, 30),
        _divide(3, 12, 4, 12), _add(200, 700, 110, 290), _sub(400, 900, 110, 350),
    )),
    (11, 90, (
        _plus_times, _times((4, 6, 7, 8, 9), 24, 75), _fraction_of, _divide(3, 9, 11, 25),
    )),
    (13, 105, (
        _percent((10, 20, 25, 50)), _square(4, 15), _brackets, _solve_plus, _solve_times,
        _times((11, 12, 13, 14, 15), 11, 19),
    )),
    (99, 120, (
        _solve_two_step, _percent((5, 15, 30, 40, 60, 75)), _power_of_two, _cube,
        _average, _square(12, 25), _minus_times,
    )),
)


def _level(age: int):
    years = int(age) if age else DEFAULT_AGE
    for oldest, reward, makers in LEVELS:
        if years <= oldest:
            return reward, makers
    return LEVELS[-1][1], LEVELS[-1][2]


def _make_question(age: int) -> tuple[str, str, int]:
    reward, makers = _level(age)
    prompt, answer = random.choice(makers)()
    return prompt, str(answer), reward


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
            hint="Type the number. Try again if you miss.",
            age=years,
        )

    def check(self, session: PuzzleSession, payload: dict) -> dict:
        raw = str(payload.get("text") or payload.get("answer") or "").strip()
        # Forgiving: the right digits count even with a stray space or word.
        cleaned = "".join(ch for ch in raw if ch.isdigit())
        expected = str(session.secret.get("answer") or "")
        if not cleaned:
            return {"ok": False, "message": "Type a number", "skip": True}
        if cleaned.lstrip("0") == expected.lstrip("0"):
            return {"ok": True, "message": "Nice work!"}
        return {"ok": False, "message": "Not quite — try again"}


register(MathPuzzle())

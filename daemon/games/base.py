"""Puzzle registry and shared session shape."""

from dataclasses import dataclass, field


@dataclass
class PuzzleSession:
    """One in-progress round. ``secret`` never leaves the daemon."""

    kind: str
    prompt: str
    secret: dict = field(default_factory=dict)
    reward_sec: int = 60
    hint: str = ""
    age: int = 7


@dataclass
class Puzzle:
    kind: str
    label: str
    description: str

    def start(self, age: int) -> PuzzleSession:
        raise NotImplementedError

    def check(self, session: PuzzleSession, payload: dict) -> dict:
        """Return {ok, message, transcript?, skip?}. skip marks a non-attempt."""
        raise NotImplementedError


_REGISTRY: dict[str, Puzzle] = {}


def register(puzzle: Puzzle):
    _REGISTRY[puzzle.kind] = puzzle
    return puzzle


def get(kind: str) -> Puzzle | None:
    return _REGISTRY.get(str(kind or ""))


def kinds() -> list[dict]:
    return [
        {"kind": p.kind, "label": p.label, "description": p.description}
        for p in _REGISTRY.values()
    ]


def start(kind: str, age: int, avoid=()) -> PuzzleSession:
    """Start a round. ``avoid`` holds recent prompts so a kid is not asked twice."""
    puzzle = get(kind)
    if puzzle is None:
        raise KeyError(kind)
    seen = set(avoid or ())
    session = puzzle.start(int(age))
    for _ in range(12):
        if session.prompt not in seen:
            break
        session = puzzle.start(int(age))
    return session


def check(session: PuzzleSession, payload: dict) -> dict:
    puzzle = get(session.kind)
    if puzzle is None:
        return {"ok": False, "message": "That game is gone"}
    return puzzle.check(session, payload or {})


def public_view(session: PuzzleSession | None, status: str = "idle", message: str = "") -> dict:
    if session is None:
        return {
            "kind": "",
            "prompt": "",
            "hint": "",
            "reward_sec": 0,
            "status": status or "idle",
            "message": message or "",
            "input": "",
        }
    puzzle = get(session.kind)
    return {
        "kind": session.kind,
        "label": puzzle.label if puzzle else session.kind,
        "prompt": session.prompt,
        "hint": session.hint,
        "reward_sec": int(session.reward_sec),
        "status": status or "playing",
        "message": message or "",
        "input": "speech" if session.kind == "reading" else "text",
    }

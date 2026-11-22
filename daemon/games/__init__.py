"""Learning mini-games kids can play while a video is being checked.

Register new puzzle kinds with ``register``. The daemon only talks to the
registry; each puzzle owns its prompts, checks, and reward size.
"""

from .base import Puzzle, PuzzleSession, register, get, kinds, start, check, public_view
from . import math_puzzle  # noqa: F401 — side-effect registration
from . import reading_puzzle  # noqa: F401 — side-effect registration
from .earn import (
    DEFAULT_AGE,
    MAX_EARNED_SEC,
    add_earned,
    earned_remaining,
    empty_game,
    reset_game,
)
from .stt import find_transcriber, record_audio, transcribe_file

__all__ = [
    "Puzzle",
    "PuzzleSession",
    "register",
    "get",
    "kinds",
    "start",
    "check",
    "public_view",
    "DEFAULT_AGE",
    "MAX_EARNED_SEC",
    "add_earned",
    "earned_remaining",
    "empty_game",
    "reset_game",
    "find_transcriber",
    "record_audio",
    "transcribe_file",
]

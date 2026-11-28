"""Earned watch time — separate from parent bonus_sec and from the wait clock."""

DEFAULT_AGE = 7
# Cap how much a kid can bank from games in one day.
MAX_EARNED_SEC = 30 * 60


def empty_game():
    return {
        "kind": "",
        "prompt": "",
        "hint": "",
        "reward_sec": 0,
        "status": "idle",
        "message": "",
        "input": "",
        "secret": {},
        "age": DEFAULT_AGE,
        "tries": 0,
        "kid": "",
    }


def reset_game(state):
    state["game"] = empty_game()
    return state


def earned_remaining(state):
    """Seconds of kid-earned time still sitting in the earned bank."""
    return max(0, int(state.get("earned_sec") or 0))


def add_earned(state, seconds):
    """Add earned watch seconds, capped for the day. Returns seconds actually added."""
    try:
        add = max(0, int(seconds))
    except (TypeError, ValueError):
        return 0
    if add <= 0:
        return 0
    current = int(state.get("earned_sec") or 0)
    room = max(0, MAX_EARNED_SEC - current)
    granted = min(add, room)
    state["earned_sec"] = current + granted
    if granted > 0:
        state["over_day"] = False
        state["lock_grace"] = 0
    return granted

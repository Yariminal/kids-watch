"""Screen-time and video-decision rules for Kids Watch.

This module does not touch the network, the session, or the disk. The daemon
and the tests both call it so a clock bug cannot lock the laptop by surprise.
"""

import hashlib
import hmac
import os
import re
import time

PIN_ROUNDS = 80_000
MAX_KIDS = 8
MAX_NAME = 24
LOCK_GRACE_SEC = 15
# A stall or a sleep must not be billed as screen time.
MAX_ELAPSED_SEC = 3
# A playing page with no YouTube id can be checked only this long. A game
# ad never grows an id, so the check ends instead of staying on "checking".
UNKNOWN_CHECK_SEC = 12
# The password box used to give up after this many seconds when a real lock
# never appeared. It now stays up until the password is entered, or Escape
# is pressed five times. Tests still wait past this so the clock cannot
# start on its own.
HANDOFF_WAIT_SEC = 10
# How long the watch page keeps saying whose turn just ended.
HANDOFF_NOTE_SEC = 60
# Learning games pitch their questions at the kid's age plus this many years.
SKILL_MIN = -2
SKILL_MAX = 3
SKILL_STREAK = 3
SKILL_STRUGGLE_TRIES = 3
GAME_RECENT = 6

# Board-game pieces. Order is the parent-row cycle. No separate color.
PAL_ITEMS = (
    "pawn",
    "football",
    "baseball",
    "basketball",
    "car",
    "unicorn",
    "tractor",
    "robot",
    "doll",
)

# Lesson controls a pal may point at once, the first time a kid meets them.
PAL_SEEN = ("pad", "check", "read", "games", "done")

# High-precision nets. The local model judges context. A match blocks when
# the child is younger than the age on the rule. 18 blocks every kid we allow.
RULES = (
    (18, re.compile(r"\b(?:porn|porno|xxx|nsfw|onlyfans|hentai)\b", re.I), "sexual content"),
    (18, re.compile(r"\b(?:fuck|fucking|motherfucker|cunt)\b", re.I), "strong language"),
    (18, re.compile(r"\b(?:suicide|kill myself|self[- ]harm|cut myself)\b", re.I), "self-harm"),
    (16, re.compile(r"\b(?:cocaine|heroin|meth|marijuana|weed|vodka|whiskey)\b", re.I), "drugs or alcohol"),
    (13, re.compile(r"\b(?:shit|bullshit|bitch|asshole)\b", re.I), "strong language"),
    (13, re.compile(r"\b(?:gore|gory|dismember|decapitat\w*)\b", re.I), "graphic violence"),
)

VIDEO_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:[^\"'\s]*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)
VTT_TIME = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->")
VTT_TAG = re.compile(r"<[^>]+>")


class CommandError(Exception):
    pass


def default_config():
    return {
        "version": 1,
        "pin": None,
        "kids": [],
        "daily_minutes": 90,
        "turn_minutes": 30,
        "moderator": True,
        "enforce_time": True,
        "enforce_video": True,
        "judge": "youngest",
        "allowed_videos": [],
        # Short pose changes on the kid pages. Missing means on.
        "pal_motion": True,
        # Ask for the parent PIN when a turn runs out. Missing means on.
        # The day's lock is separate and still uses the real lock screen.
        "turn_lock": True,
    }


def default_state(now):
    return {
        "day": _day(now),
        "daily_used": 0,
        "turn_used": 0,
        "bonus_sec": 0,
        # Kid-earned watch time from learning games. Separate from parent
        # bonus_sec and from the video-check wait — still extends the day budget.
        "earned_sec": 0,
        "active_kid": "",
        "over_day": False,
        "lock_grace": 0,
        "prev_day_remaining": None,
        "prev_turn_remaining": None,
        "playing": False,
        "player": "",
        "needs_check": False,
        # When a playing page has no YouTube id yet. Cleared once an id
        # arrives, the page is left, or the check gives up.
        "unknown_since": 0,
        "unknown_gave_up": False,
        "held_id": "",
        "held_player": "",
        "live_player": "",
        "live_playing": False,
        "live_title": "",
        # True when the playing page might be a YouTube video. A known
        # non-video page sets this false so the question box stays down.
        "live_youtube": True,
        "challenge": "",
        "challenge_id": "",
        "challenge_until": 0,
        "challenge_nonce": 0,
        "challenge_playing": False,
        # Set when the kid leaves, or when a check gives up. The same page
        # does not open the question box again.
        "challenge_dismissed": "",
        "session_locked": False,
        "announced": "",
        "decisions": {},
        "video": _empty_video(),
        "recent": [],
        "game": _empty_game(),
        "handoff": _empty_handoff(),
        # Per kid and game: how far above or below their age the questions sit.
        # This is not cleared at midnight.
        "skill": {},
        # One question level per kid, as years above or below their age.
        # The copy on the kid in config is the one that is kept.
        "question_level": {},
        "question_streak": {},
        "level_offer": "",
        "game_recent": [],
    }


def _empty_handoff():
    return {"from": "", "to": "", "pending": False, "seen_lock": False, "wait": 0}


def _empty_video():
    return {
        "id": "",
        "title": "",
        "status": "idle",
        "reason": "",
        "min_age": None,
        "by": "",
        "transcript": False,
    }


def _empty_game():
    return {
        "kind": "",
        "prompt": "",
        "hint": "",
        "reward_sec": 0,
        "status": "idle",
        "message": "",
        "input": "",
        "secret": {},
        "age": 7,
        "tries": 0,
        "kid": "",
    }


def _day(now):
    return now.strftime("%Y-%m-%d")


def clean_name(name):
    text = re.sub(r"\s+", " ", str(name or "")).strip()
    text = re.sub(r"[<>&%]", "", text)
    return text[:MAX_NAME].strip()


def slug(name, existing):
    base = re.sub(r"[^a-z0-9]+", "", clean_name(name).lower())[:16] or "kid"
    taken = set(existing)
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def hash_pin(pin):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), salt, PIN_ROUNDS)
    return {"salt": salt.hex(), "hash": digest.hex(), "rounds": PIN_ROUNDS}


def pin_ok(pin, record):
    if not record or not isinstance(pin, str):
        return False
    try:
        salt = bytes.fromhex(record["salt"])
        rounds = int(record.get("rounds") or PIN_ROUNDS)
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, rounds)
    except (KeyError, ValueError):
        return False
    return hmac.compare_digest(digest.hex(), str(record.get("hash") or ""))


def pin_is_set(config):
    return bool(config.get("pin"))


def require_pin(config, pin):
    if not pin_is_set(config):
        raise CommandError("Set a parent PIN first")
    if not pin_ok(pin, config.get("pin")):
        raise CommandError("Wrong PIN")


def valid_pin(pin):
    return bool(re.fullmatch(r"\d{4,8}", str(pin or "")))


def set_pin(config, current, new):
    if not valid_pin(new):
        raise CommandError("PIN must be 4 to 8 digits")
    if pin_is_set(config):
        require_pin(config, current)
    config["pin"] = hash_pin(new)
    return config


def add_kid(config, pin, name, age):
    require_pin(config, pin)
    cleaned = clean_name(name)
    if not cleaned:
        raise CommandError("Enter a name")
    try:
        years = int(age)
    except (TypeError, ValueError):
        raise CommandError("Age must be a number")
    if years < 1 or years > 17:
        raise CommandError("Age must be from 1 to 17")
    kids = list(config.get("kids") or [])
    if len(kids) >= MAX_KIDS:
        raise CommandError("Eight kids is the limit")
    kids.append({
        "id": slug(cleaned, [k["id"] for k in kids]),
        "name": cleaned,
        "age": years,
        "shape": next_pal(kids),
        "question_level": 0,
    })
    config["kids"] = kids
    return config


def remove_kid(config, pin, kid_id):
    require_pin(config, pin)
    kids = [k for k in config.get("kids") or [] if k["id"] != kid_id]
    if len(kids) == len(config.get("kids") or []):
        raise CommandError("That kid is not on the list")
    config["kids"] = kids
    return config


def set_kid_age(config, pin, kid_id, age):
    require_pin(config, pin)
    try:
        years = int(age)
    except (TypeError, ValueError):
        raise CommandError("Age must be a number")
    if years < 1 or years > 17:
        raise CommandError("Age must be from 1 to 17")
    found = False
    for kid in config.get("kids") or []:
        if kid["id"] == kid_id:
            kid["age"] = years
            found = True
    if not found:
        raise CommandError("That kid is not on the list")
    return config


def default_pal(kid_id):
    """Stable piece for a kid who has never been given one."""
    digest = hashlib.sha256(str(kid_id or "").encode()).digest()
    return PAL_ITEMS[digest[0] % len(PAL_ITEMS)]


def pal_item(kid):
    kid = kid or {}
    shape = str(kid.get("shape") or "")
    if shape in PAL_ITEMS:
        return shape
    return default_pal(kid.get("id"))


def next_pal(kids):
    """First piece none of these kids is already using."""
    used = {pal_item(kid) for kid in kids or []}
    for name in PAL_ITEMS:
        if name not in used:
            return name
    return PAL_ITEMS[len(kids or []) % len(PAL_ITEMS)]


def set_kid_pal(config, pin, kid_id, part, step=1):
    """Cycle one kid's piece. Step is +1 or -1."""
    require_pin(config, pin)
    if part != "shape":
        raise CommandError("Choose a piece")
    try:
        delta = int(step)
    except (TypeError, ValueError):
        raise CommandError("Enter a number")
    if delta == 0:
        delta = 1
    found = False
    for kid in config.get("kids") or []:
        if kid["id"] != kid_id:
            continue
        current = pal_item(kid)
        index = PAL_ITEMS.index(current)
        kid["shape"] = PAL_ITEMS[(index + delta) % len(PAL_ITEMS)]
        found = True
    if not found:
        raise CommandError("That kid is not on the list")
    return config


def mark_pal_seen(state, kid_id, control):
    """Remember that this kid has met one lesson control. Nothing else changes."""
    control = str(control or "")
    if control not in PAL_SEEN:
        raise CommandError("Unknown control")
    kid_id = str(kid_id or "")
    if not kid_id:
        raise CommandError("Add a kid first")
    book = state.get("pal_intro")
    if not isinstance(book, dict):
        book = {}
    have = [item for item in (book.get(kid_id) or []) if item in PAL_SEEN]
    if control not in have:
        have.append(control)
    book[kid_id] = have
    state["pal_intro"] = book
    return state


def pal_motion_on(config):
    if not isinstance(config, dict) or "pal_motion" not in config:
        return True
    return bool(config.get("pal_motion"))


def set_number(config, pin, key, value, low, high):
    require_pin(config, pin)
    if key not in ("daily_minutes", "turn_minutes"):
        raise CommandError("Unknown setting")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise CommandError("Enter a number")
    if number < low or number > high:
        raise CommandError(f"Must be from {low} to {high}")
    config[key] = number
    return config


def set_choice(config, pin, key, value):
    require_pin(config, pin)
    if key in ("moderator", "enforce_time", "enforce_video", "pal_motion", "turn_lock"):
        config[key] = str(value).lower() in ("1", "true", "yes", "on")
        return config
    if key == "judge":
        if value not in ("youngest", "active"):
            raise CommandError("Choose youngest or active")
        config["judge"] = value
        return config
    raise CommandError("Unknown setting")


def add_time(config, state, pin, minutes):
    require_pin(config, pin)
    try:
        number = int(minutes)
    except (TypeError, ValueError):
        raise CommandError("Enter a number of minutes")
    if number < 1 or number > 180:
        raise CommandError("Add between 1 and 180 minutes")
    state["bonus_sec"] = int(state.get("bonus_sec") or 0) + number * 60
    state["over_day"] = False
    state["lock_grace"] = 0
    return config, state


def allow_video(config, pin, video_id):
    require_pin(config, pin)
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(video_id or "")):
        raise CommandError("That is not a video id")
    allowed = list(config.get("allowed_videos") or [])
    if video_id not in allowed:
        allowed.append(video_id)
    config["allowed_videos"] = allowed[-200:]
    return config


def end_turn(config, state):
    kids = config.get("kids") or []
    if len(kids) < 2:
        return state
    before = active_kid(config, state)
    state["active_kid"] = _next_kid_id(kids, state.get("active_kid"))
    state["turn_used"] = 0
    state["prev_turn_remaining"] = None
    handoff = _empty_handoff()
    handoff["from"] = before["id"] if before else ""
    handoff["to"] = state["active_kid"]
    state["handoff"] = handoff
    return state


def turn_lock_on(config):
    if not isinstance(config, dict) or "turn_lock" not in config:
        return True
    return bool(config.get("turn_lock"))


def handoff_pending(state):
    """True while the next kid's clock waits on the password box."""
    handoff = state.get("handoff")
    return isinstance(handoff, dict) and bool(handoff.get("pending"))


def release_handoff(config, state, announce=True):
    """Clear a waiting turn. The next tick starts that kid's clock."""
    handoff = state.get("handoff")
    if not isinstance(handoff, dict) or not handoff.get("pending"):
        return []
    handoff["pending"] = False
    handoff["seen_lock"] = False
    handoff["wait"] = 0
    if not announce:
        return []
    kid = active_kid(config, state)
    if not kid:
        return []
    return [{
        "type": "notify",
        "title": f"{kid['name']}'s turn",
        "body": "The clock starts now.",
        "critical": False,
    }]


def accept_handoff_password(config, state, pin):
    """The password is the parent PIN. A wrong one leaves the box up."""
    if not handoff_pending(state):
        raise CommandError("No turn is waiting")
    if not pin_ok(pin, config.get("pin")):
        raise CommandError("Wrong password")
    return release_handoff(config, state)


def next_kid(config, state):
    kids = config.get("kids") or []
    if len(kids) < 2:
        return None
    wanted = _next_kid_id(kids, (active_kid(config, state) or {}).get("id"))
    for kid in kids:
        if kid["id"] == wanted:
            return kid
    return None


def handoff_from_name(config, state):
    """Name of the kid whose turn just ended, for the first minute after it."""
    handoff = state.get("handoff")
    if not isinstance(handoff, dict) or not handoff.get("from"):
        return ""
    if handoff.get("to") != state.get("active_kid"):
        return ""
    if not handoff.get("pending") and int(state.get("turn_used") or 0) >= HANDOFF_NOTE_SEC:
        return ""
    for kid in config.get("kids") or []:
        if kid["id"] == handoff["from"]:
            return kid["name"]
    return ""


def _settle_handoff(config, state, known, locked, elapsed):
    """Keep the next clock waiting until the password box is cleared.

    A real session lock does not start the clock, and time passing does
    not either. Turning the gate off does. An unknown session keeps waiting.
    """
    del elapsed
    handoff = state.get("handoff")
    if not isinstance(handoff, dict) or not handoff.get("pending"):
        return []
    if not known:
        return []
    if turn_lock_on(config):
        return []
    return release_handoff(config, state, announce=not locked)


def judge_age(config, state):
    kids = config.get("kids") or []
    if not kids:
        return None
    if config.get("judge") == "active":
        kid = active_kid(config, state)
        return int(kid["age"]) if kid else int(kids[0]["age"])
    return min(int(k["age"]) for k in kids)


def active_kid(config, state):
    kids = config.get("kids") or []
    if not kids:
        return None
    wanted = state.get("active_kid")
    for kid in kids:
        if kid["id"] == wanted:
            return kid
    return kids[0]


def armed(config):
    return pin_is_set(config) and len(config.get("kids") or []) > 0


def day_budget(config, state):
    minutes = int(config.get("daily_minutes") or 0)
    if minutes <= 0:
        return None
    return (
        minutes * 60
        + int(state.get("bonus_sec") or 0)
        + int(state.get("earned_sec") or 0)
    )


def day_remaining(config, state):
    budget = day_budget(config, state)
    if budget is None:
        return None
    return budget - int(state.get("daily_used") or 0)


def turn_remaining(config, state):
    minutes = int(config.get("turn_minutes") or 0)
    if minutes <= 0 or len(config.get("kids") or []) < 2:
        return None
    return minutes * 60 - int(state.get("turn_used") or 0)


def _next_kid_id(kids, current):
    ids = [k["id"] for k in kids]
    if current not in ids:
        return ids[0]
    return ids[(ids.index(current) + 1) % len(ids)]


def _ensure_kid(config, state):
    kids = config.get("kids") or []
    if not kids:
        state["active_kid"] = ""
        return state
    ids = [k["id"] for k in kids]
    if state.get("active_kid") not in ids:
        state["active_kid"] = ids[0]
        state["turn_used"] = 0
        state["prev_turn_remaining"] = None
        state["handoff"] = _empty_handoff()
    bind_question_levels(config, state)
    return state


def decorate(config, state, now_epoch, counting):
    kid = active_kid(config, state)
    view = dict(state)
    view["updated_at"] = now_epoch
    view["counting"] = counting
    view["armed"] = armed(config)
    view["pin_set"] = pin_is_set(config)
    shown = []
    for k in config.get("kids") or []:
        shown.append({
            "id": k["id"],
            "name": k["name"],
            "age": int(k["age"]),
            "shape": pal_item(k),
            "question_level": question_offset(state, k["id"]),
        })
    view["kids"] = shown
    view["kid_count"] = len(shown)
    view["active_kid_name"] = kid["name"] if kid else ""
    view["active_kid_age"] = int(kid["age"]) if kid else None
    view["active_kid_shape"] = pal_item(kid) if kid else ""
    view["active_question_level"] = question_offset(state, kid["id"]) if kid else 0
    view["level_offer"] = bool(
        kid and str(state.get("level_offer") or "") == str(kid.get("id") or "")
    )
    view["pal_motion"] = pal_motion_on(config)
    upcoming = next_kid(config, state)
    view["next_kid_name"] = upcoming["name"] if upcoming else ""
    view["next_kid_shape"] = pal_item(upcoming) if upcoming else ""
    view["turn_lock"] = turn_lock_on(config)
    view["handoff_pending"] = handoff_pending(state)
    view["handoff_from_name"] = handoff_from_name(config, state)
    view["judge_age"] = judge_age(config, state)
    view["judge"] = config.get("judge") or "youngest"
    view["daily_minutes"] = int(config.get("daily_minutes") or 0)
    view["turn_minutes"] = int(config.get("turn_minutes") or 0)
    view["moderator"] = bool(config.get("moderator"))
    view["enforce_time"] = bool(config.get("enforce_time"))
    view["enforce_video"] = bool(config.get("enforce_video"))
    view["remaining_day"] = day_remaining(config, state)
    view["remaining_turn"] = turn_remaining(config, state)
    view["over_day"] = bool(state.get("over_day"))
    view["bonus_sec"] = int(state.get("bonus_sec") or 0)
    view["earned_sec"] = int(state.get("earned_sec") or 0)
    book = state.get("pal_intro") if isinstance(state.get("pal_intro"), dict) else {}
    seen = book.get(kid["id"]) if kid else []
    view["pal_seen"] = [item for item in (seen or []) if item in PAL_SEEN]
    view["video_fullscreen"] = bool(state.get("video_fullscreen"))
    view["game"] = public_game(state.get("game"))
    view["game_kinds"] = game_kinds_public()
    return view


def public_game(game):
    """Strip the answer/secret before the panel reads state.json."""
    raw = game if isinstance(game, dict) else _empty_game()
    return {
        "kind": str(raw.get("kind") or ""),
        "prompt": str(raw.get("prompt") or ""),
        "hint": str(raw.get("hint") or ""),
        "reward_sec": int(raw.get("reward_sec") or 0),
        "status": str(raw.get("status") or "idle"),
        "message": str(raw.get("message") or ""),
        "input": str(raw.get("input") or ""),
        "age": int(raw.get("age") or 7),
    }


def game_kinds_public():
    try:
        from games import kinds
        return kinds()
    except Exception:
        return [
            {"kind": "math", "label": "Math", "description": "Quick number questions"},
            {"kind": "reading", "label": "Reading", "description": "Read a short story out loud"},
        ]


def session_from_game(game):
    """Rebuild a PuzzleSession from internal game state."""
    from games.base import PuzzleSession
    raw = game if isinstance(game, dict) else {}
    if not raw.get("kind"):
        return None
    return PuzzleSession(
        kind=str(raw["kind"]),
        prompt=str(raw.get("prompt") or ""),
        secret=dict(raw.get("secret") or {}),
        reward_sec=int(raw.get("reward_sec") or 60),
        hint=str(raw.get("hint") or ""),
        age=int(raw.get("age") or 7),
    )


def store_game_session(state, session, status="playing", message=""):
    from games.base import public_view
    old = state.get("game") if isinstance(state.get("game"), dict) else {}
    # The same round keeps its count of misses and who is playing it.
    same = old.get("kind") == session.kind and old.get("prompt") == session.prompt
    view = public_view(session, status=status, message=message)
    state["game"] = {
        **view,
        "secret": dict(session.secret),
        "age": int(session.age),
        "tries": int(old.get("tries") or 0) if same else 0,
        "eased": bool(old.get("eased")) if same else False,
        "kid": str(old.get("kid") or "") if same else "",
    }
    return state


def _skill(state, kid_id, kind):
    table = state.get("skill")
    if not isinstance(table, dict):
        table = {}
        state["skill"] = table
    kid = table.get(str(kid_id or ""))
    if not isinstance(kid, dict):
        kid = {}
        table[str(kid_id or "")] = kid
    entry = kid.get(kind)
    if not isinstance(entry, dict):
        entry = {"offset": 0, "streak": 0}
        kid[kind] = entry
    return entry


def _clamp_offset(value):
    try:
        offset = int(value)
    except (TypeError, ValueError):
        offset = 0
    return max(SKILL_MIN, min(SKILL_MAX, offset))


def _level_table(state):
    table = state.get("question_level")
    if not isinstance(table, dict):
        table = {}
        state["question_level"] = table
    return table


def _streak_table(state):
    table = state.get("question_streak")
    if not isinstance(table, dict):
        table = {}
        state["question_streak"] = table
    return table


def bind_question_levels(config, state):
    """Copy each kid's saved level into state, and write a new level back onto the kid."""
    table = _level_table(state)
    for kid in config.get("kids") or []:
        kid_id = str(kid.get("id") or "")
        if not kid_id:
            continue
        if "question_level" in kid:
            table[kid_id] = _clamp_offset(kid.get("question_level"))
        else:
            table[kid_id] = _clamp_offset(table.get(kid_id, 0))
        kid["question_level"] = table[kid_id]
    return state


def question_offset(state, kid_id):
    return _clamp_offset(_level_table(state).get(str(kid_id or ""), 0))


def _write_offset(state, kid_id, offset, config=None):
    kid_id = str(kid_id or "")
    offset = _clamp_offset(offset)
    if kid_id:
        _level_table(state)[kid_id] = offset
    if config is not None and kid_id:
        for kid in config.get("kids") or []:
            if str(kid.get("id") or "") == kid_id:
                kid["question_level"] = offset
    return offset


def game_level(state, kid_id, kind, age):
    """The age the next question uses: this kid's age plus the level saved on them.

    Math, reading, and the video-check questions share that one level.
    """
    try:
        years = int(age)
    except (TypeError, ValueError):
        years = 7
    return max(3, min(17, years + question_offset(state, kid_id)))


def note_game_result(state, kid_id, kind, tries, config=None):
    """An easy run asks before questions get harder. A hard round gets easier.

    tries is how many misses this round took. One or two misses stay on the
    same level. The level is not raised here; the kid is asked first.
    kind is unused: one level belongs to the kid, not to one subject.
    """
    kid_id = str(kid_id or "")
    if not kid_id:
        return state
    misses = max(0, int(tries or 0))
    streaks = _streak_table(state)
    try:
        streak = int(streaks.get(kid_id) or 0)
    except (TypeError, ValueError):
        streak = 0
    offset = question_offset(state, kid_id)
    offer = str(state.get("level_offer") or "")
    if misses == 0:
        streak += 1
        if streak >= SKILL_STREAK and offer != kid_id and offset < SKILL_MAX:
            state["level_offer"] = kid_id
            streak = 0
    else:
        streak = 0
        if offer == kid_id:
            state["level_offer"] = ""
        if misses >= SKILL_STRUGGLE_TRIES:
            _write_offset(state, kid_id, offset - 1, config)
    streaks[kid_id] = streak
    return state


def accept_level_up(config, state, kid_id):
    """The kid said yes to a harder question. Only a pending ask counts."""
    kid_id = str(kid_id or "")
    if not kid_id or str(state.get("level_offer") or "") != kid_id:
        return state
    _write_offset(state, kid_id, question_offset(state, kid_id) + 1, config)
    state["level_offer"] = ""
    _streak_table(state)[kid_id] = 0
    return state


def decline_level_up(state, kid_id):
    """The kid wants to stay. Another easy run can ask again."""
    kid_id = str(kid_id or "")
    if str(state.get("level_offer") or "") == kid_id:
        state["level_offer"] = ""
    if kid_id:
        _streak_table(state)[kid_id] = 0
    return state


def remember_prompt(state, prompt):
    """Keep the last few prompts so the next round is a different one."""
    recent = [p for p in (state.get("game_recent") or []) if isinstance(p, str)]
    if prompt:
        recent.append(str(prompt))
    state["game_recent"] = recent[-GAME_RECENT:]
    return state


def listen_seconds(prompt):
    """How long to record a kid reading this aloud. Slow readers get room."""
    words = len(str(prompt or "").split())
    return max(8, min(30, 5 + words))


def clear_game(state, message=""):
    state["game"] = _empty_game()
    if message:
        state["game"]["message"] = message
        state["game"]["status"] = "idle"
    return state


def apply_game_reward(state, reward_sec):
    """Bank earned seconds. Returns how many were actually added."""
    from games.earn import add_earned
    return add_earned(state, reward_sec)


def page_url_is_other(url):
    """True when a page address is present and it is not a YouTube video."""
    text = str(url or "").strip().lower()
    if not text:
        return False
    if parse_video_id(text):
        return False
    return "youtube.com" not in text and "youtu.be" not in text


def _not_a_video_page(youtube_open, live):
    """A browser is playing something that is not a YouTube video."""
    if page_url_is_other((live or {}).get("url")):
        return True
    if on_game_page(live, None, None, None):
        return True
    return not youtube_open


def _game_text(text):
    """Poki's own page title ends in "| Poki". An ad title does not."""
    folded = str(text or "").strip().lower()
    if not folded:
        return False
    if "poki.com" in folded:
        return True
    return folded.endswith("| poki") or "| poki -" in folded


def on_game_page(live, video, windows, active=None):
    """True when the page on screen is a game, including while an ad plays.

    The ad can change the player title and can even be a YouTube file.
    The tab is still the game, so it is not a video check. A YouTube
    watch page in front is not a game, even if a game is open behind it.
    """
    live = live or {}
    if _game_text(live.get("url")) or _game_text(live.get("title")):
        return True
    if isinstance(video, dict) and (_game_text(video.get("title")) or _game_text(video.get("url"))):
        return True
    if _is_browser_window(active) and _game_text(active.get("title")):
        return True
    browsers = [window for window in (windows or []) if _is_browser_window(window)]
    if browsers and all(_game_text(window.get("title")) for window in browsers) and not any(
        _window_is_youtube(window) for window in browsers
    ):
        return True
    return False


def _clear_challenge(state):
    state["challenge"] = ""
    state["challenge_id"] = ""
    state["challenge_until"] = 0
    return state


def _playback_identity(state, video_id=None):
    """Id, title, and player for the page that is up. The id may be empty."""
    if video_id is None:
        video = state.get("video") if isinstance(state.get("video"), dict) else {}
        video_id = video.get("id") or ""
    video = state.get("video") if isinstance(state.get("video"), dict) else {}
    title = str(state.get("live_title") or video.get("title") or "")
    player = str(state.get("live_player") or state.get("held_player") or state.get("player") or "")
    return str(video_id or ""), title, player


def _remember_page(state):
    """Remember the page that was left. A video id is not required."""
    video_id, title, player = _playback_identity(state)
    state["challenge_dismissed"] = {
        "id": video_id,
        "title": title,
        "player": player,
        "blank": not video_id and not title,
    }
    return state


def _dismissal_record(raw):
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or not raw:
        return None
    if raw.startswith("id:"):
        return {"id": raw[3:], "title": "", "player": "", "blank": False}
    if raw.startswith("title:"):
        return {"id": "", "title": raw[6:], "player": "", "blank": False}
    # "unknown" and anything else: a page we could not name.
    return {"id": "", "title": "", "player": "", "blank": True}


def _dismissal_covers(state, video_id):
    """True when this playback is the page that was already left.

    The page does not have to be a YouTube video. A title or the browser
    that is playing is enough, and a video id that shows up later for that
    same title is still the same page.
    """
    record = _dismissal_record(state.get("challenge_dismissed"))
    if record is None:
        return False
    cur_id, cur_title, cur_player = _playback_identity(state, video_id)
    stored_id = str(record.get("id") or "")
    stored_title = str(record.get("title") or "")
    stored_player = str(record.get("player") or "")
    if stored_id and cur_id == stored_id:
        return True
    if stored_title and cur_title == stored_title:
        return True
    blank = bool(record.get("blank")) or (not stored_id and not stored_title)
    if not blank:
        if cur_id and stored_id and cur_id != stored_id:
            return False
        if cur_title and stored_title and cur_title != stored_title:
            return False
        # A tick with no id and no title is not proof of a new page.
        return True
    # Nothing named the page when it was left.
    if not cur_id:
        if cur_title and not stored_title:
            record["title"] = cur_title
            record["blank"] = False
            state["challenge_dismissed"] = record
        return True
    same_player = bool(stored_player) and cur_player == stored_player
    if same_player and (not cur_title or not stored_title or cur_title == stored_title):
        record["id"] = cur_id
        if cur_title:
            record["title"] = cur_title
        record["blank"] = False
        state["challenge_dismissed"] = record
        return True
    if stored_title and cur_title == stored_title:
        return True
    return False


def _play_expired(state):
    if (state.get("challenge") or "") != "play":
        return False
    deadline = float(state.get("challenge_until") or 0)
    return deadline > 0 and time.time() >= deadline


def _end_idless_check_if_due(state, now=None):
    """End a check that still has no YouTube id after a short wait."""
    video = state.get("video") if isinstance(state.get("video"), dict) else {}
    if video.get("id") or video.get("status") != "checking":
        return False
    now = time.time() if now is None else float(now)
    started = float(state.get("unknown_since") or 0)
    if started <= 0:
        state["unknown_since"] = now
        return False
    if now - started < UNKNOWN_CHECK_SEC:
        return False
    finish_idless_check(state)
    return True


def finish_idless_check(state):
    """A check with no YouTube id is over. It must not stay on checking."""
    state["unknown_gave_up"] = True
    state["unknown_since"] = 0
    video = state.get("video") if isinstance(state.get("video"), dict) else _empty_video()
    if not video.get("id") and video.get("status") == "checking":
        video["status"] = "idle"
        video["reason"] = ""
        state["video"] = video
    state["needs_check"] = False
    if (state.get("challenge") or "") == "play" and not (state.get("challenge_id") or ""):
        _clear_challenge(state)
    return state


def _abandon_open_check(state):
    """Stop questions on a check that did not finish. A block stays blocked."""
    video = state.get("video") if isinstance(state.get("video"), dict) else _empty_video()
    if video.get("status") == "checking":
        video["status"] = "idle"
        video["reason"] = ""
        state["video"] = video
    state["needs_check"] = False
    state["held_id"] = ""
    state["held_player"] = ""
    return _clear_challenge(state)


def dismiss_challenge(state):
    """Close the question box. The same page does not open it again.

    The page may be a site that was never a video. Title and player are
    enough to recognise it when there is no video id.
    """
    _remember_page(state)
    return _abandon_open_check(state)


def release_stuck_quiz(state):
    """Drop a question box that was still up when the daemon last stopped.

    The same page does not start that quiz again after a reboot. A later,
    different video can still be checked. Learning-game earnings stay.
    """
    video = state.get("video") if isinstance(state.get("video"), dict) else {}
    phase = state.get("challenge") or ""
    stuck = phase == "play" or video.get("status") == "checking"
    if phase in ("play", "ok", "nok"):
        _clear_challenge(state)
    if not stuck:
        return state
    _remember_page(state)
    if video.get("status") == "checking":
        video["status"] = "idle"
        video["reason"] = ""
        state["video"] = video
    state["needs_check"] = False
    state["held_id"] = ""
    state["held_player"] = ""
    return state


def _open_challenge(state, phase, video_id, seconds):
    """Show the question box, or the OK / NOK card, for this video."""
    video_id = video_id or ""
    previous = (state.get("challenge") or "", state.get("challenge_id") or "")
    state["challenge"] = phase
    state["challenge_id"] = video_id
    state["challenge_until"] = time.time() + seconds
    if previous != (phase, video_id):
        state["challenge_nonce"] = int(state.get("challenge_nonce") or 0) + 1
    return state


def _sync_challenge(state, status, video_id):
    """Turn a finished check into OK or NOK, then let the card time out."""
    phase = state.get("challenge") or ""
    cid = state.get("challenge_id") or ""
    if phase == "play" and status in ("ok", "blocked") and video_id and cid == video_id:
        return _open_challenge(state, "ok" if status == "ok" else "nok", video_id, 8)
    if phase in ("ok", "nok") and time.time() >= float(state.get("challenge_until") or 0):
        state["challenge"] = ""
        state["challenge_id"] = ""
        state["challenge_until"] = 0
    return state


def apply_tick(config, state, signals, now, elapsed):
    """Advance one tick. signals is {locked, idle} or None when unknown."""
    effects = []
    elapsed = max(0, min(MAX_ELAPSED_SEC, int(elapsed)))
    day = _day(now)
    if state.get("day") != day:
        state["day"] = day
        state["daily_used"] = 0
        state["turn_used"] = 0
        state["bonus_sec"] = 0
        state["earned_sec"] = 0
        state["over_day"] = False
        state["lock_grace"] = 0
        state["prev_day_remaining"] = None
        state["prev_turn_remaining"] = None
        state["game"] = _empty_game()
        state["handoff"] = _empty_handoff()
        state["challenge"] = ""
        state["challenge_id"] = ""
        state["challenge_until"] = 0
        state["announced"] = ""

    _ensure_kid(config, state)
    is_armed = armed(config)
    known = isinstance(signals, dict)
    locked = bool(known and signals.get("locked"))
    idle = bool(known and signals.get("idle"))
    effects.extend(_settle_handoff(config, state, known, locked, elapsed))
    # Between turns nobody's clock runs.
    holding = handoff_pending(state)
    remaining_before = day_remaining(config, state)
    over = remaining_before is not None and remaining_before <= 0
    counting = bool(
        is_armed and known and not locked and not idle and not over and not holding and elapsed > 0
    )

    if counting:
        state["daily_used"] = int(state.get("daily_used") or 0) + elapsed
        if len(config.get("kids") or []) > 1 and int(config.get("turn_minutes") or 0) > 0:
            state["turn_used"] = int(state.get("turn_used") or 0) + elapsed

    if (
        counting
        and not over
        and len(config.get("kids") or []) > 1
        and int(config.get("turn_minutes") or 0) > 0
        and int(state.get("turn_used") or 0) >= int(config["turn_minutes"]) * 60
    ):
        before = active_kid(config, state)
        state = end_turn(config, state)
        nxt = active_kid(config, state)
        day_left = day_remaining(config, state)
        day_done = day_left is not None and day_left <= 0
        if nxt and turn_lock_on(config) and not day_done:
            # A turn ending is not the day ending. The password box waits
            # for the parent PIN. The next kid's clock starts when it clears.
            state["handoff"]["pending"] = True
            effects.append({
                "type": "notify",
                "title": f"{before['name']}'s turn is over" if before else "This turn is over",
                "body": f"Enter the password to start {nxt['name']}'s turn.",
                "critical": True,
            })
            if state.get("playing") or state.get("live_playing"):
                effects.append({
                    "type": "pause",
                    "player": state.get("player") or state.get("live_player") or "",
                })
        elif nxt:
            effects.append({
                "type": "notify",
                "title": "Next turn",
                "body": f"{nxt['name']}'s turn",
                "critical": False,
            })

    remaining = day_remaining(config, state)
    over_now = remaining is not None and remaining <= 0
    just_over = over_now and not state.get("over_day")
    state["over_day"] = over_now

    if is_armed and config.get("enforce_time") and over_now and known:
        if just_over:
            effects.append({
                "type": "notify",
                "title": "Screen time is over for today",
                "body": "Ask a parent to add more time.",
                "critical": True,
            })
            if not locked:
                effects.append({"type": "lock"})
            state["lock_grace"] = 0
        elif not locked:
            state["lock_grace"] = int(state.get("lock_grace") or 0) + elapsed
            if state["lock_grace"] >= LOCK_GRACE_SEC:
                effects.append({"type": "lock"})
                state["lock_grace"] = 0
        else:
            state["lock_grace"] = 0
    else:
        state["lock_grace"] = 0

    _warn_crossing(effects, state, "prev_day_remaining", remaining, (
        (300, "5 minutes of screen time left", False),
        (60, "1 minute of screen time left", False),
    ))
    turn_left = turn_remaining(config, state)
    _warn_crossing(effects, state, "prev_turn_remaining", turn_left, (
        (60, "1 minute left in this turn", False),
    ))

    video = state.get("video") or _empty_video()
    video_id = video.get("id") or ""
    live_title = state.get("live_title") or ""
    # A question round has a deadline. When it passes, stop asking and do not
    # open the same page again. The 180 seconds are not refreshed each tick.
    if _play_expired(state):
        _remember_page(state)
        _abandon_open_check(state)
        video = state.get("video") or _empty_video()
        video_id = video.get("id") or ""
    if state.get("challenge_dismissed") and not _dismissal_covers(state, video_id):
        state["challenge_dismissed"] = ""
    dismissed = _dismissal_covers(state, video_id)
    if dismissed and (state.get("challenge") or "") in ("play", "ok", "nok"):
        _clear_challenge(state)
    if _end_idless_check_if_due(state):
        video = state.get("video") or _empty_video()
        video_id = video.get("id") or ""
    allowed = video_id in (config.get("allowed_videos") or [])
    status = video.get("status")
    video_title = video.get("title") or ""
    same_title = _same_title(video_title, live_title)
    # Hold a new YouTube video until the check finishes, and keep a blocked
    # one paused. A browser that just started a YouTube video is held even
    # before its page is known. A page that is not a video is left alone.
    can_enforce = is_armed and config.get("moderator") and config.get("enforce_video")
    could_be_video = bool(video_id) or bool(state.get("live_youtube", True))
    # A check that found no YouTube id is over. Do not open it again on the
    # same playback. A later page that does have an id is still checked.
    if state.get("unknown_gave_up") and not video_id:
        could_be_video = False
    identified_hold = video_id and not allowed and status in ("checking", "blocked") and same_title
    if dismissed and status == "checking":
        identified_hold = False
    # An allowed or already-ok video keeps playing. A new YouTube video whose
    # page is not known yet is held. Other sites are not.
    playing_known_ok = (status == "ok" or allowed) and bool(video_id) and same_title
    unknown_hold = (
        bool(state.get("live_playing"))
        and not playing_known_ok
        and could_be_video
        and not dismissed
    )
    should_hold = can_enforce and (identified_hold or unknown_hold)
    was_playing = bool(state.get("challenge_playing"))
    now_playing = bool(state.get("playing") or state.get("live_playing"))
    if should_hold and now_playing:
        target = state.get("player") or state.get("live_player") or ""
        effects.append({"type": "pause", "player": target})
        if state.get("live_player"):
            state["held_player"] = state["live_player"]
        elif target:
            state["held_player"] = target
        # The question box opens with the pause. OK or NOK replaces it when
        # the check finishes. Pressing play on a blocked video brings NOK back.
        if status == "checking" and video_id and state.get("held_id") != video_id:
            state["held_id"] = video_id
            _open_challenge(state, "play", video_id, 180)
        elif status == "blocked" and video_id and not dismissed:
            if not was_playing:
                state["challenge"] = ""
            _open_challenge(state, "nok", video_id, 8)
        elif state.get("challenge") != "play" and could_be_video and not dismissed:
            _open_challenge(state, "play", "", 180)
    elif handoff_pending(state):
        # A checked video waits for the next kid rather than playing behind the box.
        pass
    elif status == "ok" and video_id and _safe_to_resume(state, video):
        effects.append({"type": "play", "player": state.get("player") or state.get("held_player") or ""})
        state["held_id"] = ""
        state["held_player"] = ""
    if status == "blocked":
        state["held_id"] = ""
        state["held_player"] = ""
    elif state.get("held_id") and state.get("held_id") != video_id:
        state["held_id"] = ""

    # The player is paused for the whole check. Keep the questions up after
    # PlaybackStatus leaves "playing", and attach them once the page id arrives.
    if can_enforce and status == "checking" and not now_playing and not dismissed and (video_id or (could_be_video and state.get("held_player"))):
        if video_id and state.get("challenge") != "play":
            _open_challenge(state, "play", video_id, 180)
        elif video_id and not state.get("challenge_id") and state.get("challenge") == "play":
            state["challenge_id"] = video_id
        elif not video_id and state.get("challenge") != "play" and could_be_video:
            _open_challenge(state, "play", "", 180)
        if video_id and state.get("held_player") and not state.get("held_id"):
            state["held_id"] = video_id

    _sync_challenge(state, status, video_id)
    state["session_locked"] = locked
    state["challenge_playing"] = now_playing
    # Questions and the NOK card stay up while the check runs. Pause again
    # every tick, including when the player already reports paused, so a video
    # that starts again behind the box does not keep playing.
    phase = state.get("challenge") or ""
    if can_enforce and phase in ("play", "nok") and not locked:
        effects = [effect for effect in effects if effect.get("type") != "play"]
        if not any(effect.get("type") == "pause" for effect in effects):
            target = state.get("held_player") or state.get("player") or state.get("live_player") or ""
            effects.append({"type": "pause", "player": target})
    effects.extend(announce_video(state))

    counting_now = bool(
        is_armed and known and not locked and not idle and not over_now
        and not handoff_pending(state)
    )
    return state, effects, counting_now


def _warn_crossing(effects, state, key, remaining, marks):
    prev = state.get(key)
    state[key] = remaining
    if remaining is None or prev is None:
        return
    for mark, body, critical in marks:
        if prev > mark >= remaining:
            effects.append({"type": "notify", "title": "Kids Watch", "body": body, "critical": critical})


def note_playback(state, video, moderate, youtube_open=True, live=None, windows=None, active=None):
    """video is {id, title, player, playing} or None.

    youtube_open is false once no browser window is on YouTube, even if a
    paused player is still listed. windows is the compositor's client list,
    or None when that list is unknown. live is {player, title} while a
    browser is playing. active is the focused window, if the compositor
    answered.
    """
    live = live or {}
    live_title = str(live.get("title") or "")
    live_playing = bool(live.get("player"))
    detected_playing = bool(video and video.get("playing"))
    playing = detected_playing or live_playing
    # A game tab, including Poki and the ads that play inside it, is not a
    # YouTube check. The ad may borrow a YouTube file. The page does not.
    if on_game_page(live, video, windows, active):
        return _clear_video(state)
    # Back from a video leaves the YouTube homepage up and the player stopped.
    # Keep a paused verdict only while that video's page is still open.
    if not playing and (
        not youtube_open or not _page_still_shows(windows, video, state)
    ):
        return _clear_video(state)

    detected_title = str((video or {}).get("title") or "")
    trust_detected = bool(video and video.get("id")) and not _titles_disagree(detected_title, live_title)
    if live_playing and not trust_detected:
        # A kids site, or any page that is not YouTube, is not a video check.
        if _not_a_video_page(youtube_open, live):
            return _clear_video(state)
        return _begin_unknown(state, live, moderate)
    if video and video.get("id"):
        return _adopt_video(state, video, moderate)
    state["playing"] = playing
    return state


def _clear_video(state):
    """Forget the current video. Saved decisions stay."""
    state["video"] = _empty_video()
    state["playing"] = False
    state["player"] = ""
    state["needs_check"] = False
    state["held_id"] = ""
    state["held_player"] = ""
    state["challenge"] = ""
    state["challenge_id"] = ""
    state["challenge_until"] = 0
    state["announced"] = ""
    state["unknown_since"] = 0
    state["unknown_gave_up"] = False
    return state


def _begin_unknown(state, live, moderate):
    """A browser is playing a title we cannot attach to a saved verdict yet."""
    title = _clip(str(live.get("title") or ""), 80)
    # Already gave up on this playback. Stay off "checking" until a real
    # YouTube id arrives or the player stops.
    if state.get("unknown_gave_up"):
        state["playing"] = True
        state["player"] = str(live.get("player") or "")
        current = state.get("video") or _empty_video()
        current["id"] = ""
        if title:
            current["title"] = title
        current["status"] = "idle"
        current["reason"] = ""
        state["video"] = current
        state["needs_check"] = False
        if (state.get("challenge") or "") == "play" and not (state.get("challenge_id") or ""):
            _clear_challenge(state)
        return state
    if not float(state.get("unknown_since") or 0):
        state["unknown_since"] = time.time()
    current = state.get("video") or _empty_video()
    status = "checking" if moderate else "idle"
    leaving = bool(current.get("id")) or _titles_disagree(current.get("title") or "", title)
    state["playing"] = True
    state["player"] = str(live.get("player") or "")
    if not leaving and current.get("status") == status:
        if title:
            current["title"] = title
        state["video"] = current
        return state
    state["video"] = {
        "id": "",
        "title": title,
        "status": status,
        "reason": "",
        "min_age": None,
        "by": "",
        "transcript": False,
    }
    state["needs_check"] = False
    state["held_id"] = ""
    state["held_player"] = ""
    state["challenge"] = ""
    state["challenge_id"] = ""
    state["challenge_until"] = 0
    return state


def _adopt_video(state, video, moderate):
    state["unknown_gave_up"] = False
    state["unknown_since"] = 0
    state["playing"] = bool(video.get("playing"))
    state["player"] = str(video.get("player") or "")
    current = state.get("video") or _empty_video()
    title = _clip(video.get("title") or "", 80)
    if video["id"] != current.get("id"):
        state["video"] = {
            "id": video["id"],
            "title": title,
            "status": "checking" if moderate else "idle",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["needs_check"] = bool(moderate)
        phase = state.get("challenge") or ""
        cid = state.get("challenge_id") or ""
        if phase == "play" and cid in ("", video["id"]):
            state["challenge_id"] = video["id"]
        elif cid != video["id"]:
            state["challenge"] = ""
            state["challenge_id"] = ""
            state["challenge_until"] = 0
    elif title:
        current["title"] = title
        state["video"] = current
    return state


def announce_video(state):
    """Notify once for each video id and status. Checking, ok, and blocked."""
    video = state.get("video") or {}
    video_id = video.get("id") or ""
    status = video.get("status") or ""
    if not video_id or status not in ("checking", "ok", "blocked"):
        return []
    key = f"{video_id}:{status}"
    if state.get("announced") == key:
        return []
    state["announced"] = key
    title = video.get("title") or ""
    reason = video.get("reason") or ""
    if status == "checking":
        return [{"type": "notify", "title": "Checking this video", "body": title, "critical": False}]
    if status == "blocked":
        return [{
            "type": "notify",
            "title": "This video is not for this age",
            "body": reason or "Blocked",
            "critical": True,
        }]
    return [{"type": "notify", "title": "This video is ok", "body": reason or title, "critical": False}]


def keyword_verdict(text, age):
    if age is None:
        return None
    haystack = str(text or "")
    for limit, pattern, reason in RULES:
        if age < limit and pattern.search(haystack):
            return {"ok": False, "min_age": limit, "reason": reason, "by": "keyword"}
    return None


def combine_verdict(config, age, video_id, title, transcript, model_result):
    if video_id and video_id in (config.get("allowed_videos") or []):
        return {
            "ok": True,
            "status": "ok",
            "min_age": 0,
            "reason": "A parent allowed this video",
            "by": "allow",
            "transcript": bool(transcript),
        }
    keyword = keyword_verdict(f"{title}\n{transcript}", age)
    if keyword:
        return {
            "ok": False,
            "status": "blocked",
            "min_age": keyword["min_age"],
            "reason": keyword["reason"],
            "by": "keyword",
            "transcript": bool(transcript),
        }
    if model_result is None:
        note = "Checked the words only. The decision model did not answer."
        if not transcript:
            note = "No captions. Checked the title only."
        return {
            "ok": True,
            "status": "ok",
            "min_age": age,
            "reason": note,
            "by": "keyword",
            "transcript": bool(transcript),
        }
    blocks = (not model_result.get("ok")) or (
        isinstance(model_result.get("min_age"), int) and model_result["min_age"] > age
    )
    reason = _clip(model_result.get("reason") or ("Not for this age" if blocks else "Ok for this age"), 80)
    return {
        "ok": not blocks,
        "status": "blocked" if blocks else "ok",
        "min_age": model_result.get("min_age"),
        "reason": reason,
        "by": "model",
        "transcript": bool(transcript),
    }


def apply_verdict(state, video_id, verdict):
    current = state.get("video") or _empty_video()
    if current.get("id") != video_id:
        return state
    current.update({
        "status": verdict["status"],
        "reason": verdict["reason"],
        "min_age": verdict.get("min_age"),
        "by": verdict["by"],
        "transcript": bool(verdict.get("transcript")),
    })
    state["video"] = current
    state["needs_check"] = False
    if state.get("challenge") == "play" and (state.get("challenge_id") or "") in ("", video_id):
        _open_challenge(state, "ok" if verdict.get("status") == "ok" else "nok", video_id, 8)
    recent = list(state.get("recent") or [])
    recent.insert(0, {
        "id": video_id,
        "title": current.get("title") or "",
        "status": verdict["status"],
        "reason": verdict["reason"],
    })
    state["recent"] = recent[:6]
    return state


def remember_decision(state, video_id, verdict, age):
    """Remember a verdict so the same video is not checked, or paused, twice."""
    if not video_id or age is None or not isinstance(verdict, dict):
        return state
    decisions = dict(state.get("decisions") or {})
    decisions[video_id] = {
        "status": verdict.get("status") or "",
        "reason": verdict.get("reason") or "",
        "min_age": verdict.get("min_age"),
        "by": verdict.get("by") or "",
        "age": int(age),
    }
    while len(decisions) > 40:
        decisions.pop(next(iter(decisions)))
    state["decisions"] = decisions
    return state


def reuse_decision(state, age, allowed):
    """Apply a saved verdict, or a parent's allow, before a new check starts."""
    video = state.get("video") or _empty_video()
    video_id = video.get("id") or ""
    if not video_id or video.get("status") != "checking":
        return state
    if video_id in (allowed or []):
        video["status"] = "ok"
        video["reason"] = "A parent allowed this video"
        video["by"] = "allow"
        state["video"] = video
        state["needs_check"] = False
        return state
    saved = (state.get("decisions") or {}).get(video_id)
    if not isinstance(saved, dict) or saved.get("age") != age:
        return state
    if saved.get("status") not in ("ok", "blocked"):
        return state
    video["status"] = saved["status"]
    video["reason"] = saved.get("reason") or ""
    video["min_age"] = saved.get("min_age")
    video["by"] = saved.get("by") or ""
    state["video"] = video
    state["needs_check"] = False
    return state


def _year_phrase(age):
    years = int(age)
    # "an" before the vowel sounds eight, eleven, and eighteen.
    article = "an" if years in (8, 11, 18) else "a"
    return f"{article} {years} year old"


def decision_prompt(age, title, transcript):
    words = str(transcript or "").split()
    excerpt = " ".join(words[:350])
    # This wording is the one the 0.5B model answered correctly. Extra
    # categories and a sample JSON made it say yes for everything.
    if not excerpt:
        excerpt = _clip(title, 120) or "(no words)"
    return (
        f"Video words: {excerpt}\n"
        "Unsuitable means swearing, sex, romance, violence, horror, drugs, or drinking.\n"
        f"Is this video unsuitable for {_year_phrase(age)}?\n"
    )


def parse_model_decision(text, age):
    """Read the model's yes or no. Fall back to a JSON object if one is present."""
    answer = ""
    for line in str(text or "").splitlines():
        word = line.strip().lower().strip(".")
        if word in ("yes", "no"):
            answer = word
    if answer == "yes":
        years = int(age)
        return {"ok": False, "min_age": years + 1, "reason": "Not for this age"}
    if answer == "no":
        return {"ok": True, "min_age": 3, "reason": "Ok for this age"}
    return parse_model_json(text)


def parse_model_json(text):
    """Use the last JSON object. llama-cli echoes the prompt before the answer."""
    raw = str(text or "")
    import json
    end = len(raw)
    while end > 0:
        close = raw.rfind("}", 0, end)
        if close < 0:
            return None
        start = raw.rfind("{", 0, close)
        if start < 0:
            end = close
            continue
        try:
            data = json.loads(raw[start:close + 1])
        except json.JSONDecodeError:
            end = close
            continue
        if isinstance(data, dict) and "ok" in data:
            min_age = data.get("min_age")
            try:
                min_age = int(min_age)
            except (TypeError, ValueError):
                min_age = None
            return {
                "ok": bool(data.get("ok")),
                "min_age": min_age,
                "reason": _english_reason(data.get("reason") or ""),
            }
        end = start
    return None


CHROME_EPOCH = 11644473600


def chrome_age_seconds(microseconds, now_epoch):
    """Age in seconds of a Chromium history timestamp."""
    return float(now_epoch) - (float(microseconds) / 1_000_000 - CHROME_EPOCH)


def parse_video_id(url):
    match = VIDEO_ID.search(str(url or ""))
    return match.group(1) if match else ""


def parse_vtt(text):
    lines = []
    previous = ""
    for raw in str(text or "").splitlines():
        line = VTT_TAG.sub("", raw).strip()
        if not line or line == "WEBVTT" or line.startswith("NOTE") or line.startswith("Kind:") or line.startswith("Language:"):
            continue
        if VTT_TIME.match(line) or re.fullmatch(r"\d+", line):
            continue
        if line == previous:
            continue
        previous = line
        lines.append(line)
    return " ".join(lines)


def pick_video(players, window, history):
    """Choose the YouTube video that is actually up.

    players: [{player, status, url, title}]
    window: {class, title} or None
    history: {url, title, age_sec} or None
    """
    playing = [p for p in players or [] if str(p.get("status") or "").lower() == "playing"]
    paused = [p for p in players or [] if str(p.get("status") or "").lower() == "paused"]
    for pool, is_playing in ((playing, True), (paused, False)):
        for player in pool:
            video_id = parse_video_id(player.get("url") or "")
            if video_id:
                return {
                    "id": video_id,
                    "title": player.get("title") or "",
                    "player": player.get("player") or "",
                    "playing": is_playing,
                }
    # Chromium reports a title and no page address. The latest YouTube visit
    # supplies the id when that title matches, even if the window is not focused
    # and the visit is older than a few minutes. The player title is what proves
    # the tab is still that video.
    remembered = _history_video(history, max_age=6 * 3600)
    if remembered:
        player_name, is_playing = _title_matched_player(players, None, history)
        if player_name:
            remembered["player"] = player_name
            remembered["playing"] = is_playing
            return remembered
        # A titled browser player that is not this history visit is a different
        # video. Wait until the visit catches up instead of checking the old id.
        if any(str(player.get("title") or "").strip() and _is_browser_bus(player.get("player")) for player in players or []):
            return None
    fresh = _history_video(history, max_age=180)
    if not _window_is_youtube(window) or not fresh:
        return None
    if history["age_sec"] > 30 and not _titles_match(window.get("title") or "", history.get("title") or ""):
        return None
    player_name, is_playing = _browser_player(players, window, history)
    fresh["player"] = player_name
    fresh["playing"] = is_playing
    return fresh


def playing_browser(players):
    """The browser bus that is currently playing, if there is one."""
    found = None
    for player in players or []:
        if not _is_browser_bus(player.get("player")):
            continue
        if str(player.get("status") or "").lower() != "playing":
            continue
        if found is not None:
            return found
        found = {
            "player": str(player.get("player") or ""),
            "title": str(player.get("title") or ""),
            "url": str(player.get("url") or ""),
        }
    return found


def _history_video(history, max_age=180):
    if not history or not history.get("url"):
        return None
    if history.get("age_sec") is None or history["age_sec"] > max_age:
        return None
    video_id = parse_video_id(history["url"])
    if not video_id:
        return None
    return {
        "id": video_id,
        "title": history.get("title") or "",
        "player": "",
        "playing": True,
    }


def _is_browser_bus(name):
    lowered = str(name or "").lower()
    return any(token in lowered for token in ("chromium", "chrome", "brave", "firefox", "floorp"))


def _same_title(left, right):
    if not left or not right:
        return True
    return _titles_match(left, right) or _titles_match(right, left)


def _titles_disagree(left, right):
    if not left or not right:
        return False
    return not _same_title(left, right)


def _safe_to_resume(state, video):
    """Resume only a video this daemon paused, and only if it is still that video."""
    video_id = (video or {}).get("id") or ""
    live_title = state.get("live_title") or ""
    video_title = (video or {}).get("title") or ""
    if live_title and video_title and not _same_title(video_title, live_title):
        return False
    if state.get("held_id") == video_id and video_id:
        return True
    held_player = state.get("held_player") or ""
    current = state.get("player") or state.get("live_player") or ""
    return bool(held_player) and held_player == current and bool(live_title) and _same_title(video_title, live_title)


def _title_matched_player(players, window, history):
    """A browser player whose title matches the page. No guessing."""
    titles = []
    if window:
        titles.append(str(window.get("title") or ""))
    if history:
        titles.append(str(history.get("title") or ""))
    for player in players or []:
        if not _is_browser_bus(player.get("player")):
            continue
        media_title = str(player.get("title") or "")
        if media_title and any(_titles_match(title, media_title) for title in titles):
            return str(player.get("player") or ""), str(player.get("status") or "").lower() == "playing"
    return "", False


def _browser_player(players, window, history):
    """Return (player name, is_playing) for the browser tab that has this video."""
    candidates = []
    for player in players or []:
        if _is_browser_bus(player.get("player")):
            candidates.append(player)
    if not candidates:
        return "", True
    titles = []
    if window:
        titles.append(str(window.get("title") or ""))
    if history:
        titles.append(str(history.get("title") or ""))
    chosen = None
    for player in candidates:
        media_title = str(player.get("title") or "")
        if media_title and any(_titles_match(title, media_title) for title in titles):
            chosen = player
            break
    if chosen is None:
        playing = [p for p in candidates if str(p.get("status") or "").lower() == "playing"]
        if len(playing) == 1:
            chosen = playing[0]
        elif len(candidates) == 1:
            chosen = candidates[0]
    if chosen is None:
        return "", True
    return str(chosen.get("player") or ""), str(chosen.get("status") or "").lower() == "playing"


_COUNT_PREFIX = re.compile(r"^\(\d+\)\s*")


def _window_shows_video(window, title, video_id):
    """The window is that watch page, not the YouTube homepage."""
    if not _window_is_youtube(window):
        return False
    shown = str(window.get("title") or "")
    if video_id and video_id in shown:
        return True
    if not title:
        return False
    return _titles_match(shown, title)


def _page_still_shows(windows, detected, state):
    """True when the paused video's page is still open. Unknown stays true."""
    if windows is None:
        return True
    candidate = detected if detected and (detected.get("id") or detected.get("title")) else (state.get("video") or {})
    title = str(candidate.get("title") or "")
    video_id = str(candidate.get("id") or "")
    if not title and not video_id:
        return False
    return any(_window_shows_video(window, title, video_id) for window in windows)


def _is_browser_window(window):
    if not window:
        return False
    klass = str(window.get("class") or "").lower()
    return klass in ("chromium", "google-chrome", "brave-browser", "firefox", "floorp") or "chrom" in klass


def _window_is_youtube(window):
    if not _is_browser_window(window):
        return False
    title = str(window.get("title") or "")
    return "youtube" in title.lower()


def youtube_covers_corner(windows):
    """True when a YouTube window is full screen, so the notice corner is the picture."""
    if not windows:
        return False
    for window in windows:
        if isinstance(window, dict) and window.get("fullscreen") and _window_is_youtube(window):
            return True
    return False


def note_corner(state, windows):
    state["video_fullscreen"] = youtube_covers_corner(windows)
    return state


def unescape_dbus(text):
    """Decode a busctl string. Non-ASCII bytes arrive as octal escapes."""
    raw = str(text or "")
    if "\\" not in raw:
        return raw
    try:
        decoded = bytes(raw, "utf-8").decode("unicode_escape")
    except (UnicodeError, ValueError):
        return raw
    try:
        return decoded.encode("latin-1").decode("utf-8")
    except (UnicodeError, ValueError):
        return decoded


def any_youtube_window(windows):
    """True when a browser window is on YouTube. Unknown stays true."""
    if windows is None:
        return True
    return any(_window_is_youtube(window) for window in windows)


_APOSTROPHES = str.maketrans({
    "\u2019": "'",
    "\u2018": "'",
    "`": "'",
    "\u00b4": "'",
    "\u02bc": "'",
})


def _titles_match(window_title, history_title):
    history = _fold_title(history_title).replace(" - youtube", "").strip()
    return bool(history) and history in _fold_title(window_title)


def _fold_title(text):
    folded = str(text or "").translate(_APOSTROPHES).lower()
    return _COUNT_PREFIX.sub("", folded)


def _clip(text, limit):
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    cleaned = cleaned.replace("<", "").replace(">", "").replace("&", "")
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def _english_reason(text):
    kept = []
    for ch in str(text or ""):
        if ch.isascii() and (ch.isalnum() or ch in " .,!?'-"):
            kept.append(ch)
    return _clip("".join(kept), 80)


def notification_text(text):
    return _clip(text, 180)


def notice_kind(title, body=""):
    """Which notice shows the pal. Empty when this message is not one of them."""
    title = str(title or "").strip()
    body = str(body or "").strip()
    if title == "Checking this video":
        return "checking"
    if title == "This video is ok":
        return "approved"
    if title == "This video is not for this age":
        return "declined"
    if title == "Learning games":
        return "game-won"
    if title == "Screen time is over for today":
        return "time-up"
    if title in ("Next turn", "This turn is over") or title.endswith("'s turn is over"):
        return "turn"
    if title.endswith("'s turn") and body.startswith("The clock starts"):
        return "turn"
    if title == "Kids Watch" and body == "1 minute left in this turn":
        return "turn"
    if title == "Kids Watch" and body in (
        "5 minutes of screen time left",
        "1 minute of screen time left",
    ):
        return "time-low"
    return ""

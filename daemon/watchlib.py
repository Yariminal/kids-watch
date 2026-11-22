"""Screen-time and video-decision rules for Kids Watch.

This module does not touch the network, the session, or the disk. The daemon
and the tests both call it so a clock bug cannot lock the laptop by surprise.
"""

import hashlib
import hmac
import os
import re

PIN_ROUNDS = 80_000
MAX_KIDS = 8
MAX_NAME = 24
LOCK_GRACE_SEC = 15
# A stall or a sleep must not be billed as screen time.
MAX_ELAPSED_SEC = 3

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
    }


def default_state(now):
    return {
        "day": _day(now),
        "daily_used": 0,
        "turn_used": 0,
        "bonus_sec": 0,
        "active_kid": "",
        "over_day": False,
        "lock_grace": 0,
        "prev_day_remaining": None,
        "prev_turn_remaining": None,
        "playing": False,
        "player": "",
        "needs_check": False,
        "video": _empty_video(),
        "recent": [],
    }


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
    kids.append({"id": slug(cleaned, [k["id"] for k in kids]), "name": cleaned, "age": years})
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
    if key in ("moderator", "enforce_time", "enforce_video"):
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
    state["active_kid"] = _next_kid_id(kids, state.get("active_kid"))
    state["turn_used"] = 0
    state["prev_turn_remaining"] = None
    return state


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
    return minutes * 60 + int(state.get("bonus_sec") or 0)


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
    return state


def decorate(config, state, now_epoch, counting):
    kid = active_kid(config, state)
    view = dict(state)
    view["updated_at"] = now_epoch
    view["counting"] = counting
    view["armed"] = armed(config)
    view["pin_set"] = pin_is_set(config)
    view["kids"] = [
        {"id": k["id"], "name": k["name"], "age": int(k["age"])}
        for k in (config.get("kids") or [])
    ]
    view["kid_count"] = len(view["kids"])
    view["active_kid_name"] = kid["name"] if kid else ""
    view["active_kid_age"] = int(kid["age"]) if kid else None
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
    return view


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
        state["over_day"] = False
        state["lock_grace"] = 0
        state["prev_day_remaining"] = None
        state["prev_turn_remaining"] = None

    _ensure_kid(config, state)
    is_armed = armed(config)
    known = isinstance(signals, dict)
    locked = bool(known and signals.get("locked"))
    idle = bool(known and signals.get("idle"))
    remaining_before = day_remaining(config, state)
    over = remaining_before is not None and remaining_before <= 0
    counting = bool(is_armed and known and not locked and not idle and not over and elapsed > 0)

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
        state = end_turn(config, state)
        nxt = active_kid(config, state)
        if nxt:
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
                "title": "Screen time is over",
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
    if (
        is_armed
        and config.get("moderator")
        and config.get("enforce_video")
        and video.get("status") == "blocked"
        and state.get("playing")
        and video.get("id")
        and video["id"] not in (config.get("allowed_videos") or [])
    ):
        effects.append({"type": "pause", "player": state.get("player") or ""})

    counting_now = bool(is_armed and known and not locked and not idle and not over_now)
    return state, effects, counting_now


def _warn_crossing(effects, state, key, remaining, marks):
    prev = state.get(key)
    state[key] = remaining
    if remaining is None or prev is None:
        return
    for mark, body, critical in marks:
        if prev > mark >= remaining:
            effects.append({"type": "notify", "title": "Kids Watch", "body": body, "critical": critical})


def note_playback(state, video, moderate):
    """video is {id, title, player, playing} or None."""
    if not video or not video.get("id"):
        state["playing"] = False
        return state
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
    elif title:
        current["title"] = title
        state["video"] = current
    return state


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
    recent = list(state.get("recent") or [])
    recent.insert(0, {
        "id": video_id,
        "title": current.get("title") or "",
        "status": verdict["status"],
        "reason": verdict["reason"],
    })
    state["recent"] = recent[:6]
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
    if not _window_is_youtube(window):
        return None
    if not history or not history.get("url"):
        return None
    if history.get("age_sec") is None or history["age_sec"] > 180:
        return None
    video_id = parse_video_id(history["url"])
    if not video_id:
        return None
    if history["age_sec"] > 30 and not _titles_match(window.get("title") or "", history.get("title") or ""):
        return None
    return {
        "id": video_id,
        "title": history.get("title") or window.get("title") or "",
        "player": "",
        "playing": True,
    }


def _window_is_youtube(window):
    if not window:
        return False
    klass = str(window.get("class") or "").lower()
    title = str(window.get("title") or "")
    if "youtube" not in title.lower():
        return False
    return klass in ("chromium", "google-chrome", "brave-browser", "firefox", "floorp") or "chrom" in klass


def _titles_match(window_title, history_title):
    history = history_title.lower().replace(" - youtube", "").strip()
    return bool(history) and history in window_title.lower()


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

#!/usr/bin/env python3
"""Kids Watch daemon and parent commands.

Screen time and video checks keep running when the bar panel is closed.
The panel reads ~/.local/state/kids-watch/state.json and sends commands here.
"""

import fcntl
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import watchlib

HERE = Path(__file__).resolve().parent
GRAMMAR = HERE / "decision.gbnf"
MODEL_NAME = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
TICK_SEC = 1
VIDEO_EVERY = 5


def discover_session(runtime_dir, omarchy_roots=None):
    """Find the desktop session a user service does not inherit.

    The clock reads idle through omarchy-shell, which leaves without
    OMARCHY_PATH. Window titles come from hyprctl, which leaves without
    the Hyprland signature. Either miss freezes a check or the clock.
    """
    found = {}
    roots = ["/usr/share/omarchy"] if omarchy_roots is None else list(omarchy_roots)
    for root in roots:
        if root and os.path.isfile(os.path.join(root, "shell", "shell.qml")):
            found["OMARCHY_PATH"] = root
            break
    runtime = Path(runtime_dir)
    if not runtime.is_dir():
        return found
    sockets = [path for path in runtime.glob("wayland-*") if path.is_socket()]
    sockets.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    if sockets:
        found["WAYLAND_DISPLAY"] = sockets[0].name
    hypr = runtime / "hypr"
    if hypr.is_dir():
        instances = [path for path in hypr.iterdir() if path.is_dir()]
        instances.sort(key=lambda path: path.stat().st_mtime, reverse=True)
        if instances:
            found["HYPRLAND_INSTANCE_SIGNATURE"] = instances[0].name
    return found


def ensure_desktop_session():
    """Copy a missing session variable into this process. Never replaces one."""
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    for key, value in discover_session(runtime).items():
        if value and not os.environ.get(key):
            os.environ[key] = value
    return bool(os.environ.get("OMARCHY_PATH")) and bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"))


class Store:
    def __init__(self, home=None):
        self.home = Path(home or os.environ.get("HOME") or "/tmp")
        self.config_path = self.home / ".config" / "kids-watch" / "config.json"
        self.state_dir = self.home / ".local" / "state" / "kids-watch"
        self.state_path = self.state_dir / "state.json"
        self.internal_path = self.state_dir / "internal.json"
        self.lock_path = self.state_dir / "lock"
        self.log_path = self.state_dir / "kids-watch.log"
        self.caption_dir = self.state_dir / "captions"
        self.model_path = self.home / ".local" / "share" / "kids-watch" / "models" / MODEL_NAME

    def _prepare(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.config_path.parent, 0o700)
        os.chmod(self.state_dir, 0o700)

    def update(self, fn):
        """fn(config, state) -> (config, state, effects, counting)."""
        self._prepare()
        with open(self.lock_path, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            config = self._read_json(self.config_path, watchlib.default_config())
            config = _merge_config(config)
            now = datetime.now()
            state = self._read_json(self.internal_path, watchlib.default_state(now))
            state = _merge_state(state, now)
            config, state, effects, counting = fn(config, state)
            self._write_json(self.config_path, config)
            self._write_json(self.internal_path, state)
            view = watchlib.decorate(config, state, time.time(), counting)
            self._write_json(self.state_path, view)
            return config, state, effects or [], view

    def read_view(self):
        self._prepare()
        if not self.state_path.exists():
            now = datetime.now()
            config = _merge_config(self._read_json(self.config_path, watchlib.default_config()))
            state = _merge_state(self._read_json(self.internal_path, watchlib.default_state(now)), now)
            return watchlib.decorate(config, state, time.time(), False)
        return self._read_json(self.state_path, {})

    def _read_json(self, path, fallback):
        try:
            raw = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return json.loads(json.dumps(fallback))
        if not isinstance(raw, dict):
            return json.loads(json.dumps(fallback))
        return raw

    def _write_json(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)

    def log(self, event):
        try:
            self._prepare()
            line = json.dumps({"at": datetime.now().isoformat(timespec="seconds"), **event})
            with open(self.log_path, "a") as fh:
                fh.write(line + "\n")
            if self.log_path.stat().st_size > 200_000:
                lines = self.log_path.read_text().splitlines()[-100:]
                self.log_path.write_text("\n".join(lines) + "\n")
        except OSError:
            pass


def _merge_config(raw):
    config = watchlib.default_config()
    for key in config:
        if key in raw:
            config[key] = raw[key]
    if not isinstance(config.get("kids"), list):
        config["kids"] = []
    if not isinstance(config.get("allowed_videos"), list):
        config["allowed_videos"] = []
    return config


def _merge_state(raw, now):
    state = watchlib.default_state(now)
    state.update(raw)
    video = watchlib._empty_video()
    if isinstance(state.get("video"), dict):
        video.update(state["video"])
    state["video"] = video
    if not isinstance(state.get("recent"), list):
        state["recent"] = []
    game = watchlib._empty_game()
    if isinstance(state.get("game"), dict):
        game.update(state["game"])
        if not isinstance(game.get("secret"), dict):
            game["secret"] = {}
    state["game"] = game
    state["earned_sec"] = int(state.get("earned_sec") or 0)
    handoff = watchlib._empty_handoff()
    if isinstance(state.get("handoff"), dict):
        handoff.update(state["handoff"])
    state["handoff"] = handoff
    if not isinstance(state.get("skill"), dict):
        state["skill"] = {}
    if not isinstance(state.get("question_level"), dict):
        state["question_level"] = {}
    if not isinstance(state.get("question_streak"), dict):
        state["question_streak"] = {}
    if not isinstance(state.get("level_offer"), str):
        state["level_offer"] = ""
    if not isinstance(state.get("game_recent"), list):
        state["game_recent"] = []
    return state


PAL_SHAPES = (
    "pawn", "football", "baseball", "basketball",
    "car", "unicorn", "tractor", "robot", "doll",
)


def run_effects(store, effects):
    for effect in effects:
        kind = effect.get("type") if isinstance(effect, dict) else None
        if kind == "lock":
            lock_session()
        elif kind == "pause":
            pause_player(effect.get("player") or "")
        elif kind == "play":
            play_player(effect.get("player") or "")
    # One batch shows one notice. A password handoff wins over a warning
    # that crossed in the same breath, so the password card is the one up.
    notice = single_notice(effects)
    if notice:
        notify(
            store,
            notice.get("title") or "Kids Watch",
            notice.get("body") or "",
            notice.get("critical"),
        )


def single_notice(effects):
    """The one notice a batch may show. A password handoff beats the others."""
    chosen = None
    for effect in effects or []:
        if not isinstance(effect, dict) or effect.get("type") != "notify":
            continue
        if password_handoff(effect.get("title"), effect.get("body")):
            return effect
        chosen = effect
    return chosen


def password_handoff(title, body):
    """The toast that waits for the parent PIN. Every other notice expires."""
    title = str(title or "")
    body = str(body or "").lower()
    if "password" not in body:
        return False
    return title == "This turn is over" or title.endswith("'s turn is over") or title.endswith("’s turn is over")


def slot_for(live_ids, saved):
    """Which card a new notice replaces, and which extras must leave first.

    One live card is replaced in place, so nothing sits underneath it.
    Several live cards are closed and have to finish leaving before the
    next one is sent.
    """
    ids = []
    for nid in live_ids or []:
        try:
            number = int(nid)
        except (TypeError, ValueError):
            continue
        if number > 0 and number not in ids:
            ids.append(number)
    if len(ids) > 1:
        return 0, ids
    if len(ids) == 1:
        return ids[0], []
    try:
        saved_id = int(saved or 0)
    except (TypeError, ValueError):
        saved_id = 0
    return (saved_id if saved_id > 0 else 0), []


def notify_command(title, body, replace, icon, handoff):
    """One Kids Watch toast. A handoff stays; anything else expires.

    Both are transient. A shell restart does not restore a card, which is
    how a second copy used to sit under the new one. The daemon puts the
    password card back if that turn is still waiting.
    """
    cmd = ["notify-send", "-a", "Kids Watch", "-p", "-e"]
    if handoff:
        cmd.extend(["-u", "critical"])
    else:
        cmd.extend(["-u", "normal", "-t", "4000"])
    if replace:
        cmd.extend(["-r", str(int(replace))])
    if icon:
        # -i is the tile. image-path is the same file, for a shell that
        # keeps the path on the picture and a name on the icon.
        cmd.extend(["-i", str(icon), "-h", f"string:image-path:{icon}"])
    cmd.extend([str(title or "Kids Watch"), str(body or "")])
    return cmd


def shape_for_notice(view, title):
    """The pal on the tile: the kid the line names, else the one whose turn it is."""
    view = view if isinstance(view, dict) else {}
    title = str(title or "")
    for kid in view.get("kids") or []:
        if not isinstance(kid, dict):
            continue
        name = str(kid.get("name") or "")
        shape = str(kid.get("shape") or "")
        if name and shape in PAL_SHAPES and (
            title.startswith(name + "'") or title.startswith(name + "’")
        ):
            return shape
    shape = str(view.get("active_kid_shape") or "")
    return shape if shape in PAL_SHAPES else ""


def pal_icon_path(store, shape):
    """One frame of the kid's pal, for the toast tile. Empty when there is none."""
    shape = str(shape or "")
    if shape not in PAL_SHAPES:
        return ""
    src = HERE.parent / "pals" / shape / f"{shape}-slices.png"
    manifest_path = HERE.parent / "pals" / "manifest.json"
    if not src.is_file() or not manifest_path.is_file():
        return ""
    try:
        meta = json.loads(manifest_path.read_text(encoding="utf-8"))[shape]
        width = int(meta["W"])
        height = int(meta["H"])
        count = int(meta["N"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return ""
    if width <= 0 or height <= 0 or count <= 0:
        return ""
    dest_dir = store.state_dir / "pal-icons"
    dest = dest_dir / f"{shape}.png"
    try:
        if dest.is_file() and dest.stat().st_mtime >= src.stat().st_mtime:
            return str(dest)
        dest_dir.mkdir(parents=True, exist_ok=True)
        frame = count // 2
        result = subprocess.run(
            ["magick", str(src), "-crop", f"{width}x{height}+{frame * width}+0", "+repage", str(dest)],
            timeout=5, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0 or not dest.is_file():
        return ""
    try:
        os.chmod(dest, 0o644)
    except OSError:
        pass
    return str(dest)


def live_kids_notice_ids():
    """Ids of Kids Watch toasts on the real desktop. Tests never read that list."""
    if os.environ.get("KIDS_WATCH_HOME"):
        return []
    path = Path.home() / ".local" / "state" / "omarchy" / "notifications" / "live.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(rows, list):
        return []
    ids = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("app") != "Kids Watch" and row.get("source") != "Kids Watch":
            continue
        try:
            nid = int(row.get("originalId") or 0)
        except (TypeError, ValueError):
            continue
        if nid > 0 and nid not in ids:
            ids.append(nid)
    return ids


def live_kids_notices():
    if os.environ.get("KIDS_WATCH_HOME"):
        return []
    path = Path.home() / ".local" / "state" / "omarchy" / "notifications" / "live.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(rows, list):
        return []
    kept = []
    for row in rows:
        if isinstance(row, dict) and (row.get("app") == "Kids Watch" or row.get("source") == "Kids Watch"):
            kept.append(row)
    return kept


def close_notification(nid):
    try:
        subprocess.run(
            ["busctl", "--user", "call",
             "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
             "org.freedesktop.Notifications", "CloseNotification", "u", str(int(nid))],
            timeout=2, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        pass


def _wait_until_ids_gone(ids, timeout=0.7):
    wanted = {int(nid) for nid in ids}
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not wanted.intersection(live_kids_notice_ids()):
            # The row drops when the close starts. The card is still
            # sliding out, and a new one on top of that is the peek.
            time.sleep(0.3)
            return
        time.sleep(0.05)


def _notice_id_path(store):
    return store.state_dir / "notice-id"


def read_notice_id(store):
    try:
        text = _notice_id_path(store).read_text(encoding="utf-8").strip()
    except OSError:
        return 0
    return int(text) if text.isdigit() else 0


def write_notice_id(store, nid):
    path = _notice_id_path(store)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(f"{int(nid)}\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except (OSError, ValueError):
        pass


def _clear_moment():
    """Drop the corner card. The toast is the one notice."""
    path = _notice_path()
    try:
        if not path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text("{}\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        pass


def _view_for_icon(store):
    try:
        view = json.loads(store.state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return view if isinstance(view, dict) else {}


def notify(store, title, body, _critical=False):
    title = watchlib.notification_text(title)
    body = watchlib.notification_text(body)
    # The corner card is the same moment. Clear it before the toast, so it
    # cannot sit underneath.
    _clear_moment()
    if os.environ.get("KIDS_WATCH_HOME"):
        # A test home must not post on the real desktop.
        return 0
    # Only the password handoff stays up. A critical video or time warning
    # still expires, so it cannot sit on the deck until the next shell start.
    # The words only keep the card up while that turn is actually waiting.
    # A leftover password line after the clock has started expires.
    view = _view_for_icon(store)
    handoff = password_handoff(title, body) and bool(view.get("handoff_pending"))
    if not handoff and _password_card_is_up(store):
        return 0
    icon = pal_icon_path(store, shape_for_notice(view, title))
    replace, closing = slot_for(live_kids_notice_ids(), read_notice_id(store))
    if closing:
        for nid in closing:
            close_notification(nid)
        _wait_until_ids_gone(closing)
        replace = 0
    cmd = notify_command(title, body, replace, icon, handoff)
    try:
        result = subprocess.run(
            cmd, timeout=5, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    printed = (result.stdout or "").strip().splitlines()
    nid = int(printed[-1]) if printed and printed[-1].isdigit() else replace
    if nid:
        write_notice_id(store, nid)
    return nid


def _password_card_is_up(store):
    """True while the password toast is the card on screen and the turn is waiting."""
    if not _view_for_icon(store).get("handoff_pending"):
        return False
    return any(
        password_handoff(row.get("summary"), row.get("body"))
        for row in live_kids_notices()
    )


def _row_id(row):
    try:
        return int(row.get("originalId") or 0)
    except (TypeError, ValueError):
        return 0


def password_notice(view):
    """The one card that waits for the parent PIN. Empty when nobody is next."""
    view = view if isinstance(view, dict) else {}
    nxt = str(view.get("active_kid_name") or "")
    if not nxt:
        return "", ""
    before = str(view.get("handoff_from_name") or "")
    title = f"{before}'s turn is over" if before else "This turn is over"
    return title, f"Enter the password to start {nxt}'s turn."


def shell_pid():
    """The running shell, once its notification bus is up. Empty in tests."""
    if os.environ.get("KIDS_WATCH_HOME"):
        return ""
    try:
        bus = subprocess.run(
            ["busctl", "--user", "--quiet", "status", "org.freedesktop.Notifications"],
            timeout=2, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        listed = subprocess.run(
            ["pgrep", "-x", "quickshell"],
            timeout=2, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if bus.returncode != 0:
        return ""
    pids = [line.strip() for line in (listed.stdout or "").splitlines() if line.strip().isdigit()]
    return pids[0] if len(pids) == 1 else ""


def adopt_live_notice(store):
    """One Kids Watch card, with the pal on its tile. Does not touch the turn.

    Returns False when a waiting password card could not be posted, so the
    caller tries again once the shell is actually up.
    """
    if os.environ.get("KIDS_WATCH_HOME"):
        return True
    _clear_moment()
    view = _view_for_icon(store)
    rows = live_kids_notices()
    if view.get("handoff_pending"):
        title, body = password_notice(view)
        if not title:
            return True
        if len(rows) > 1:
            closing = [_row_id(row) for row in rows if _row_id(row) > 0]
            for nid in closing:
                close_notification(nid)
            _wait_until_ids_gone(closing)
        return bool(notify(store, title, body, True))
    if not rows:
        return True
    if len(rows) > 1:
        closing = [_row_id(row) for row in rows[:-1] if _row_id(row) > 0]
        for nid in closing:
            close_notification(nid)
        _wait_until_ids_gone(closing)
    keep = rows[-1]
    title = str(keep.get("summary") or "")
    body = str(keep.get("body") or "")
    if not title and not body:
        return True
    notify(store, title, body, False)
    return True


def _notice_path():
    # Tests set KIDS_WATCH_HOME. A notice must not land on the real desktop.
    home = Path(os.environ.get("KIDS_WATCH_HOME") or Path.home())
    return home / ".local" / "state" / "kids-watch" / "moment.json"


def retire_notice(store, token):
    """Drop a notice whose moment is over. Leaves the turn and the PIN alone.

    A newer moment in the same file is kept, so closing one card cannot
    erase the notice that replaced it.
    """
    token = str(token or "")
    if not token.isdigit() or len(token) > 16:
        return False
    path = store.state_dir / "moment.json"
    try:
        current = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(current, dict) or str(current.get("token") or "") != token:
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text("{}\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError:
        return False
    return True


def lock_session():
    """Ask the Omarchy shell to show its lock screen.

    loginctl lock-session does not drive that screen, so the day can run
    out while the desktop stays open.
    """
    reply = "failed"
    try:
        result = subprocess.run(
            ["omarchy-shell", "lock", "lock"],
            timeout=5, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        reply = (result.stdout or "").strip() or f"exit {result.returncode}"
    except (OSError, subprocess.SubprocessError) as exc:
        reply = str(exc)
    print(f"kids-watch lock: {reply}", file=sys.stderr, flush=True)
    return reply


def _media_call(player, method):
    if not str(player).startswith("org.mpris."):
        return
    subprocess.run(
        ["busctl", "--user", "call", player, "/org/mpris/MediaPlayer2",
         "org.mpris.MediaPlayer2.Player", method],
        timeout=3, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _browser_buses():
    try:
        listing = subprocess.check_output(["busctl", "--user", "list"], timeout=2, text=True)
    except (OSError, subprocess.SubprocessError):
        return []
    names = []
    for line in listing.splitlines():
        name = line.split()[0] if line.split() else ""
        lowered = name.lower()
        if name.startswith("org.mpris.MediaPlayer2.") and any(
            browser in lowered for browser in ("chromium", "chrome", "brave", "firefox", "floorp")
        ):
            names.append(name)
    return names


def pause_player(player):
    # The named player can be a bus that already closed. Pause every browser
    # too, so the video cannot keep going behind the question box.
    targets = []
    named = str(player or "")
    if named.startswith("org.mpris."):
        targets.append(named)
    for name in _browser_buses():
        if name not in targets:
            targets.append(name)
    for name in targets:
        _media_call(name, "Pause")


def play_player(player):
    _media_call(player, "Play")


def session_signals():
    try:
        raw = subprocess.check_output(["omarchy-shell", "idle", "status"], timeout=2, text=True)
        idle = bool(json.loads(raw).get("idle"))
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None
    locked = False
    try:
        locked = subprocess.check_output(
            ["omarchy-shell", "lock", "isLocked"], timeout=2, text=True
        ).strip() == "true"
    except (OSError, subprocess.SubprocessError):
        locked = False
    return {"idle": idle, "locked": locked}


def detect_video():
    return watchlib.pick_video(mpris_players(), active_window(), latest_history())


def mpris_players():
    try:
        listing = subprocess.check_output(["busctl", "--user", "list"], timeout=2, text=True)
    except (OSError, subprocess.SubprocessError):
        return []
    names = []
    for line in listing.splitlines():
        name = line.split()[0] if line.split() else ""
        if name.startswith("org.mpris.MediaPlayer2."):
            names.append(name)
    found = []
    for name in names:
        status = _bus_property(name, "PlaybackStatus")
        meta = _bus_property(name, "Metadata")
        status_value = ""
        match_status = status.strip()
        if match_status.startswith("s "):
            status_value = match_status[2:].strip().strip('"')
        url, title = _meta_fields(meta)
        found.append({"player": name, "status": status_value, "url": url, "title": title})
    return found


def _bus_property(service, prop):
    try:
        return subprocess.check_output(
            ["busctl", "--user", "get-property", service, "/org/mpris/MediaPlayer2",
             "org.mpris.MediaPlayer2.Player", prop],
            timeout=2, text=True, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return ""


def _unescape(text):
    return watchlib.unescape_dbus(text)


def _meta_fields(text):
    import re
    url = ""
    title = ""
    url_match = re.search(r'"xesam:url"\s+s\s+"((?:\\.|[^"\\])*)"', text or "")
    title_match = re.search(r'"xesam:title"\s+s\s+"((?:\\.|[^"\\])*)"', text or "")
    if url_match:
        url = _unescape(url_match.group(1))
    if title_match:
        title = _unescape(title_match.group(1))
    return url, title


def client_windows():
    """Browser windows on this desktop. None when the compositor does not answer."""
    try:
        raw = subprocess.check_output(["hyprctl", "clients", "-j"], timeout=2, text=True)
        data = json.loads(raw)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None
    if not isinstance(data, list):
        return None
    windows = []
    for item in data:
        if not isinstance(item, dict):
            continue
        flag = item.get("fullscreen")
        try:
            fullscreen = int(flag or 0) > 0
        except (TypeError, ValueError):
            fullscreen = bool(flag)
        windows.append({
            "class": item.get("class") or "",
            "title": item.get("title") or "",
            "fullscreen": fullscreen,
        })
    return windows


def active_window():
    try:
        raw = subprocess.check_output(["hyprctl", "activewindow", "-j"], timeout=2, text=True)
        data = json.loads(raw)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return {"class": data.get("class") or "", "title": data.get("title") or ""}


def latest_history():
    path = Path.home() / ".config" / "chromium" / "Default" / "History"
    if not path.exists():
        return None
    tmp = tempfile.mkdtemp(prefix="kids-watch-history-")
    try:
        shutil.copy(path, Path(tmp) / "History")
        for suffix in ("-wal", "-shm"):
            extra = Path(str(path) + suffix)
            if extra.exists():
                shutil.copy(extra, Path(tmp) / extra.name)
        conn = sqlite3.connect(str(Path(tmp) / "History"))
        try:
            row = conn.execute(
                "SELECT url, title, last_visit_time FROM urls "
                "WHERE url LIKE '%youtube.com/%' OR url LIKE '%youtu.be/%' "
                "ORDER BY last_visit_time DESC LIMIT 8"
            ).fetchone()
        finally:
            conn.close()
    except (OSError, sqlite3.Error):
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not row:
        return None
    url, title, stamp = row
    if not watchlib.parse_video_id(url or ""):
        return None
    return {
        "url": url or "",
        "title": title or "",
        "age_sec": watchlib.chrome_age_seconds(stamp or 0, time.time()),
    }


def fetch_transcript(store, video_id):
    store.caption_dir.mkdir(parents=True, exist_ok=True)
    cached = store.caption_dir / f"{video_id}.txt"
    failed = store.caption_dir / f"{video_id}.fail"
    if cached.exists():
        return cached.read_text()
    if failed.exists() and time.time() - failed.stat().st_mtime < 600:
        return ""
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        subprocess.run(
            ["yt-dlp", "--skip-download", "--no-playlist", "--no-warnings",
             "--write-auto-sub", "--write-sub", "--sub-langs", "en.*,en",
             "--sub-format", "vtt", "--convert-subs", "vtt",
             "--socket-timeout", "15",
             "-o", str(store.caption_dir / video_id), url],
            timeout=45, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        failed.write_text("fetch failed\n")
        return ""
    vtts = sorted(store.caption_dir.glob(f"{video_id}*.vtt"))
    if not vtts:
        failed.write_text("no captions\n")
        return ""
    text = watchlib.parse_vtt(vtts[0].read_text(errors="replace"))
    cached.write_text(text)
    failed.unlink(missing_ok=True)
    return text


def model_binary():
    for name in ("llama-cli", "llama-completion"):
        path = shutil.which(name)
        if path:
            return path
    return ""


def run_model(store, age, title, transcript):
    binary = model_binary()
    if not binary or not store.model_path.is_file():
        return None
    # -sys/-p let the GGUF chat template wrap the turn. Pre-wrapping it
    # would feed the model the template twice.
    cmd = [
        binary, "-m", str(store.model_path),
        "-c", "1024", "-n", "8", "--temp", "0", "-t", "2",
        "--no-display-prompt", "--single-turn", "--simple-io", "--log-disable",
        "--reasoning", "off",
        "--grammar-file", str(GRAMMAR),
        "-sys", "Answer yes or no.",
        "-p", watchlib.decision_prompt(age, title, transcript),
    ]
    try:
        result = subprocess.run(
            cmd, timeout=90, check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            preexec_fn=lambda: os.nice(10),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return watchlib.parse_model_decision(result.stdout, age)


def check_video(store, video_id, title, age, config):
    transcript = fetch_transcript(store, video_id)
    model = run_model(store, age, title, transcript) if age is not None else None
    verdict = watchlib.combine_verdict(config, age, video_id, title, transcript, model)
    return verdict


def still_counting(config, state):
    """Used when a command rewrites state between ticks."""
    signals = session_signals()
    if not isinstance(signals, dict) or not watchlib.armed(config):
        return False
    remaining = watchlib.day_remaining(config, state)
    over = remaining is not None and remaining <= 0
    if watchlib.handoff_pending(state):
        return False
    return not signals.get("locked") and not signals.get("idle") and not over


def run_daemon(store):
    store._prepare()
    lock_file = open(store.state_dir / "daemon.lock", "a+")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    stop = {"flag": False}

    def _stop(signum, frame):
        stop["flag"] = True

    import signal
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    job = None
    last_video = 0
    last_tick = time.monotonic()
    carried = 0.0
    cached_video = None
    hold_check = False
    last_signature = None
    pending_since = 0
    store.log({"event": "start", "model": bool(model_binary() and store.model_path.is_file())})

    def drop_stuck_quiz(config, state):
        # A quiz saved from the last run must not cover the desktop again.
        watchlib.release_stuck_quiz(state)
        return config, state, [], False

    store.update(drop_stuck_quiz)
    seen_shell = ""

    def note_shell():
        nonlocal seen_shell
        pid = shell_pid()
        if not pid or pid == seen_shell:
            return
        if adopt_live_notice(store):
            seen_shell = pid

    note_shell()

    while not stop["flag"]:
        time.sleep(TICK_SEC)
        if stop["flag"]:
            break
        note_shell()
        # The service starts without the desktop session. Idle and window
        # titles both depend on it, and the clock does not count without idle.
        ensure_desktop_session()
        now_mono = time.monotonic()
        carried += now_mono - last_tick
        last_tick = now_mono
        elapsed = int(carried)
        carried -= elapsed
        signals = session_signals()
        # The player list is cheap. A new title or a press of play is noticed
        # on this tick. History is read then, and again each second until the
        # page is known, so the pause lands before the video gets going.
        players_now = mpris_players()
        signature = tuple(
            (p.get("player") or "", str(p.get("status") or "").lower(), p.get("title") or "")
            for p in players_now
        )
        live = watchlib.playing_browser(players_now)
        browser_playing = live is not None
        windows = client_windows()
        active = active_window()
        youtube_open = watchlib.any_youtube_window(windows)
        # A paused player can outlive the tab. With no YouTube window and
        # nothing playing, drop that player so the old verdict cannot stick.
        if not youtube_open and not browser_playing:
            cached_video = None
        if (
            hold_check
            or signature != last_signature
            or (pending_since and now_mono - pending_since < 15)
            or now_mono - last_video >= VIDEO_EVERY
        ):
            cached_video = watchlib.pick_video(players_now, active_window(), latest_history())
            last_video = now_mono
            last_signature = signature
            if browser_playing and not (cached_video and cached_video.get("id")):
                pending_since = pending_since or now_mono
            else:
                pending_since = 0
        now = datetime.now()

        def mutate(config, state, elapsed=elapsed, signals=signals, video=cached_video, now=now, live=live, youtube_open=youtube_open, windows=windows, active=active):
            state["model_ready"] = bool(model_binary() and store.model_path.is_file())
            moderate = (
                bool(config.get("moderator"))
                and watchlib.armed(config)
                and watchlib.judge_age(config, state) is not None
            )
            state = watchlib.note_playback(
                state, video, moderate, youtube_open=youtube_open, live=live, windows=windows, active=active
            )
            watchlib.note_corner(state, windows)
            state["live_player"] = live["player"] if live else ""
            state["live_playing"] = bool(live)
            state["live_title"] = live["title"] if live else ""
            page_url = str(live.get("url") or "") if live else ""
            # A game page is not YouTube, even when the compositor could not
            # list windows (that used to count as YouTube) or an ad has a video id.
            if watchlib.page_url_is_other(page_url) or watchlib.on_game_page(live, state.get("video"), windows, active):
                state["live_youtube"] = False
            elif live and watchlib.parse_video_id(page_url):
                state["live_youtube"] = True
            else:
                state["live_youtube"] = bool(youtube_open)
            if moderate:
                state = watchlib.reuse_decision(
                    state, watchlib.judge_age(config, state), config.get("allowed_videos") or []
                )
            state, effects, counting = watchlib.apply_tick(config, state, signals, now, elapsed)
            return config, state, effects, counting

        _config, state, effects, _view = store.update(mutate)
        run_effects(store, effects)
        hold_check = (state.get("video") or {}).get("status") in ("checking", "blocked")

        if job is not None and not job["thread"].is_alive():
            finished = job
            job = None
            verdict = finished["holder"].get("verdict")
            if verdict:
                video_id = finished["id"]

                def apply(config, state, video_id=video_id, verdict=verdict):
                    state = watchlib.apply_verdict(state, video_id, verdict)
                    state = watchlib.remember_decision(
                        state, video_id, verdict, watchlib.judge_age(config, state)
                    )
                    out = watchlib.announce_video(state)
                    if verdict.get("status") == "blocked" and config.get("enforce_video") and state.get("playing"):
                        out.append({"type": "pause", "player": state.get("player") or ""})
                    return config, state, out, still_counting(config, state)

                _c, state, effects, _v = store.update(apply)
                run_effects(store, effects)
                store.log({
                    "event": "verdict",
                    "id": video_id,
                    "status": verdict.get("status"),
                    "reason": verdict.get("reason"),
                    "by": verdict.get("by"),
                })

        if state.get("needs_check") and job is None:
            video = state.get("video") or {}
            video_id = video.get("id") or ""
            title = video.get("title") or ""
            view = store.read_view()
            age = view.get("judge_age")
            if not video_id:
                # check_video needs an id. Leaving needs_check set keeps the
                # page on "checking" with nothing running.
                def end_idless(config, state):
                    watchlib.finish_idless_check(state)
                    return config, state, [], still_counting(config, state)

                store.update(end_idless)
                continue
            if video_id and age is not None and view.get("moderator") and view.get("armed"):
                quick = watchlib.keyword_verdict(title, age)
                if quick:
                    quick_verdict = {
                        "status": "blocked",
                        "reason": quick["reason"],
                        "min_age": quick["min_age"],
                        "by": "keyword",
                        "transcript": False,
                    }

                    def apply_quick(config, state, video_id=video_id, verdict=quick_verdict):
                        if video_id in (config.get("allowed_videos") or []):
                            return config, state, [], still_counting(config, state)
                        state = watchlib.apply_verdict(state, video_id, verdict)
                        state = watchlib.remember_decision(
                            state, video_id, verdict, watchlib.judge_age(config, state)
                        )
                        out = watchlib.announce_video(state)
                        if config.get("enforce_video") and state.get("playing"):
                            out.append({"type": "pause", "player": state.get("player") or ""})
                        state["needs_check"] = False
                        return config, state, out, still_counting(config, state)

                    _c, state, effects, _v = store.update(apply_quick)
                    run_effects(store, effects)
                    store.log({"event": "verdict", "id": video_id, "status": "blocked", "reason": quick["reason"], "by": "keyword"})
                    continue

                snapshot = {}

                def take(config, state):
                    snapshot["allowed_videos"] = list(config.get("allowed_videos") or [])
                    state["needs_check"] = False
                    return config, state, [], still_counting(config, state)

                store.update(take)
                holder = {"verdict": None}
                config_copy = {"allowed_videos": list(snapshot.get("allowed_videos") or [])}

                def work(holder=holder, video_id=video_id, title=title, age=age, config_copy=config_copy):
                    try:
                        holder["verdict"] = check_video(store, video_id, title, age, config_copy)
                    except Exception:
                        holder["verdict"] = watchlib.combine_verdict(
                            config_copy, age, video_id, title, "", None
                        )

                thread = threading.Thread(target=work, daemon=True)
                job = {"thread": thread, "id": video_id, "holder": holder}
                thread.start()

    store.log({"event": "stop"})
    return 0


def _pin():
    return os.environ.get("KIDS_WATCH_PIN", "")


def _new_pin():
    return os.environ.get("KIDS_WATCH_NEW_PIN", "")


def _game_age(config, state):
    kid = watchlib.active_kid(config, state)
    if kid and kid.get("age") is not None:
        return int(kid["age"])
    age = watchlib.judge_age(config, state)
    if age is not None:
        return int(age)
    from games.earn import DEFAULT_AGE
    return DEFAULT_AGE


def _game_listen(store, args):
    """Record the mic, transcribe with Omarchy's dictation app, then score reading."""
    from games import check as game_check
    from games.stt import find_transcriber, record_audio, transcribe_file

    # A number of seconds can be given. Without one, a longer story gets longer.
    asked = None
    if args:
        try:
            asked = float(args[0])
        except ValueError:
            asked = None
    timing = {"seconds": asked if asked is not None else 10.0}

    def mark_listening(config, state):
        session = watchlib.session_from_game(state.get("game"))
        if session is None or session.kind != "reading":
            raise watchlib.CommandError("Start a reading game first")
        if asked is None:
            timing["seconds"] = float(watchlib.listen_seconds(session.prompt))
        watchlib.store_game_session(
            state, session, status="listening", message="Listening… read the story"
        )
        return config, state, [], still_counting(config, state)

    try:
        store.update(mark_listening)
    except watchlib.CommandError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    transcriber = find_transcriber()
    audio_dir = store.state_dir / "games"
    audio_dir.mkdir(parents=True, exist_ok=True)
    wav = audio_dir / "reading.wav"
    transcript = ""
    error = ""
    try:
        if not transcriber.get("name"):
            raise OSError(
                "Superwhisper is not available. It is the dictation app Omarchy uses."
            )
        record_audio(wav, seconds=timing["seconds"])
        transcript = transcribe_file(wav, work_dir=audio_dir / "stt")
        if not transcript.strip():
            error = "I did not catch that — try again a little louder"
    except OSError as exc:
        error = str(exc)

    def finish(config, state, transcript=transcript, error=error):
        session = watchlib.session_from_game(state.get("game"))
        if session is None or session.kind != "reading":
            raise watchlib.CommandError("Start a reading game first")
        if error and not transcript.strip():
            watchlib.store_game_session(
                state, session, status="try_again", message=error
            )
            return config, state, [], still_counting(config, state)
        result = game_check(session, {"transcript": transcript})
        state, effects = _finish_game_check(config, state, result)
        return config, state, effects, still_counting(config, state)

    try:
        _config, _state, effects, view = store.update(finish)
    except watchlib.CommandError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    run_effects(store, effects)
    print(json.dumps(view))
    return 0


def _finish_game_check(config, state, result):
    """Apply a puzzle check result; bank earned time on success."""
    session = watchlib.session_from_game(state.get("game"))
    if session is None:
        raise watchlib.CommandError("Start a game first")
    played = state.get("game") or {}
    if result.get("ok"):
        tries = int(played.get("tries") or 0)
        # A round that already dropped a level must not drop it again.
        if played.get("eased") and tries >= watchlib.SKILL_STRUGGLE_TRIES:
            tries = 1
        watchlib.note_game_result(
            state, played.get("kid") or "", session.kind, tries, config
        )
        granted = watchlib.apply_game_reward(state, session.reward_sec)
        mins = max(1, round(granted / 60)) if granted else 0
        if granted:
            message = f"{result.get('message') or 'Yes!'} +{mins} min earned"
        else:
            message = "You got it! Today's earn cap is full."
        watchlib.clear_game(state, message=message)
        state["game"]["status"] = "won"
        state["game"]["kind"] = session.kind
        state["game"]["reward_sec"] = granted
        return state, [{
            "type": "notify",
            "title": "Learning games",
            "body": message,
            "critical": False,
        }]
    watchlib.store_game_session(
        state, session, status="try_again", message=result.get("message") or "Try again"
    )
    # A miss counts toward easier questions next time. An empty answer or
    # silence does not. One or two misses stay on this level.
    if not result.get("skip"):
        state["game"]["tries"] = int(state["game"].get("tries") or 0) + 1
        tries = int(state["game"]["tries"])
        if tries >= watchlib.SKILL_STRUGGLE_TRIES and not state["game"].get("eased"):
            watchlib.note_game_result(
                state, played.get("kid") or "", session.kind, tries, config
            )
            state["game"]["eased"] = True
            state["game"]["message"] = "Let's try an easier one."
    if result.get("transcript") and not state["game"].get("eased"):
        state["game"]["message"] = result["message"]
    return state, []


def dispatch(store, args):
    cmd = args[0] if args else "status"
    if cmd == "run":
        return run_daemon(store)
    if cmd == "status":
        print(json.dumps(store.read_view()))
        return 0
    if cmd == "retire-notice":
        retire_notice(store, args[1] if len(args) > 1 else "")
        return 0
    if cmd == "check-pin":
        view = store.read_view()
        if not view.get("pin_set"):
            print("no pin", file=sys.stderr)
            return 2
        config = _merge_config(store._read_json(store.config_path, {}))
        return 0 if watchlib.pin_ok(_pin(), config.get("pin")) else 1
    if cmd == "game-listen":
        return _game_listen(store, args[1:])

    def mutate(config, state):
        effects = []
        watchlib.bind_question_levels(config, state)
        player = watchlib.active_kid(config, state) or {}
        if cmd == "set-pin":
            watchlib.set_pin(config, _pin(), _new_pin())
        elif cmd == "add-kid":
            watchlib.add_kid(config, _pin(), args[1], args[2])
            watchlib._ensure_kid(config, state)
        elif cmd == "remove-kid":
            watchlib.remove_kid(config, _pin(), args[1])
            watchlib._ensure_kid(config, state)
        elif cmd == "set-age":
            watchlib.set_kid_age(config, _pin(), args[1], args[2])
        elif cmd == "set-pal":
            watchlib.set_kid_pal(config, _pin(), args[1], args[2], args[3] if len(args) > 3 else 1)
        elif cmd == "set-minutes":
            watchlib.set_number(config, _pin(), args[1], args[2], 0, 600 if args[1] == "daily_minutes" else 180)
        elif cmd == "set-choice":
            watchlib.set_choice(config, _pin(), args[1], args[2])
        elif cmd == "add-time":
            watchlib.add_time(config, state, _pin(), args[1])
        elif cmd == "allow-video":
            video_id = args[1] if len(args) > 1 else (state.get("video") or {}).get("id")
            watchlib.allow_video(config, _pin(), video_id)
            if (state.get("video") or {}).get("id") == video_id:
                allowed_verdict = {
                    "status": "ok",
                    "reason": "A parent allowed this video",
                    "min_age": 0,
                    "by": "allow",
                    "transcript": (state.get("video") or {}).get("transcript"),
                }
                state = watchlib.apply_verdict(state, video_id, allowed_verdict)
                state = watchlib.remember_decision(
                    state, video_id, allowed_verdict, watchlib.judge_age(config, state)
                )
        elif cmd == "end-turn":
            before = state.get("active_kid")
            state = watchlib.end_turn(config, state)
            kid = watchlib.active_kid(config, state)
            if kid and state.get("active_kid") != before:
                effects.append({
                    "type": "notify",
                    "body": f"{kid['name']}'s turn",
                    "title": "Next turn",
                    "critical": False,
                })
        elif cmd == "handoff-password":
            effects.extend(watchlib.accept_handoff_password(config, state, _pin()))
        elif cmd == "handoff-dismiss":
            effects.extend(watchlib.release_handoff(config, state))
        elif cmd == "game-start":
            if not watchlib.armed(config):
                raise watchlib.CommandError("Add a kid first")
            kind = args[1] if len(args) > 1 else ""
            from games import start as game_start, get as game_get
            if game_get(kind) is None:
                raise watchlib.CommandError("Choose math or reading")
            level = watchlib.game_level(
                state, player.get("id") or "", kind, _game_age(config, state)
            )
            session = game_start(kind, level, avoid=state.get("game_recent") or [])
            watchlib.store_game_session(state, session, status="playing")
            state["game"]["kid"] = player.get("id") or ""
            watchlib.remember_prompt(state, session.prompt)
        elif cmd == "game-answer":
            session = watchlib.session_from_game(state.get("game"))
            if session is None or session.kind != "math":
                raise watchlib.CommandError("Start a math game first")
            from games import check as game_check
            answer = args[1] if len(args) > 1 else ""
            result = game_check(session, {"answer": answer})
            state, more = _finish_game_check(config, state, result)
            effects.extend(more)
        elif cmd == "game-score-text":
            # Test / fallback path: score a reading attempt from typed text.
            session = watchlib.session_from_game(state.get("game"))
            if session is None or session.kind != "reading":
                raise watchlib.CommandError("Start a reading game first")
            from games import check as game_check
            text = " ".join(args[1:]) if len(args) > 1 else ""
            result = game_check(session, {"transcript": text})
            state, more = _finish_game_check(config, state, result)
            effects.extend(more)
        elif cmd == "game-cancel":
            watchlib.clear_game(state, message="")
        elif cmd == "level-yes":
            if not player.get("id"):
                raise watchlib.CommandError("Add a kid first")
            watchlib.accept_level_up(config, state, player.get("id"))
        elif cmd == "level-not-yet":
            watchlib.decline_level_up(state, player.get("id") or "")
        elif cmd == "pal-seen":
            if not player.get("id"):
                raise watchlib.CommandError("Add a kid first")
            watchlib.mark_pal_seen(state, player.get("id"), args[1] if len(args) > 1 else "")
        elif cmd == "question-easy":
            if not player.get("id"):
                raise watchlib.CommandError("Add a kid first")
            watchlib.note_game_result(state, player.get("id"), "questions", 0, config)
        elif cmd == "question-hard":
            if not player.get("id"):
                raise watchlib.CommandError("Add a kid first")
            watchlib.note_game_result(
                state, player.get("id"), "questions", watchlib.SKILL_STRUGGLE_TRIES, config
            )
        elif cmd == "challenge-dismiss":
            watchlib.dismiss_challenge(state)
        else:
            raise watchlib.CommandError(f"Unknown command {cmd}")
        return config, state, effects, still_counting(config, state)

    try:
        _config, _state, effects, view = store.update(mutate)
    except watchlib.CommandError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except IndexError:
        print("Missing argument", file=sys.stderr)
        return 1
    run_effects(store, effects)
    print(json.dumps(view))
    return 0


def main(argv):
    home = os.environ.get("KIDS_WATCH_HOME") or None
    store = Store(home)
    return dispatch(store, argv[1:])


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except BrokenPipeError:
        sys.exit(0)

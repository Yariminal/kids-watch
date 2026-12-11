import json
import os
import socket
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

import watchlib

# The daemon module is kids-watch.py, which is not an importable name.
import importlib.util
spec = importlib.util.spec_from_file_location(
    "kids_watch", Path(__file__).with_name("kids-watch.py")
)
kids_watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kids_watch)


def at(hour, minute=0, day=22):
    return datetime(2026, 11, day, hour, minute, 0)


def armed_config():
    config = watchlib.default_config()
    config["pin"] = watchlib.hash_pin("1234")
    config["kids"] = [
        {"id": "sam", "name": "Sam", "age": 6},
        {"id": "jo", "name": "Jo", "age": 10},
    ]
    config["daily_minutes"] = 90
    config["turn_minutes"] = 30
    return config


class Rules(unittest.TestCase):
    def test_counts_only_while_someone_is_here(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state, effects, counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 2
        )
        self.assertEqual(state["daily_used"], 2)
        self.assertTrue(counting)
        self.assertEqual(effects, [])

        state, _effects, counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": True}, at(9), 2
        )
        self.assertEqual(state["daily_used"], 2)
        self.assertFalse(counting)

        state, _effects, counting = watchlib.apply_tick(
            config, state, {"locked": True, "idle": False}, at(9), 2
        )
        self.assertEqual(state["daily_used"], 2)
        self.assertFalse(counting)

    def test_the_clock_counts_during_a_video_check(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["earned_sec"] = 90
        state["bonus_sec"] = 15 * 60
        state["playing"] = True
        state["live_playing"] = True
        state["live_youtube"] = True
        state["video"] = {
            "id": "abcdefghijk",
            "title": "Volcano lesson",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["challenge"] = "play"
        state["challenge_id"] = "abcdefghijk"
        state["challenge_until"] = time.time() + 180
        state, _effects, counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 2
        )
        self.assertTrue(counting)
        self.assertEqual(state["daily_used"], 2)
        self.assertEqual(state["turn_used"], 2)
        self.assertEqual(state["earned_sec"], 90)
        self.assertEqual(state["bonus_sec"], 15 * 60)
        self.assertEqual(state["video"]["status"], "checking")

    def test_unknown_session_does_not_count_or_lock(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60
        state, effects, counting = watchlib.apply_tick(config, state, None, at(9), 2)
        self.assertEqual(state["daily_used"], 90 * 60)
        self.assertFalse(counting)
        self.assertEqual(effects, [])

    def test_sleep_is_not_billed_as_screen_time(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 500
        )
        self.assertEqual(state["daily_used"], watchlib.MAX_ELAPSED_SEC)

    def test_locks_when_the_day_runs_out_and_not_before_the_pin(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60 - 1
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertTrue(state["over_day"])
        self.assertIn({"type": "lock"}, effects)
        self.assertTrue(any(e["type"] == "notify" and e["critical"] for e in effects))

        bare = watchlib.default_config()
        bare["kids"] = config["kids"]
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60
        _state, effects, _counting = watchlib.apply_tick(
            bare, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertNotIn({"type": "lock"}, effects)

        no_kids = armed_config()
        no_kids["kids"] = []
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60
        _state, effects, _counting = watchlib.apply_tick(
            no_kids, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertNotIn({"type": "lock"}, effects)

    def test_relock_waits_for_the_grace_and_a_turned_off_lock_stays_off(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60
        state["over_day"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 3
        )
        self.assertNotIn({"type": "lock"}, effects)
        self.assertEqual(state["lock_grace"], 3)

        state["lock_grace"] = 14
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertIn({"type": "lock"}, effects)

        config["enforce_time"] = False
        state["lock_grace"] = 100
        state["over_day"] = True
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 3
        )
        self.assertNotIn({"type": "lock"}, effects)

    def test_turn_rotates_and_a_new_day_clears_the_clock(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["active_kid"] = "sam"
        state["turn_used"] = 30 * 60 - 1
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["active_kid"], "jo")
        self.assertEqual(state["turn_used"], 0)
        self.assertTrue(any("Jo's turn" in e.get("body", "") for e in effects))

        state["daily_used"] = 40
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9, day=23), 1
        )
        self.assertEqual(state["day"], "2026-11-23")
        self.assertEqual(state["daily_used"], 1)
        self.assertFalse(state["over_day"])

    def test_warns_once_when_crossing_five_minutes(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["daily_used"] = 90 * 60 - 301
        state["prev_day_remaining"] = 301
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertTrue(any("5 minutes" in e.get("body", "") for e in effects))
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertFalse(any("5 minutes" in e.get("body", "") for e in effects))

    def test_one_kid_has_no_turn_timer(self):
        config = armed_config()
        config["kids"] = [config["kids"][0]]
        state = watchlib.default_state(at(9))
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 2
        )
        self.assertEqual(state["turn_used"], 0)
        self.assertIsNone(watchlib.turn_remaining(config, state))

    def test_blocked_video_pauses_only_while_it_plays(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state["video"] = {
            "id": "abcdefghijk",
            "title": "Nope",
            "status": "blocked",
            "reason": "strong language",
            "min_age": 18,
            "by": "keyword",
            "transcript": True,
        }
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertIn({"type": "pause", "player": "org.mpris.MediaPlayer2.chromium"}, effects)

        state["video"]["status"] = "checking"
        state["held_id"] = ""
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["held_id"], "abcdefghijk")
        self.assertEqual(state["challenge"], "play")
        self.assertTrue(any(e.get("type") == "pause" for e in effects))
        self.assertTrue(any(e.get("title") == "Checking this video" for e in effects))
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertFalse(any(e.get("title") == "Checking this video" for e in effects))

        state["video"]["status"] = "ok"
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertIn({"type": "play", "player": "org.mpris.MediaPlayer2.chromium"}, effects)
        self.assertEqual(_state["held_id"], "")
        self.assertEqual(_state["challenge"], "ok")

        config["allowed_videos"] = ["abcdefghijk"]
        state["video"]["status"] = "blocked"
        state["held_id"] = ""
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertNotIn({"type": "pause", "player": "org.mpris.MediaPlayer2.chromium"}, effects)

        locked = watchlib.default_state(at(9))
        locked, _effects, _counting = watchlib.apply_tick(
            config, locked, {"locked": True, "idle": False}, at(9), 1
        )
        self.assertTrue(locked["session_locked"])


class Decisions(unittest.TestCase):
    def test_keywords_block_obvious_text_and_leave_ordinary_words(self):
        blocked = watchlib.keyword_verdict("what the fuck was that", 10)
        self.assertIsNotNone(blocked)
        self.assertFalse(blocked["ok"])
        self.assertIsNone(watchlib.keyword_verdict("hello from Essex, a duck learns to count", 6))
        self.assertIsNone(watchlib.keyword_verdict("the class counted seashells", 6))

    def test_keyword_beats_a_lenient_model_and_a_parent_allow_beats_both(self):
        config = armed_config()
        verdict = watchlib.combine_verdict(
            config, 6, "abcdefghijk", "Fun", "what the fuck",
            {"ok": True, "min_age": 4, "reason": "cartoon"},
        )
        self.assertEqual(verdict["status"], "blocked")
        self.assertEqual(verdict["by"], "keyword")

        model_block = watchlib.combine_verdict(
            config, 6, "abcdefghijk", "A cartoon", "a duck learns to count",
            {"ok": False, "min_age": 14, "reason": "scary <img>"},
        )
        self.assertEqual(model_block["status"], "blocked")
        self.assertNotIn("<", model_block["reason"])

        config["allowed_videos"] = ["abcdefghijk"]
        allowed = watchlib.combine_verdict(
            config, 6, "abcdefghijk", "Fun", "what the fuck",
            {"ok": False, "min_age": 18, "reason": "no"},
        )
        self.assertEqual(allowed["status"], "ok")
        self.assertEqual(allowed["by"], "allow")

    def test_model_min_age_blocks_even_when_ok_is_true(self):
        config = armed_config()
        verdict = watchlib.combine_verdict(
            config, 6, "abcdefghijk", "Title", "a story",
            {"ok": True, "min_age": 12, "reason": "romance"},
        )
        self.assertEqual(verdict["status"], "blocked")

    def test_missing_model_does_not_block_a_clean_title(self):
        config = armed_config()
        verdict = watchlib.combine_verdict(config, 6, "abcdefghijk", "Counting ducks", "", None)
        self.assertEqual(verdict["status"], "ok")
        self.assertIn("title", verdict["reason"])

    def test_youngest_age_is_the_default_judge(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        self.assertEqual(watchlib.judge_age(config, state), 6)
        config["judge"] = "active"
        state["active_kid"] = "jo"
        self.assertEqual(watchlib.judge_age(config, state), 10)

    def test_video_id_and_captions_and_playback_choice(self):
        self.assertEqual(watchlib.parse_video_id("https://www.youtube.com/watch?v=XqZsoesa55w"), "XqZsoesa55w")
        self.assertEqual(watchlib.parse_video_id("https://www.youtube.com/shorts/abcdefghijk"), "abcdefghijk")
        self.assertEqual(watchlib.parse_video_id("https://youtu.be/abcdefghijk?t=3"), "abcdefghijk")
        self.assertEqual(watchlib.parse_video_id("https://example.com"), "")
        text = watchlib.parse_vtt(
            "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello there\n\n"
            "00:00:01.000 --> 00:00:02.000\nHello there\nA duck\n"
        )
        self.assertEqual(text, "Hello there A duck")

        playing = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium", "status": "Playing",
              "url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark"}],
            {"class": "chromium", "title": "Something else"},
            None,
        )
        self.assertEqual(playing["id"], "XqZsoesa55w")
        self.assertTrue(playing["playing"])

        history = watchlib.pick_video(
            [],
            {"class": "chromium", "title": "Baby Shark - YouTube — Chromium"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 10},
        )
        self.assertEqual(history["id"], "XqZsoesa55w")
        attached = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Playing",
              "url": "", "title": "Baby Shark"}],
            {"class": "chromium", "title": "(9) Baby Shark - YouTube - Chromium"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 10},
        )
        self.assertEqual(attached["player"], "org.mpris.MediaPlayer2.chromium.instance1")
        self.assertTrue(attached["playing"])
        paused_pick = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Paused",
              "url": "", "title": "Baby Shark"}],
            {"class": "chromium", "title": "Baby Shark - YouTube - Chromium"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 10},
        )
        self.assertFalse(paused_pick["playing"])
        self.assertIsNone(watchlib.pick_video(
            [],
            {"class": "foot", "title": "terminal"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark", "age_sec": 10},
        ))
        # The YouTube window is not focused. The player title still matches the visit.
        unfocused = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Playing",
              "url": "", "title": "Baby Shark"}],
            {"class": "foot", "title": "terminal"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 10},
        )
        self.assertEqual(unfocused["id"], "XqZsoesa55w")
        self.assertEqual(unfocused["player"], "org.mpris.MediaPlayer2.chromium.instance1")
        self.assertTrue(unfocused["playing"])
        stayed_open = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Paused",
              "url": "", "title": "Baby Shark"}],
            {"class": "foot", "title": "terminal"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 1000},
        )
        self.assertEqual(stayed_open["id"], "XqZsoesa55w")
        self.assertEqual(stayed_open["player"], "org.mpris.MediaPlayer2.chromium.instance1")
        self.assertFalse(stayed_open["playing"])
        self.assertIsNone(watchlib.pick_video(
            [],
            {"class": "foot", "title": "terminal"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 1000},
        ))
        # A different title must not borrow the previous visit's id.
        self.assertIsNone(watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Playing",
              "url": "", "title": "Volcano lesson"}],
            {"class": "chromium", "title": "(9) Volcano lesson - YouTube - Chromium"},
            {"url": "https://www.youtube.com/watch?v=XqZsoesa55w", "title": "Baby Shark - YouTube", "age_sec": 10},
        ))

    def test_a_new_video_is_paused_before_its_page_is_known(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["video"] = {
            "id": "abcdefghijk",
            "title": "Baby Shark - YouTube",
            "status": "ok",
            "reason": "Ok for this age",
            "min_age": 3,
            "by": "model",
            "transcript": True,
        }
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium.instance1"
        state["live_playing"] = True
        state["live_player"] = "org.mpris.MediaPlayer2.chromium.instance1"
        state["live_title"] = "Baby Shark"
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertFalse(any(e.get("type") == "pause" for e in effects))
        self.assertFalse(any(e.get("type") == "play" for e in effects))
        state["live_title"] = "Volcano lesson"
        _state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertIn({"type": "pause", "player": "org.mpris.MediaPlayer2.chromium.instance1"}, effects)
        self.assertEqual(_state["held_player"], "org.mpris.MediaPlayer2.chromium.instance1")
        self.assertEqual(_state["challenge"], "play")
        self.assertEqual(_state["challenge_id"], "")
        self.assertFalse(any(e.get("type") == "play" for e in effects))

    def test_questions_stay_up_after_the_pause(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium.instance1"
        state["live_playing"] = True
        state["live_player"] = "org.mpris.MediaPlayer2.chromium.instance1"
        state["live_title"] = "Volcano lesson"
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "play")
        self.assertEqual(state["challenge_id"], "")

        found = {
            "id": "abcdefghijk",
            "title": "Volcano lesson",
            "player": "org.mpris.MediaPlayer2.chromium.instance1",
            "playing": False,
        }
        windows = [{"class": "chromium", "title": "(3) Volcano lesson - YouTube - Chromium"}]
        state = watchlib.note_playback(
            state, found, True, youtube_open=True, live=None, windows=windows
        )
        state["playing"] = False
        state["live_playing"] = False
        state["live_title"] = ""
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["video"]["id"], "abcdefghijk")
        self.assertEqual(state["video"]["status"], "checking")
        self.assertEqual(state["challenge"], "play")
        self.assertEqual(state["challenge_id"], "abcdefghijk")
        self.assertEqual(state["held_id"], "abcdefghijk")
        self.assertIn({"type": "pause", "player": "org.mpris.MediaPlayer2.chromium.instance1"}, effects)
        self.assertFalse(any(effect.get("type") == "play" for effect in effects))

    def test_apostrophe_in_a_bus_title_still_matches(self):
        plain = watchlib.unescape_dbus("Baby Shark")
        curly = watchlib.unescape_dbus("London\\342\\200\\231s")
        already = watchlib.unescape_dbus("\\u2019")
        self.assertEqual(plain, "Baby Shark")
        self.assertEqual(curly, "London\u2019s")
        self.assertEqual(already, "\u2019")
        picked = watchlib.pick_video(
            [{"player": "org.mpris.MediaPlayer2.chromium.instance1", "status": "Paused",
              "url": "", "title": curly + " mansion"}],
            {"class": "foot", "title": "terminal"},
            {"url": "https://www.youtube.com/watch?v=m_XH7XjyBJo",
             "title": "London's mansion - YouTube", "age_sec": 263},
        )
        self.assertEqual(picked["id"], "m_XH7XjyBJo")

    def test_closing_youtube_clears_a_paused_verdict(self):
        state = watchlib.default_state(at(9))
        state["video"] = {
            "id": "abcdefghijk",
            "title": "Nope",
            "status": "blocked",
            "reason": "Not for this age",
            "min_age": 18,
            "by": "model",
            "transcript": False,
        }
        state["challenge"] = "nok"
        state["challenge_id"] = "abcdefghijk"
        state["decisions"] = {"abcdefghijk": {"status": "blocked", "age": 6}}
        blocked = dict(state["video"])
        lingering = {
            "id": "abcdefghijk", "title": "Nope", "player": "chromium", "playing": False,
        }
        cleared = watchlib.note_playback(state, lingering, True, youtube_open=False, live=None)
        self.assertEqual(cleared["video"]["id"], "")
        self.assertEqual(cleared["video"]["status"], "idle")
        self.assertEqual(cleared["challenge"], "")
        self.assertEqual(cleared["decisions"]["abcdefghijk"]["status"], "blocked")

        kept = watchlib.default_state(at(9))
        kept["video"] = blocked
        kept = watchlib.note_playback(kept, lingering, True, youtube_open=True, live=None)
        self.assertEqual(kept["video"]["status"], "blocked")
        self.assertEqual(kept["video"]["id"], "abcdefghijk")

    def test_back_from_a_video_clears_the_paused_line(self):
        blocked = {
            "id": "NwQKirh2dxE",
            "title": "(10) Testing Everything In GTA 6 - YouTube",
            "status": "blocked",
            "reason": "Not for this age",
            "min_age": 18,
            "by": "model",
            "transcript": False,
        }
        homepage = [{"class": "chromium", "title": "(10) YouTube - Chromium"}]
        state = watchlib.default_state(at(9))
        state["video"] = dict(blocked)
        state["challenge"] = "nok"
        state["challenge_id"] = blocked["id"]
        cleared = watchlib.note_playback(
            state, None, True, youtube_open=True, live=None, windows=homepage
        )
        self.assertEqual(cleared["video"]["status"], "idle")
        self.assertEqual(cleared["video"]["id"], "")
        self.assertEqual(cleared["challenge"], "")

        lingering = {
            "id": blocked["id"],
            "title": blocked["title"],
            "player": "chromium",
            "playing": False,
        }
        state = watchlib.default_state(at(9))
        state["video"] = dict(blocked)
        cleared = watchlib.note_playback(
            state, lingering, True, youtube_open=True, live=None, windows=homepage
        )
        self.assertEqual(cleared["video"]["id"], "")

        watch = [{"class": "chromium", "title": "(11) Testing Everything In GTA 6 - YouTube - Chromium"}]
        state = watchlib.default_state(at(9))
        state["video"] = dict(blocked)
        kept = watchlib.note_playback(
            state, lingering, True, youtube_open=True, live=None, windows=watch
        )
        self.assertEqual(kept["video"]["status"], "blocked")
        self.assertEqual(kept["video"]["id"], blocked["id"])

    def test_a_different_playing_title_drops_the_old_verdict(self):
        state = watchlib.default_state(at(9))
        state["video"] = {
            "id": "abcdefghijk",
            "title": "Nope",
            "status": "blocked",
            "reason": "Not for this age",
            "min_age": 18,
            "by": "model",
            "transcript": False,
        }
        state["challenge"] = "nok"
        state["challenge_id"] = "abcdefghijk"
        live = {"player": "org.mpris.MediaPlayer2.chromium", "title": "Volcano lesson"}
        dropped = watchlib.note_playback(state, None, True, youtube_open=True, live=live)
        self.assertEqual(dropped["video"]["id"], "")
        self.assertEqual(dropped["video"]["status"], "checking")
        self.assertIn("Volcano", dropped["video"]["title"])
        self.assertEqual(dropped["challenge"], "")
        dropped["challenge"] = "play"
        again = watchlib.note_playback(dropped, None, True, youtube_open=True, live=live)
        self.assertEqual(again["challenge"], "play")
        self.assertEqual(again["video"]["status"], "checking")

    def test_each_video_is_announced_once(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        video = {
            "id": "abcdefghijk", "title": "Baby Shark", "player": "p", "playing": True,
        }
        live = {"player": "p", "title": "Baby Shark"}
        state = watchlib.note_playback(state, video, True, youtube_open=True, live=live)
        state["live_playing"] = True
        state["live_player"] = "p"
        state["live_title"] = "Baby Shark"
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertTrue(any(e.get("title") == "Checking this video" for e in effects))
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertFalse(any(e.get("title") == "Checking this video" for e in effects))
        state = watchlib.apply_verdict(state, "abcdefghijk", {
            "status": "ok", "reason": "Ok for this age", "min_age": 3, "by": "model", "transcript": False,
        })
        effects = watchlib.announce_video(state)
        self.assertEqual(effects[0]["title"], "This video is ok")
        self.assertFalse(effects[0]["critical"])
        self.assertEqual(watchlib.announce_video(state), [])

        nxt = {
            "id": "zzzzzzzzzzz", "title": "Volcano lesson", "player": "p", "playing": True,
        }
        state = watchlib.note_playback(
            state, nxt, True, youtube_open=True, live={"player": "p", "title": "Volcano lesson"}
        )
        state["live_title"] = "Volcano lesson"
        state["live_playing"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertTrue(any(e.get("title") == "Checking this video" for e in effects))
        state = watchlib.apply_verdict(state, "zzzzzzzzzzz", {
            "status": "blocked", "reason": "Not for this age", "min_age": 18, "by": "model", "transcript": False,
        })
        effects = watchlib.announce_video(state)
        self.assertEqual(effects[0]["title"], "This video is not for this age")
        self.assertTrue(effects[0]["critical"])

        remembered = watchlib.default_state(at(9))
        remembered["decisions"] = {
            "abcdefghijk": {"status": "ok", "reason": "Ok for this age", "min_age": 3, "by": "model", "age": 6},
        }
        remembered = watchlib.note_playback(remembered, video, True, youtube_open=True, live=live)
        remembered = watchlib.reuse_decision(remembered, 6, [])
        remembered["live_playing"] = True
        remembered["live_player"] = "p"
        remembered["live_title"] = "Baby Shark"
        _state, effects, _counting = watchlib.apply_tick(
            config, remembered, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertTrue(any(e.get("title") == "This video is ok" for e in effects))
        self.assertFalse(any(e.get("title") == "Checking this video" for e in effects))

    def test_chrome_time_and_markup_in_a_reason(self):
        # 2026-01-01 00:00:00 UTC is a fixed chrome timestamp check via roundtrip.
        unix = 1767225600
        chrome = int((unix + watchlib.CHROME_EPOCH) * 1_000_000)
        self.assertAlmostEqual(watchlib.chrome_age_seconds(chrome, unix + 12), 12, places=3)
        parsed = watchlib.parse_model_json('noise {"ok": false, "min_age": 8, "reason": "fight"} tail')
        self.assertEqual(parsed["reason"], "fight")
        self.assertIsNone(watchlib.parse_model_json("not json"))
        echoed = (
            'prompt {"ok": true, "min_age": 3, "reason": "sample"} '
            '{"ok": false, "min_age": 16, "reason": "blood"}'
        )
        parsed = watchlib.parse_model_json(echoed)
        self.assertEqual(parsed["reason"], "blood")
        self.assertFalse(parsed["ok"])
        blocked = watchlib.parse_model_decision("using globbing pattern\nyes\n", 8)
        self.assertFalse(blocked["ok"])
        self.assertGreater(blocked["min_age"], 8)
        allowed = watchlib.parse_model_decision("no\n", 8)
        self.assertTrue(allowed["ok"])

    def test_prompt_names_the_age_and_drops_markup(self):
        prompt = watchlib.decision_prompt(6, "Sharks <img>", "one two")
        self.assertIn("6", prompt)
        self.assertNotIn("<", prompt)
        self.assertNotIn("{", prompt)


class ParentCommands(unittest.TestCase):
    def test_pin_and_kids(self):
        config = watchlib.default_config()
        with self.assertRaises(watchlib.CommandError):
            watchlib.add_kid(config, "", "Sam", 6)
        watchlib.set_pin(config, "", "1234")
        self.assertTrue(watchlib.pin_ok("1234", config["pin"]))
        self.assertFalse(watchlib.pin_ok("0000", config["pin"]))
        with self.assertRaises(watchlib.CommandError):
            watchlib.set_pin(config, "0000", "5678")
        watchlib.set_pin(config, "1234", "5678")
        self.assertTrue(watchlib.pin_ok("5678", config["pin"]))
        watchlib.add_kid(config, "5678", "Sam <b>", 6)
        watchlib.add_kid(config, "5678", "Sam", 10)
        self.assertEqual(config["kids"][0]["name"], "Sam b")
        self.assertNotIn("<", config["kids"][0]["name"])
        watchlib.add_kid(config, "5678", "Sam", 8)
        self.assertEqual(config["kids"][2]["id"], "sam-2")
        with self.assertRaises(watchlib.CommandError):
            watchlib.add_kid(config, "5678", "No", 40)
        state = watchlib.default_state(at(9))
        watchlib.add_time(config, state, "5678", 15)
        self.assertEqual(state["bonus_sec"], 15 * 60)
        view = watchlib.decorate(config, state, 100, True)
        self.assertNotIn("hash", json.dumps(view))
        self.assertEqual(view["kids"][0]["age"], 6)
        self.assertTrue(view["armed"])

    def test_commands_roundtrip_without_touching_the_real_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KIDS_WATCH_HOME"] = tmp
            os.environ["KIDS_WATCH_NEW_PIN"] = "1234"
            os.environ["KIDS_WATCH_PIN"] = ""
            store = kids_watch.Store(tmp)
            code = kids_watch.dispatch(store, ["set-pin"])
            self.assertEqual(code, 0)
            os.environ["KIDS_WATCH_PIN"] = "1234"
            code = kids_watch.dispatch(store, ["add-kid", "Sam", "6"])
            self.assertEqual(code, 0)
            code = kids_watch.dispatch(store, ["add-kid", "Jo", "10"])
            self.assertEqual(code, 0)
            code = kids_watch.dispatch(store, ["set-minutes", "daily_minutes", "45"])
            self.assertEqual(code, 0)
            view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
            self.assertEqual(view["daily_minutes"], 45)
            self.assertEqual(view["kid_count"], 2)
            self.assertNotIn("hash", json.dumps(view))
            os.environ["KIDS_WATCH_PIN"] = "9999"
            code = kids_watch.dispatch(store, ["add-time", "10"])
            self.assertEqual(code, 1)
            saved = json.loads(Path(tmp, ".config/kids-watch/config.json").read_text())
            self.assertEqual(saved["daily_minutes"], 45)


class LearningGames(unittest.TestCase):
    def test_earned_time_is_separate_from_parent_bonus_and_extends_the_day(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        self.assertEqual(state["earned_sec"], 0)
        self.assertEqual(state["bonus_sec"], 0)
        granted = watchlib.apply_game_reward(state, 90)
        self.assertEqual(granted, 90)
        self.assertEqual(state["earned_sec"], 90)
        self.assertEqual(state["bonus_sec"], 0)
        watchlib.add_time(config, state, "1234", 15)
        self.assertEqual(state["bonus_sec"], 15 * 60)
        budget = watchlib.day_budget(config, state)
        self.assertEqual(budget, 90 * 60 + 15 * 60 + 90)
        view = watchlib.decorate(config, state, 100, False)
        self.assertEqual(view["earned_sec"], 90)
        self.assertNotIn("secret", json.dumps(view["game"]))

    def test_earned_cap_and_new_day_reset(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["earned_sec"] = 30 * 60 - 10
        granted = watchlib.apply_game_reward(state, 60)
        self.assertEqual(granted, 10)
        self.assertEqual(state["earned_sec"], 30 * 60)
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9, day=23), 1
        )
        self.assertEqual(state["earned_sec"], 0)

    def test_math_and_reading_registry_and_forgiving_score(self):
        from games import kinds, start, check
        from games.scoring import reading_score

        labels = {item["kind"] for item in kinds()}
        self.assertEqual(labels, {"math", "reading"})
        session = start("math", 6)
        self.assertEqual(session.kind, "math")
        self.assertTrue(session.prompt)
        wrong = check(session, {"answer": "99999"})
        self.assertFalse(wrong["ok"])
        right = check(session, {"answer": session.secret["answer"]})
        self.assertTrue(right["ok"])

        soft = reading_score(
            "Sam found a shiny shell by the blue sea and put it in a pocket.",
            "sam found shiny shell by blue sea put it in pocket",
        )
        self.assertTrue(soft["ok"])
        accent = reading_score("The cat sat on a mat.", "da cat sat on a mat")
        self.assertTrue(accent["ok"])
        miss = reading_score("The little duck swam across the pond.", "hello banana")
        self.assertFalse(miss["ok"])

        tiny = start("reading", 4)
        self.assertLessEqual(len(tiny.prompt.split()), 10)
        big = start("reading", 13)
        self.assertGreater(len(big.prompt.split()), 10)

    def test_game_commands_award_earned_time_without_a_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KIDS_WATCH_HOME"] = tmp
            os.environ["KIDS_WATCH_NEW_PIN"] = "1234"
            os.environ["KIDS_WATCH_PIN"] = ""
            store = kids_watch.Store(tmp)
            self.assertEqual(kids_watch.dispatch(store, ["set-pin"]), 0)
            os.environ["KIDS_WATCH_PIN"] = "1234"
            self.assertEqual(kids_watch.dispatch(store, ["add-kid", "Sam", "7"]), 0)
            # Kid play does not need the PIN in the environment.
            os.environ.pop("KIDS_WATCH_PIN", None)
            self.assertEqual(kids_watch.dispatch(store, ["game-start", "math"]), 0)
            internal = json.loads(Path(tmp, ".local/state/kids-watch/internal.json").read_text())
            answer = internal["game"]["secret"]["answer"]
            view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
            self.assertEqual(view["game"]["kind"], "math")
            self.assertNotIn("secret", view["game"])
            self.assertEqual(kids_watch.dispatch(store, ["game-answer", answer]), 0)
            view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
            self.assertGreater(view["earned_sec"], 0)
            self.assertEqual(view["game"]["status"], "won")
            before = view["earned_sec"]

            self.assertEqual(kids_watch.dispatch(store, ["game-start", "reading"]), 0)
            internal = json.loads(Path(tmp, ".local/state/kids-watch/internal.json").read_text())
            story = internal["game"]["secret"]["expected"]
            self.assertEqual(kids_watch.dispatch(store, ["game-score-text", story]), 0)
            view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
            self.assertGreater(view["earned_sec"], before)


class Pal(unittest.TestCase):
    def test_same_id_keeps_the_same_default(self):
        first = watchlib.default_pal("sam")
        again = watchlib.default_pal("sam")
        self.assertEqual(first, again)
        self.assertIn(first, watchlib.PAL_ITEMS)
        self.assertEqual(len(watchlib.PAL_ITEMS), 9)

    def test_new_kids_get_the_next_unused_piece(self):
        config = watchlib.default_config()
        watchlib.set_pin(config, "", "1234")
        watchlib.add_kid(config, "1234", "Sam", 6)
        watchlib.add_kid(config, "1234", "Jo", 10)
        self.assertEqual(config["kids"][0]["shape"], "pawn")
        self.assertEqual(config["kids"][1]["shape"], "football")
        self.assertNotIn("color", config["kids"][0])

    def test_missing_pal_is_stable_until_a_parent_changes_it(self):
        config = watchlib.default_config()
        config["pin"] = watchlib.hash_pin("5678")
        config["kids"] = [{"id": "sam", "name": "Sam", "age": 6, "shape": "pebble", "color": "teal"}]
        state = watchlib.default_state(at(9))
        view = watchlib.decorate(config, state, 100, True)
        shape = watchlib.default_pal("sam")
        self.assertEqual(view["kids"][0]["shape"], shape)
        self.assertNotIn("color", view["kids"][0])
        self.assertEqual(view["active_kid_shape"], shape)
        self.assertEqual(config["kids"][0]["shape"], "pebble")
        self.assertNotIn("hash", json.dumps(view))

        watchlib.set_kid_pal(config, "5678", "sam", "shape", 1)
        nxt = watchlib.PAL_ITEMS[(watchlib.PAL_ITEMS.index(shape) + 1) % 9]
        self.assertEqual(config["kids"][0]["shape"], nxt)
        with self.assertRaises(watchlib.CommandError):
            watchlib.set_kid_pal(config, "5678", "sam", "color", 1)
        with self.assertRaises(watchlib.CommandError):
            watchlib.set_kid_pal(config, "0000", "sam", "shape", 1)

    def test_pal_motion_defaults_on(self):
        config = watchlib.default_config()
        config["pin"] = watchlib.hash_pin("5678")
        config["kids"] = [{"id": "sam", "name": "Sam", "age": 6}]
        bare = dict(config)
        del bare["pal_motion"]
        state = watchlib.default_state(at(9))
        self.assertTrue(watchlib.decorate(bare, state, 100, False)["pal_motion"])
        watchlib.set_choice(config, "5678", "pal_motion", "off")
        self.assertFalse(watchlib.decorate(config, state, 100, False)["pal_motion"])
        watchlib.set_choice(config, "5678", "pal_motion", "on")
        self.assertTrue(watchlib.decorate(config, state, 100, False)["pal_motion"])

    def test_set_pal_command_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KIDS_WATCH_HOME"] = tmp
            os.environ["KIDS_WATCH_NEW_PIN"] = "1234"
            os.environ["KIDS_WATCH_PIN"] = ""
            store = kids_watch.Store(tmp)
            self.assertEqual(kids_watch.dispatch(store, ["set-pin"]), 0)
            os.environ["KIDS_WATCH_PIN"] = "1234"
            self.assertEqual(kids_watch.dispatch(store, ["add-kid", "Sam", "6"]), 0)
            self.assertEqual(kids_watch.dispatch(store, ["set-pal", "sam", "shape", "-1"]), 0)
            view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
            self.assertEqual(view["kids"][0]["shape"], "doll")
            self.assertNotIn("color", view["kids"][0])
            self.assertEqual(view["active_kid_shape"], "doll")
            self.assertNotIn("hash", json.dumps(view))


UNLOCKED = {"locked": False, "idle": False}
LOCKED = {"locked": True, "idle": False}


def turn_about_to_end():
    state = watchlib.default_state(at(9))
    state["active_kid"] = "sam"
    state["turn_used"] = 30 * 60 - 1
    return state


class TurnHandoff(unittest.TestCase):
    def test_a_turn_ending_asks_for_the_password_and_the_clock_waits(self):
        config = armed_config()
        state = turn_about_to_end()
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state, effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertEqual(state["active_kid"], "jo")
        self.assertTrue(watchlib.handoff_pending(state))
        self.assertFalse(counting)
        self.assertNotIn({"type": "lock"}, effects)
        self.assertIn({"type": "pause", "player": "org.mpris.MediaPlayer2.chromium"}, effects)
        notes = [e for e in effects if e["type"] == "notify"]
        self.assertTrue(any(
            "Sam" in e["title"] and "Jo" in e["body"] and "password" in e["body"] and e["critical"]
            for e in notes
        ))
        self.assertFalse(any("Unlock" in e.get("body", "") or "Escape" in e.get("body", "") for e in notes))
        # This is a turn ending, not the day ending.
        self.assertFalse(state["over_day"])
        self.assertFalse(any("today" in e["title"] for e in notes))
        used = state["daily_used"]

        # A real lock, and staying unlocked, both leave the box up.
        for signals in (LOCKED, UNLOCKED, LOCKED):
            state, effects, counting = watchlib.apply_tick(config, state, signals, at(9), 3)
            self.assertEqual(state["daily_used"], used)
            self.assertEqual(state["turn_used"], 0)
            self.assertFalse(counting)
            self.assertNotIn({"type": "lock"}, effects)
            self.assertTrue(watchlib.handoff_pending(state))

        effects = watchlib.release_handoff(config, state)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(any(e.get("title") == "Jo's turn" and e.get("body") == "The clock starts now." for e in effects))
        state, effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 2)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(counting)
        self.assertEqual(state["turn_used"], 2)
        self.assertEqual(state["daily_used"], used + 2)
        self.assertNotIn({"type": "lock"}, effects)

    def test_a_checked_video_does_not_start_playing_behind_the_lock(self):
        config = armed_config()
        state = turn_about_to_end()
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state["held_id"] = "abcdefghijk"
        state["video"] = {
            "id": "abcdefghijk", "title": "Ducks", "status": "ok", "reason": "Ok for this age",
            "min_age": 3, "by": "model", "transcript": True,
        }
        state, effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(watchlib.handoff_pending(state))
        self.assertFalse(any(e["type"] == "play" for e in effects))
        state, effects, _counting = watchlib.apply_tick(config, state, LOCKED, at(9), 1)
        self.assertFalse(any(e["type"] == "play" for e in effects))
        state, effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(watchlib.handoff_pending(state))
        self.assertFalse(any(e["type"] == "play" for e in effects))
        watchlib.release_handoff(config, state)
        state, effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertIn({"type": "play", "player": "org.mpris.MediaPlayer2.chromium"}, effects)

    def test_the_password_box_does_not_give_up_on_its_own(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        used = state["daily_used"]
        for _ in range(watchlib.HANDOFF_WAIT_SEC * 3):
            state, effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
            self.assertFalse(counting)
            self.assertTrue(watchlib.handoff_pending(state))
            self.assertNotIn({"type": "lock"}, effects)
        self.assertEqual(state["daily_used"], used)
        watchlib.release_handoff(config, state)
        state, _effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(counting)
        self.assertEqual(state["daily_used"], used + 1)

    def test_an_unknown_session_holds_the_handoff(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        for _ in range(watchlib.HANDOFF_WAIT_SEC * 2):
            state, effects, counting = watchlib.apply_tick(config, state, None, at(9), 1)
            self.assertEqual(effects, [])
            self.assertFalse(counting)
        self.assertTrue(watchlib.handoff_pending(state))

    def test_a_parent_can_turn_the_turn_lock_off(self):
        config = armed_config()
        watchlib.set_choice(config, "1234", "turn_lock", "off")
        state = turn_about_to_end()
        state, effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertEqual(state["active_kid"], "jo")
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(counting)
        self.assertNotIn({"type": "lock"}, effects)
        self.assertTrue(any("Jo's turn" in e.get("body", "") for e in effects))
        view = watchlib.decorate(config, state, 100, counting)
        self.assertFalse(view["turn_lock"])

        # Turning it off while a handoff waits lets the clock go on.
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(watchlib.handoff_pending(state))
        watchlib.set_choice(config, "1234", "turn_lock", "off")
        state, _effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(counting)

    def test_a_config_without_the_setting_still_asks_between_turns(self):
        config = armed_config()
        del config["turn_lock"]
        state = turn_about_to_end()
        state, effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertNotIn({"type": "lock"}, effects)
        self.assertTrue(watchlib.handoff_pending(state))
        self.assertTrue(watchlib.decorate(config, state, 100, False)["turn_lock"])

    def test_the_parent_pin_opens_the_box_and_a_wrong_one_does_not(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        with self.assertRaises(watchlib.CommandError) as caught:
            watchlib.accept_handoff_password(config, state, "9999")
        self.assertEqual(str(caught.exception), "Wrong password")
        self.assertNotIn("9999", str(caught.exception))
        self.assertTrue(watchlib.handoff_pending(state))
        effects = watchlib.accept_handoff_password(config, state, "1234")
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(any(
            e.get("title") == "Jo's turn" and e.get("body") == "The clock starts now."
            for e in effects
        ))
        with self.assertRaises(watchlib.CommandError):
            watchlib.accept_handoff_password(config, state, "1234")

    def test_dismissing_the_box_starts_the_next_clock_without_a_password(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        used = state["daily_used"]
        effects = watchlib.release_handoff(config, state)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertTrue(any(e.get("title") == "Jo's turn" for e in effects))
        state, _effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(counting)
        self.assertEqual(state["daily_used"], used + 1)
        self.assertEqual(watchlib.release_handoff(config, state), [])

    def test_handoff_commands_read_the_pin_from_the_environment(self):
        import io
        from contextlib import redirect_stderr
        saved = {
            key: os.environ.get(key)
            for key in ("KIDS_WATCH_HOME", "KIDS_WATCH_PIN", "KIDS_WATCH_NEW_PIN")
        }
        try:
            with tempfile.TemporaryDirectory() as tmp:
                os.environ["KIDS_WATCH_HOME"] = tmp
                os.environ["KIDS_WATCH_NEW_PIN"] = "1234"
                os.environ["KIDS_WATCH_PIN"] = ""
                store = kids_watch.Store(tmp)
                self.assertEqual(kids_watch.dispatch(store, ["set-pin"]), 0)
                os.environ["KIDS_WATCH_PIN"] = "1234"
                self.assertEqual(kids_watch.dispatch(store, ["add-kid", "Sam", "6"]), 0)
                self.assertEqual(kids_watch.dispatch(store, ["add-kid", "Jo", "10"]), 0)

                def arm(config, state):
                    state["active_kid"] = "jo"
                    state["handoff"] = {
                        "from": "sam",
                        "to": "jo",
                        "pending": True,
                        "seen_lock": False,
                        "wait": 0,
                    }
                    return config, state, [], False

                store.update(arm)
                os.environ["KIDS_WATCH_PIN"] = "0000"
                errors = io.StringIO()
                with redirect_stderr(errors):
                    code = kids_watch.dispatch(store, ["handoff-password"])
                self.assertEqual(code, 1)
                self.assertEqual(errors.getvalue().strip(), "Wrong password")
                view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
                self.assertTrue(view["handoff_pending"])
                self.assertNotIn("0000", json.dumps(view))

                os.environ["KIDS_WATCH_PIN"] = "1234"
                self.assertEqual(kids_watch.dispatch(store, ["handoff-password"]), 0)
                view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
                self.assertFalse(view["handoff_pending"])
                moment_path = Path(tmp, ".local/state/kids-watch/moment.json")
                if moment_path.exists():
                    self.assertFalse(json.loads(moment_path.read_text() or "{}").get("token"))
                self.assertTrue(str(kids_watch._notice_path()).startswith(tmp))

                store.update(arm)
                os.environ["KIDS_WATCH_PIN"] = ""
                self.assertEqual(kids_watch.dispatch(store, ["handoff-dismiss"]), 0)
                view = json.loads(Path(tmp, ".local/state/kids-watch/state.json").read_text())
                self.assertFalse(view["handoff_pending"])
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_the_day_ending_on_the_same_tick_is_the_day_ending(self):
        config = armed_config()
        state = turn_about_to_end()
        state["daily_used"] = 90 * 60 - 1
        state, effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(state["over_day"])
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertFalse(counting)
        self.assertEqual(sum(1 for e in effects if e["type"] == "lock"), 1)
        self.assertTrue(any("today" in e.get("title", "") for e in effects))

    def test_the_panel_is_told_who_just_finished_and_who_is_next(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["active_kid"] = "sam"
        view = watchlib.decorate(config, state, 100, True)
        self.assertEqual(view["next_kid_name"], "Jo")
        self.assertEqual(view["next_kid_shape"], watchlib.pal_item(config["kids"][1]))
        self.assertEqual(view["handoff_from_name"], "")
        self.assertFalse(view["handoff_pending"])

        # "Done for now" hands over without a lock.
        state = watchlib.end_turn(config, state)
        self.assertFalse(watchlib.handoff_pending(state))
        view = watchlib.decorate(config, state, 100, True)
        self.assertEqual(view["active_kid_name"], "Jo")
        self.assertEqual(view["handoff_from_name"], "Sam")
        self.assertEqual(view["next_kid_name"], "Sam")
        state["turn_used"] = watchlib.HANDOFF_NOTE_SEC
        self.assertEqual(watchlib.decorate(config, state, 100, True)["handoff_from_name"], "")

        one = armed_config()
        one["kids"] = [one["kids"][0]]
        view = watchlib.decorate(one, watchlib.default_state(at(9)), 100, True)
        self.assertEqual(view["next_kid_name"], "")

    def test_a_new_day_and_a_removed_kid_clear_a_waiting_handoff(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertTrue(watchlib.handoff_pending(state))
        fresh, _effects, counting = watchlib.apply_tick(
            config, json.loads(json.dumps(state)), UNLOCKED, at(9, day=23), 1
        )
        self.assertFalse(watchlib.handoff_pending(fresh))
        self.assertTrue(counting)

        watchlib.remove_kid(config, "1234", "jo")
        state, _effects, counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        self.assertFalse(watchlib.handoff_pending(state))
        self.assertEqual(state["active_kid"], "sam")
        self.assertTrue(counting)

    def test_a_command_between_turns_does_not_restart_the_clock(self):
        config = armed_config()
        state = turn_about_to_end()
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9), 1)
        real = kids_watch.session_signals
        kids_watch.session_signals = lambda: dict(UNLOCKED)
        try:
            self.assertFalse(kids_watch.still_counting(config, state))
            state["handoff"]["pending"] = False
            self.assertTrue(kids_watch.still_counting(config, state))
        finally:
            kids_watch.session_signals = real


class QuestionBank(unittest.TestCase):
    def test_every_age_gets_a_whole_number_the_pad_can_type(self):
        from games import start, check
        rewards = []
        for age in range(3, 18):
            reward = None
            for _ in range(300):
                session = start("math", age)
                answer = session.secret["answer"]
                self.assertTrue(session.prompt)
                self.assertRegex(answer, r"^\d{1,6}$", session.prompt)
                self.assertTrue(check(session, {"answer": answer})["ok"], session.prompt)
                self.assertFalse(check(session, {"answer": str(int(answer) + 1)})["ok"])
                self.assertEqual(session.age, age)
                reward = session.reward_sec
            rewards.append(reward)
        self.assertEqual(rewards, sorted(rewards))
        self.assertGreater(rewards[-1], rewards[0])

    def test_questions_grow_with_age(self):
        from games import start

        def prompts(age):
            return [start("math", age).prompt for _ in range(300)]

        def answers(age):
            return [int(start("math", age).secret["answer"]) for _ in range(300)]

        self.assertLessEqual(max(answers(4)), 10)
        self.assertLessEqual(max(answers(6)), 20)
        self.assertFalse(any("×" in p or "÷" in p for p in prompts(6)))
        self.assertTrue(any("×" in p for p in prompts(7)))
        self.assertTrue(any("÷" in p for p in prompts(9)))
        self.assertTrue(any("%" in p for p in prompts(12)))
        self.assertTrue(any("x" in p for p in prompts(15)))
        self.assertGreater(max(answers(10)), 100)

    def test_an_empty_answer_is_not_a_miss(self):
        from games import start, check
        session = start("math", 8)
        self.assertTrue(check(session, {"answer": ""})["skip"])
        self.assertFalse(check(session, {"answer": "99999"}).get("skip"))
        story = start("reading", 8)
        self.assertTrue(check(story, {"transcript": "  "})["skip"])
        self.assertFalse(check(story, {"transcript": "hello banana"})["skip"])

    def test_stories_grow_with_age_and_do_not_repeat_back_to_back(self):
        from games import start
        from games.reading_puzzle import STORIES, BANDS
        lengths = []
        for _oldest, band, _reward in BANDS:
            self.assertGreaterEqual(len(STORIES[band]), watchlib.GAME_RECENT)
            self.assertEqual(len(set(STORIES[band])), len(STORIES[band]))
            lengths.append(sum(len(s.split()) for s in STORIES[band]) / len(STORIES[band]))
        self.assertEqual(lengths, sorted(lengths))
        self.assertLessEqual(len(start("reading", 6).prompt.split()), 10)
        self.assertGreater(start("reading", 14).prompt.count("."), 1)
        self.assertGreater(start("reading", 14).reward_sec, start("reading", 6).reward_sec)

        avoided = STORIES["tiny"][0]
        for _ in range(60):
            self.assertNotEqual(start("reading", 4, avoid=[avoided]).prompt, avoided)

    def test_listening_time_follows_the_story(self):
        self.assertEqual(watchlib.listen_seconds("The cat sat."), 8)
        self.assertEqual(watchlib.listen_seconds("word " * 14), 19)
        self.assertEqual(watchlib.listen_seconds("word " * 80), 30)

    def test_an_easy_run_asks_and_a_hard_round_steps_down(self):
        state = watchlib.default_state(at(9))
        config = armed_config()
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7)
        for _ in range(watchlib.SKILL_STREAK - 1):
            watchlib.note_game_result(state, "sam", "math", 0, config)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7)
        self.assertEqual(state["level_offer"], "")
        watchlib.note_game_result(state, "sam", "math", 0, config)
        self.assertEqual(state["level_offer"], "sam")
        # Asking does not raise the level. Math and reading share it.
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7)
        self.assertEqual(watchlib.game_level(state, "sam", "reading", 7), 7)
        self.assertEqual(watchlib.game_level(state, "jo", "math", 10), 10)
        watchlib.decline_level_up(state, "sam")
        self.assertEqual(state["level_offer"], "")
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7)
        for _ in range(watchlib.SKILL_STREAK):
            watchlib.note_game_result(state, "sam", "math", 0, config)
        self.assertEqual(state["level_offer"], "sam")
        watchlib.accept_level_up(config, state, "sam")
        self.assertEqual(state["level_offer"], "")
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 8)
        self.assertEqual(watchlib.game_level(state, "sam", "reading", 7), 8)
        self.assertEqual(watchlib.question_offset(state, "jo"), 0)
        sam = next(kid for kid in config["kids"] if kid["id"] == "sam")
        self.assertEqual(sam["question_level"], 1)

        # One miss breaks the run and does not step down.
        watchlib.note_game_result(state, "sam", "math", 0, config)
        watchlib.note_game_result(state, "sam", "math", 1, config)
        watchlib.note_game_result(state, "sam", "math", 0, config)
        watchlib.note_game_result(state, "sam", "math", 0, config)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 8)
        watchlib.note_game_result(state, "sam", "math", watchlib.SKILL_STRUGGLE_TRIES, config)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7)
        self.assertEqual(sam["question_level"], 0)

        for _ in range(40):
            watchlib.note_game_result(state, "sam", "math", 9, config)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7 + watchlib.SKILL_MIN)
        for _ in range(40):
            watchlib.note_game_result(state, "sam", "math", 0, config)
            if state.get("level_offer") == "sam":
                watchlib.accept_level_up(config, state, "sam")
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7 + watchlib.SKILL_MAX)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 17), 17)
        self.assertEqual(watchlib.game_level(state, "tiny", "math", 1), 3)
        # A new day keeps the level saved on the kid.
        state, _effects, _counting = watchlib.apply_tick(config, state, UNLOCKED, at(9, day=23), 1)
        self.assertEqual(watchlib.game_level(state, "sam", "math", 7), 7 + watchlib.SKILL_MAX)
        self.assertEqual(sam["question_level"], watchlib.SKILL_MAX)

    def test_game_commands_track_misses_and_raise_the_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KIDS_WATCH_HOME"] = tmp
            os.environ["KIDS_WATCH_NEW_PIN"] = "1234"
            os.environ["KIDS_WATCH_PIN"] = ""
            store = kids_watch.Store(tmp)
            self.assertEqual(kids_watch.dispatch(store, ["set-pin"]), 0)
            os.environ["KIDS_WATCH_PIN"] = "1234"
            self.assertEqual(kids_watch.dispatch(store, ["add-kid", "Sam", "7"]), 0)
            os.environ.pop("KIDS_WATCH_PIN", None)
            internal_path = Path(tmp, ".local/state/kids-watch/internal.json")
            view_path = Path(tmp, ".local/state/kids-watch/state.json")

            def internal():
                return json.loads(internal_path.read_text())

            self.assertEqual(kids_watch.dispatch(store, ["game-start", "math"]), 0)
            game = internal()["game"]
            self.assertEqual(game["kid"], "sam")
            self.assertEqual(game["age"], 7)
            self.assertEqual(game["tries"], 0)
            self.assertEqual(internal()["game_recent"], [game["prompt"]])
            self.assertEqual(kids_watch.dispatch(store, ["game-answer", "99999"]), 0)
            self.assertEqual(internal()["game"]["tries"], 1)
            self.assertEqual(kids_watch.dispatch(store, ["game-answer"]), 0)
            self.assertEqual(internal()["game"]["tries"], 1)
            self.assertEqual(internal()["game"]["kid"], "sam")
            public = json.loads(view_path.read_text())["game"]
            self.assertNotIn("tries", public)
            self.assertNotIn("secret", public)
            self.assertEqual(kids_watch.dispatch(store, ["game-answer", game["secret"]["answer"]]), 0)
            self.assertEqual(internal()["question_level"]["sam"], 0)
            self.assertEqual(internal()["level_offer"], "")

            seen = [game["prompt"]]
            for _ in range(watchlib.SKILL_STREAK):
                self.assertEqual(kids_watch.dispatch(store, ["game-start", "math"]), 0)
                game = internal()["game"]
                self.assertEqual(game["age"], 7)
                self.assertNotIn(game["prompt"], seen)
                seen.append(game["prompt"])
                self.assertEqual(
                    kids_watch.dispatch(store, ["game-answer", game["secret"]["answer"]]), 0
                )
            self.assertEqual(internal()["level_offer"], "sam")
            self.assertEqual(internal()["question_level"]["sam"], 0)
            config = json.loads(Path(tmp, ".config/kids-watch/config.json").read_text())
            self.assertEqual(config["kids"][0]["question_level"], 0)
            self.assertEqual(kids_watch.dispatch(store, ["level-not-yet"]), 0)
            self.assertEqual(internal()["level_offer"], "")
            self.assertEqual(internal()["question_level"]["sam"], 0)
            for _ in range(watchlib.SKILL_STREAK):
                self.assertEqual(kids_watch.dispatch(store, ["game-start", "math"]), 0)
                game = internal()["game"]
                self.assertEqual(
                    kids_watch.dispatch(store, ["game-answer", game["secret"]["answer"]]), 0
                )
            self.assertEqual(internal()["level_offer"], "sam")
            self.assertEqual(kids_watch.dispatch(store, ["level-yes"]), 0)
            self.assertEqual(internal()["level_offer"], "")
            self.assertEqual(internal()["question_level"]["sam"], 1)
            config = json.loads(Path(tmp, ".config/kids-watch/config.json").read_text())
            self.assertEqual(config["kids"][0]["question_level"], 1)
            self.assertEqual(kids_watch.dispatch(store, ["game-start", "math"]), 0)
            self.assertEqual(internal()["game"]["age"], 8)
            self.assertEqual(kids_watch.dispatch(store, ["question-hard"]), 0)
            self.assertEqual(internal()["question_level"]["sam"], 0)
            self.assertLessEqual(len(internal()["game_recent"]), watchlib.GAME_RECENT)


class Dictation(unittest.TestCase):
    def test_superwhisper_waits_for_its_own_session(self):
        from games.stt import transcript_from_superwhisper

        started = {"ok": True, "session_id": 4}
        self.assertIsNone(transcript_from_superwhisper(started, {
            "phase": "idle",
            "last": {"session_id": 3, "text": "an older line"},
        }))
        self.assertIsNone(transcript_from_superwhisper(started, {
            "phase": "transcribing",
            "last": {"session_id": 4, "text": ""},
        }))
        self.assertEqual(transcript_from_superwhisper(started, {
            "phase": "idle",
            "last": {"session_id": 4, "text": "The cat sat on a mat."},
        }), "The cat sat on a mat.")
        self.assertEqual(transcript_from_superwhisper(started, {
            "phase": "idle",
            "last": {"session_id": 4, "text": "", "warning": "No speech detected"},
        }), "")
        with self.assertRaises(OSError):
            transcript_from_superwhisper({"ok": False, "error": "not running"}, {})

    def test_omarchy_default_is_chosen_before_whisper(self):
        from games import stt

        found = stt.find_transcriber()
        if stt.omarchy_dictation() == "superwhisper":
            self.assertEqual(found["name"], "superwhisper")


class QuestionBox(unittest.TestCase):
    def _checking(self, title="Volcano lesson", video_id="abcdefghijk"):
        state = watchlib.default_state(at(9))
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state["live_playing"] = True
        state["live_player"] = state["player"]
        state["live_title"] = title
        state["live_youtube"] = True
        state["video"] = {
            "id": video_id,
            "title": title,
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["challenge"] = "play"
        state["challenge_id"] = video_id
        state["challenge_until"] = 1
        return state

    def test_a_kids_site_does_not_open_the_question_box(self):
        config = armed_config()
        live = {
            "player": "org.mpris.MediaPlayer2.chromium",
            "title": "PBS Kids",
            "url": "https://pbskids.org/games",
        }
        state = watchlib.note_playback(
            watchlib.default_state(at(9)), None, True, youtube_open=True, live=live
        )
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["video"]["id"], "")
        self.assertEqual(state["challenge"], "")
        state["live_playing"] = True
        state["live_player"] = live["player"]
        state["live_title"] = live["title"]
        state["live_youtube"] = False
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertNotEqual(state["video"]["status"], "checking")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))

        # No page address, and no YouTube window: still not a video.
        state = watchlib.note_playback(
            watchlib.default_state(at(9)), None, True, youtube_open=False,
            live={"player": live["player"], "title": "Count the ducks"},
        )
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["challenge"], "")

    def test_a_poki_page_and_its_ad_are_not_a_video_check(self):
        poki = {
            "class": "chromium",
            "title": "Subway Surfers - Play Online for Free! | Poki - Chromium",
        }
        live = {
            "player": "org.mpris.MediaPlayer2.chromium.instance28011",
            "title": "Subway Surfers - Play Online for Free! | Poki",
            "url": "",
        }
        state = watchlib.note_playback(
            watchlib.default_state(at(9)), None, True, youtube_open=True, live=live,
            windows=[poki, {"class": "chromium", "title": "YouTube - Chromium"}],
            active=poki,
        )
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["video"]["id"], "")
        self.assertFalse(state["needs_check"])
        self.assertEqual(state["challenge"], "")

        # The ad's player title is not the game, and its file is a YouTube id.
        # The tab in front is still Poki, so the check does not start.
        ad = {
            "id": "abcdefghijk",
            "title": "Buy this toy",
            "player": live["player"],
            "playing": True,
            "url": "https://www.youtube.com/watch?v=abcdefghijk",
        }
        state = watchlib.note_playback(
            watchlib.default_state(at(9)), ad, True, youtube_open=True,
            live={"player": live["player"], "title": "Buy this toy", "url": ad["url"]},
            windows=[poki],
            active=poki,
        )
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["video"]["id"], "")
        self.assertFalse(state["needs_check"])

        # The same file on an actual YouTube tab is still checked.
        youtube = {"class": "chromium", "title": "Buy this toy - YouTube - Chromium"}
        checked = watchlib.note_playback(
            watchlib.default_state(at(9)), ad, True, youtube_open=True,
            live={"player": live["player"], "title": "Buy this toy", "url": ad["url"]},
            windows=[youtube],
            active=youtube,
        )
        self.assertEqual(checked["video"]["id"], "abcdefghijk")
        self.assertEqual(checked["video"]["status"], "checking")
        self.assertTrue(checked["needs_check"])

    def test_a_check_with_no_youtube_id_ends(self):
        config = armed_config()
        live = {"player": "org.mpris.MediaPlayer2.chromium", "title": "Some advert"}
        state = watchlib.note_playback(
            watchlib.default_state(at(9)), None, True, youtube_open=True, live=live
        )
        self.assertEqual(state["video"]["status"], "checking")
        self.assertEqual(state["video"]["id"], "")
        self.assertFalse(state["needs_check"])
        state["unknown_since"] = time.time() - watchlib.UNKNOWN_CHECK_SEC - 1
        state["live_playing"] = True
        state["live_player"] = live["player"]
        state["live_title"] = live["title"]
        state["live_youtube"] = True
        state["earned_sec"] = 40
        state["challenge"] = "play"
        state["challenge_id"] = ""
        state["challenge_until"] = time.time() + 180
        state, effects, counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["video"]["id"], "")
        self.assertFalse(state["needs_check"])
        self.assertEqual(state["challenge"], "")
        self.assertTrue(state["unknown_gave_up"])
        self.assertTrue(counting)
        self.assertEqual(state["earned_sec"], 40)
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))
        again = watchlib.note_playback(state, None, True, youtube_open=True, live=live)
        self.assertEqual(again["video"]["status"], "idle")
        self.assertFalse(again["needs_check"])
        found = {
            "id": "abcdefghijk",
            "title": "Volcano lesson",
            "player": live["player"],
            "playing": True,
        }
        adopted = watchlib.note_playback(
            again, found, True, youtube_open=True,
            live={"player": live["player"], "title": "Volcano lesson"},
        )
        self.assertEqual(adopted["video"]["id"], "abcdefghijk")
        self.assertEqual(adopted["video"]["status"], "checking")
        self.assertTrue(adopted["needs_check"])
        self.assertFalse(adopted["unknown_gave_up"])

    def test_a_youtube_page_still_asks_while_it_is_checked(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["live_playing"] = True
        state["live_youtube"] = True
        state["live_player"] = "org.mpris.MediaPlayer2.chromium"
        state["live_title"] = "Volcano lesson"
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "play")
        self.assertTrue(any(effect.get("type") == "pause" for effect in effects))

    def test_a_check_stops_asking_when_it_does_not_finish(self):
        config = armed_config()
        state = self._checking()
        earned = state["earned_sec"]
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertEqual(state["video"]["status"], "idle")
        self.assertEqual(state["earned_sec"], earned)
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))

    def test_escape_does_not_bring_the_questions_back(self):
        config = armed_config()
        state = self._checking()
        state["challenge_until"] = 10**12
        watchlib.dismiss_challenge(state)
        self.assertEqual(state["challenge"], "")
        self.assertEqual(state["video"]["status"], "idle")
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))

    def test_a_restart_does_not_restore_a_stuck_quiz(self):
        config = armed_config()
        state = self._checking()
        state["challenge_until"] = 10**12
        state["needs_check"] = True
        state["earned_sec"] = 120
        watchlib.release_stuck_quiz(state)
        self.assertEqual(state["challenge"], "")
        self.assertEqual(state["video"]["status"], "idle")
        self.assertFalse(state["needs_check"])
        self.assertEqual(state["earned_sec"], 120)
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))

    def test_leaving_an_unrecognized_page_keeps_the_box_down(self):
        """Five Esc closes the box for a site that was never a video."""
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state["live_playing"] = True
        state["live_player"] = state["player"]
        state["live_title"] = "PBS Kids"
        state["live_youtube"] = True
        state["video"] = {
            "id": "",
            "title": "PBS Kids",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["challenge"] = "play"
        state["challenge_id"] = ""
        state["challenge_until"] = 10**12
        watchlib.dismiss_challenge(state)
        self.assertEqual(state["challenge"], "")
        self.assertFalse(state["challenge_dismissed"]["id"])
        self.assertEqual(state["challenge_dismissed"]["title"], "PBS Kids")
        # The next ticks still think a video might be playing, and may even
        # attach an id, but the title is the same site.
        state["live_playing"] = True
        state["live_youtube"] = True
        state["live_player"] = "org.mpris.MediaPlayer2.chromium"
        state["live_title"] = "PBS Kids"
        state["video"]["status"] = "checking"
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))
        state["video"] = {
            "id": "wrongid1234",
            "title": "PBS Kids",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))

    def test_an_unnamed_page_stays_closed_until_a_different_one(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["playing"] = True
        state["player"] = "org.mpris.MediaPlayer2.chromium"
        state["live_playing"] = True
        state["live_player"] = state["player"]
        state["live_title"] = ""
        state["live_youtube"] = True
        state["video"] = {
            "id": "",
            "title": "",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["challenge"] = "play"
        state["challenge_until"] = 10**12
        watchlib.dismiss_challenge(state)
        self.assertTrue(state["challenge_dismissed"]["blank"])
        state["live_playing"] = True
        state["live_youtube"] = True
        state["live_player"] = "org.mpris.MediaPlayer2.chromium"
        state["video"]["status"] = "checking"
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        self.assertFalse(any(effect.get("type") == "pause" for effect in effects))
        # The same playback can pick up a title and a wrong id. Still closed.
        state["live_title"] = "PBS Kids"
        state["live_player"] = "org.mpris.MediaPlayer2.chromium"
        state["video"] = {
            "id": "wrongid1234",
            "title": "PBS Kids",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "")
        state["live_title"] = "A second film"
        state["video"] = {
            "id": "zzzzzzzzzzz",
            "title": "A second film",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state["live_playing"] = True
        state["live_youtube"] = True
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "play")
        self.assertEqual(state["challenge_id"], "zzzzzzzzzzz")

    def test_a_different_video_can_still_be_checked_after_leaving(self):
        config = armed_config()
        state = self._checking()
        state["challenge_until"] = 10**12
        watchlib.dismiss_challenge(state)
        state["live_playing"] = True
        state["live_youtube"] = True
        state["live_title"] = "A second film"
        state["video"] = {
            "id": "zzzzzzzzzzz",
            "title": "A second film",
            "status": "checking",
            "reason": "",
            "min_age": None,
            "by": "",
            "transcript": False,
        }
        state, effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9), 1
        )
        self.assertEqual(state["challenge"], "play")
        self.assertEqual(state["challenge_id"], "zzzzzzzzzzz")
        self.assertTrue(any(effect.get("type") == "pause" for effect in effects))


class SessionDiscovery(unittest.TestCase):
    def test_a_service_can_find_the_desktop_it_did_not_inherit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hypr" / "sig_one").mkdir(parents=True)
            later = root / "hypr" / "sig_new"
            later.mkdir()
            os.utime(later, (time.time() + 5, time.time() + 5))
            omarchy = root / "omarchy"
            (omarchy / "shell").mkdir(parents=True)
            (omarchy / "shell" / "shell.qml").write_text("// test\n")
            sock = socket.socket(socket.AF_UNIX)
            sock.bind(str(root / "wayland-9"))
            try:
                found = kids_watch.discover_session(root, omarchy_roots=[str(omarchy)])
            finally:
                sock.close()
        self.assertEqual(found["OMARCHY_PATH"], str(omarchy))
        self.assertEqual(found["WAYLAND_DISPLAY"], "wayland-9")
        self.assertEqual(found["HYPRLAND_INSTANCE_SIGNATURE"], "sig_new")
        empty = kids_watch.discover_session(root / "missing", omarchy_roots=[])
        self.assertEqual(empty, {})


class NoticeLifetime(unittest.TestCase):
    def test_retiring_a_passed_notice_leaves_the_turn_and_the_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            store = kids_watch.Store(home)
            config_dir = home / ".config" / "kids-watch"
            config_dir.mkdir(parents=True)
            config_path = config_dir / "config.json"
            config_path.write_text(json.dumps({
                "pin": watchlib.hash_pin("1234"),
                "kids": [{"id": "arbel", "name": "Arbel", "age": 5}],
            }))
            state_dir = home / ".local" / "state" / "kids-watch"
            state_dir.mkdir(parents=True)
            state_path = state_dir / "state.json"
            state_path.write_text(json.dumps({
                "active_kid": "arbel",
                "handoff": {"pending": False, "from": "ella", "to": "arbel"},
            }))
            moment_path = state_dir / "moment.json"
            moment_path.write_text(json.dumps({
                "token": "1796989210728",
                "kind": "turn",
                "title": "Next turn",
                "body": "Arbel's turn",
            }))
            config_before = config_path.read_text()
            state_before = state_path.read_text()

            self.assertTrue(kids_watch.retire_notice(store, "1796989210728"))
            self.assertEqual(json.loads(moment_path.read_text()), {})
            self.assertEqual(config_path.read_text(), config_before)
            self.assertEqual(state_path.read_text(), state_before)

            moment_path.write_text(json.dumps({
                "token": "1796989999999",
                "kind": "turn",
                "title": "Next turn",
                "body": "Ella's turn",
            }))
            self.assertFalse(kids_watch.retire_notice(store, "1796989210728"))
            self.assertEqual(json.loads(moment_path.read_text())["token"], "1796989999999")
            self.assertFalse(kids_watch.retire_notice(store, "not-a-token"))
            self.assertEqual(json.loads(moment_path.read_text())["body"], "Ella's turn")
            self.assertEqual(config_path.read_text(), config_before)
            self.assertEqual(state_path.read_text(), state_before)


class NoticeKind(unittest.TestCase):
    def test_the_pal_notices_and_nothing_else(self):
        self.assertEqual(watchlib.notice_kind("Checking this video", "Baby Shark"), "checking")
        self.assertEqual(watchlib.notice_kind("This video is ok", "Ok for this age"), "approved")
        self.assertEqual(watchlib.notice_kind("This video is not for this age", "Blocked"), "declined")
        self.assertEqual(watchlib.notice_kind("Kids Watch", "1 minute left in this turn"), "turn")
        self.assertEqual(watchlib.notice_kind("Arbel's turn is over", "Enter the password"), "turn")
        self.assertEqual(watchlib.notice_kind("This turn is over", ""), "turn")
        self.assertEqual(watchlib.notice_kind("Next turn", "Ella's turn"), "turn")
        self.assertEqual(watchlib.notice_kind("Ella's turn", "The clock starts now."), "turn")
        self.assertEqual(watchlib.notice_kind("Kids Watch", "5 minutes of screen time left"), "time-low")
        self.assertEqual(watchlib.notice_kind("Kids Watch", "1 minute of screen time left"), "time-low")
        self.assertEqual(watchlib.notice_kind("Screen time is over for today", "Ask a parent"), "time-up")
        self.assertEqual(watchlib.notice_kind("Learning games", "Yes! +1 min earned"), "game-won")
        self.assertEqual(watchlib.notice_kind("Kids Watch", "Something else"), "")


def _png_size(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path} is not a png")
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


class PalCompanion(unittest.TestCase):
    def test_seen_controls_stay_off_the_clock_and_the_question_level(self):
        config = armed_config()
        state = watchlib.default_state(at(9))
        state["active_kid"] = "sam"
        state["question_level"] = {"sam": 1, "jo": -1}
        state["earned_sec"] = 90
        state["bonus_sec"] = 15 * 60
        watchlib.mark_pal_seen(state, "sam", "pad")
        watchlib.mark_pal_seen(state, "sam", "pad")
        watchlib.mark_pal_seen(state, "jo", "games")
        self.assertEqual(state["pal_intro"]["sam"], ["pad"])
        self.assertEqual(state["pal_intro"]["jo"], ["games"])
        self.assertEqual(state["earned_sec"], 90)
        self.assertEqual(state["bonus_sec"], 15 * 60)
        self.assertEqual(state["question_level"]["sam"], 1)
        with self.assertRaises(watchlib.CommandError):
            watchlib.mark_pal_seen(state, "sam", "clock")
        view = watchlib.decorate(config, state, 100, False)
        self.assertEqual(view["pal_seen"], ["pad"])
        self.assertEqual(view["earned_sec"], 90)
        self.assertEqual(view["active_question_level"], 1)
        state, _effects, _counting = watchlib.apply_tick(
            config, state, {"locked": False, "idle": False}, at(9, day=23), 1
        )
        self.assertEqual(state["earned_sec"], 0)
        self.assertEqual(state["pal_intro"]["sam"], ["pad"])
        self.assertEqual(state["question_level"]["sam"], 1)

    def test_a_fullscreen_youtube_covers_the_notice_corner(self):
        youtube = {"class": "chromium", "title": "Baby Shark - YouTube", "fullscreen": True}
        windowed = {"class": "chromium", "title": "Baby Shark - YouTube", "fullscreen": False}
        game = {"class": "chromium", "title": "Poki | Poki", "fullscreen": True}
        self.assertTrue(watchlib.youtube_covers_corner([youtube]))
        self.assertFalse(watchlib.youtube_covers_corner([windowed]))
        self.assertFalse(watchlib.youtube_covers_corner([game]))
        self.assertFalse(watchlib.youtube_covers_corner(None))
        state = watchlib.default_state(at(9))
        watchlib.note_corner(state, [youtube])
        self.assertTrue(state["video_fullscreen"])
        self.assertTrue(watchlib.on_game_page(
            {"title": "Puzzle | Poki", "url": "https://poki.com/en/g/puzzle"},
            {"title": "ad"},
            [game, youtube],
        ))

    def test_slice_strips_match_the_manifest(self):
        root = Path(__file__).resolve().parents[1] / "pals"
        manifest = json.loads((root / "manifest.json").read_text())
        for shape, meta in (
            ("pawn", manifest["pawn"]),
            ("football", manifest["football"]),
            ("baseball", manifest["baseball"]),
            ("basketball", manifest["basketball"]),
            ("car", manifest["car"]),
            ("unicorn", manifest["unicorn"]),
            ("tractor", manifest["tractor"]),
            ("robot", manifest["robot"]),
            ("doll", manifest["doll"]),
        ):
            self.assertEqual(meta["N"], 38)
            width, height = _png_size(root / shape / f"{shape}-slices.png")
            self.assertEqual(height, meta["H"])
            self.assertEqual(width % meta["N"], 0)
            self.assertEqual(width // meta["N"], meta["W"])
        for name, meta in manifest["parts"].items():
            folder, leaf = name.split("-", 1)
            width, height = _png_size(root / folder / f"{name}.png")
            rolls = meta["rolls"]
            self.assertEqual(height, meta["H"])
            self.assertEqual(width, meta["W"] * meta["N"] * rolls)
        for shape, meta in manifest["poses"].items():
            width, height = _png_size(root / shape / f"{shape}-pose.png")
            body = manifest[shape]
            self.assertEqual(height, body["H"])
            self.assertEqual(width, body["W"] * body["N"] * meta["frames"])
        glow_w, glow_h = _png_size(root / "robot" / "robot-emissive.png")
        robot = manifest["robot"]
        self.assertEqual(glow_h, robot["H"])
        self.assertEqual(glow_w, robot["W"] * robot["N"])


class OneNotice(unittest.TestCase):
    def test_one_card_replaces_and_a_stack_leaves_first(self):
        self.assertEqual(kids_watch.slot_for([8], 3), (8, []))
        self.assertEqual(kids_watch.slot_for([], 0), (0, []))
        self.assertEqual(kids_watch.slot_for([], "4"), (4, []))
        self.assertEqual(kids_watch.slot_for([8, 9, 8], 3), (0, [8, 9]))
        self.assertEqual(kids_watch.slot_for(["no", 0, 11], 2), (11, []))

    def test_a_batch_shows_the_password_or_else_the_last_notice(self):
        effects = [
            {"type": "notify", "title": "Arbel's turn is over",
             "body": "Enter the password to start Ella's turn."},
            {"type": "pause", "player": "brave"},
            {"type": "notify", "title": "Kids Watch", "body": "1 minute left in this turn"},
        ]
        chosen = kids_watch.single_notice(effects)
        self.assertEqual(chosen["title"], "Arbel's turn is over")
        self.assertEqual(
            kids_watch.single_notice([
                {"type": "notify", "title": "Checking this video", "body": "Baby Shark"},
                {"type": "notify", "title": "This video is ok", "body": "Ok for this age"},
            ])["title"],
            "This video is ok",
        )
        self.assertIsNone(kids_watch.single_notice([{"type": "lock"}]))

    def test_only_the_password_handoff_stays(self):
        staying = kids_watch.notify_command(
            "Arbel's turn is over",
            "Enter the password to start Ella's turn.",
            8, "/tmp/arbel.png", True,
        )
        self.assertIn("-e", staying)
        self.assertIn("-u", staying)
        self.assertEqual(staying[staying.index("-u") + 1], "critical")
        self.assertNotIn("-t", staying)
        self.assertEqual(staying[staying.index("-r") + 1], "8")
        self.assertIn("string:image-path:/tmp/arbel.png", staying)

        leaving = kids_watch.notify_command(
            "Ella's turn", "The clock starts now.", 8, "", False,
        )
        self.assertIn("-e", leaving)
        self.assertEqual(leaving[leaving.index("-u") + 1], "normal")
        self.assertEqual(leaving[leaving.index("-t") + 1], "4000")
        self.assertNotIn("-i", leaving)

        self.assertTrue(kids_watch.password_handoff(
            "This turn is over", "Enter the password to start Ella's turn.",
        ))
        self.assertTrue(kids_watch.password_handoff(
            "Arbel’s turn is over", "Enter the password.",
        ))
        self.assertFalse(kids_watch.password_handoff(
            "Screen time is over for today", "Ask a parent to add more time.",
        ))
        self.assertFalse(kids_watch.password_handoff(
            "Ella's turn", "The clock starts now.",
        ))
        self.assertFalse(kids_watch.password_handoff(
            "This video is not for this age", "Blocked",
        ))

    def test_the_tile_is_the_named_kids_pal(self):
        view = {
            "active_kid_shape": "baseball",
            "kids": [
                {"name": "Arbel", "shape": "football"},
                {"name": "Ella", "shape": "unicorn"},
            ],
        }
        self.assertEqual(kids_watch.shape_for_notice(view, "Ella's turn"), "unicorn")
        self.assertEqual(kids_watch.shape_for_notice(view, "Arbel's turn is over"), "football")
        self.assertEqual(kids_watch.shape_for_notice(view, "Kids Watch"), "baseball")
        self.assertEqual(kids_watch.shape_for_notice(view, "Ella"), "baseball")
        self.assertEqual(kids_watch.shape_for_notice({}, "Ella's turn"), "")
        self.assertEqual(
            kids_watch.password_notice({
                "handoff_from_name": "Arbel",
                "active_kid_name": "Ella",
            }),
            ("Arbel's turn is over", "Enter the password to start Ella's turn."),
        )
        self.assertEqual(
            kids_watch.password_notice({"active_kid_name": "Ella"}),
            ("This turn is over", "Enter the password to start Ella's turn."),
        )
        self.assertEqual(kids_watch.password_notice({}), ("", ""))

    def test_a_pal_frame_is_one_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = kids_watch.Store(tmp)
            path = kids_watch.pal_icon_path(store, "baseball")
            width, height = _png_size(path)
            self.assertEqual((width, height), (38, 38))
            self.assertEqual(kids_watch.pal_icon_path(store, "baseball"), path)
            self.assertEqual(kids_watch.pal_icon_path(store, "missing"), "")
            self.assertTrue(str(path).startswith(tmp))

    def test_a_test_home_does_not_post_a_toast(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = kids_watch.Store(tmp)
            moment = store.state_dir / "moment.json"
            moment.parent.mkdir(parents=True, exist_ok=True)
            moment.write_text(json.dumps({"token": "1796989210728", "kind": "turn"}))
            sent = []

            def refuse(*_args, **_kwargs):
                sent.append(True)
                raise AssertionError("notify-send")

            previous = kids_watch.subprocess.run
            kids_watch.subprocess.run = refuse
            saved = os.environ.get("KIDS_WATCH_HOME")
            os.environ["KIDS_WATCH_HOME"] = tmp
            try:
                self.assertEqual(
                    kids_watch.notify(store, "Ella's turn", "The clock starts now.", False),
                    0,
                )
            finally:
                kids_watch.subprocess.run = previous
                if saved is None:
                    os.environ.pop("KIDS_WATCH_HOME", None)
                else:
                    os.environ["KIDS_WATCH_HOME"] = saved
            self.assertEqual(sent, [])
            self.assertEqual(json.loads(moment.read_text()), {})


if __name__ == "__main__":
    unittest.main()

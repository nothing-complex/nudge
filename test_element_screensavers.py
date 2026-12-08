import time
import unittest

from element_glyphs import FULL, GLYPH_SETS, SLOTS, half_rows, shade_cell, slot, TOP, BOTTOM, BALL_TOP
from element_idle import PanelScreens, SIGNATURE, VERSION_CARD_SECONDS
from element_patterns import (
    DEFAULT_PATTERN, DISPLAY_ROUTE, SCREENSAVER_PATTERNS, WIDTH, big_time, clock_frame, pong,
)
from element_settings import APP_VERSION, Preferences
from element_idle import IDLE_SECONDS

NEW = ("plasma", "drizzle", "starfield", "fireworks", "life", "pong", "snake", "heartbeat", "aurora", "clock")
MOMENT = time.struct_time((2026, 12, 8, 14, 37, 6, 1, 342, 0))


def safe_code(code):
    # Custom slots, a full cell, or plain ASCII that reads the same on the panel's character ROM.
    return code < SLOTS or code == FULL or (0x20 <= code <= 0x7D and code != 0x5C)



# These tests cover the custom-character code, which stays in place while live panels hide it.
_glyphs_on = None


def setUpModule():
    global _glyphs_on
    from unittest.mock import patch
    _glyphs_on = patch("element_idle.CUSTOM_GLYPHS_WORK", True)
    _glyphs_on.start()


def tearDownModule():
    _glyphs_on.stop()

class PatternTests(unittest.TestCase):
    def test_ten_new_patterns_each_name_a_glyph_set(self):
        for name in NEW:
            with self.subTest(name=name):
                self.assertIn(SCREENSAVER_PATTERNS[name].glyphs, GLYPH_SETS)

    def test_wave_is_the_default(self):
        from element_glyphs import CUSTOM_GLYPHS_WORK
        self.assertEqual(DEFAULT_PATTERN, "tide" if CUSTOM_GLYPHS_WORK else "split_pulse")
        self.assertEqual(Preferences().screensaver_pattern, DEFAULT_PATTERN)

    def test_every_frame_fills_each_screen_with_safe_codes(self):
        keys = {(name, display, row) for name, display in DISPLAY_ROUTE for row in range(5)}
        for name in NEW:
            with self.subTest(name=name):
                frames = list(SCREENSAVER_PATTERNS[name].frames(DISPLAY_ROUTE, gap_frames=2))
                self.assertGreater(len(frames), 10)
                for frame in frames:
                    self.assertEqual(set(frame), keys)
                    for row in frame.values():
                        self.assertEqual(len(row), WIDTH)
                        self.assertTrue(all(safe_code(code) for code in row))
                if name == "clock":
                    continue  # The clock moves with the wall clock, tested below.
                self.assertGreater(len({tuple(sorted(frame.items())) for frame in frames}), len(frames) // 3)

    def test_pong_loops_without_a_jump(self):
        frames = list(pong(DISPLAY_ROUTE, steps=240))
        self.assertNotEqual(frames[0], frames[60])
        self.assertEqual(list(pong(DISPLAY_ROUTE, steps=240))[0], frames[0])

    def test_shades_and_half_blocks(self):
        self.assertEqual(shade_cell(0), 0x20)
        self.assertEqual(shade_cell(8), FULL)
        self.assertEqual(shade_cell(3), slot(2))
        lit = [sum(bin(line).count("1") for line in rows) for rows in GLYPH_SETS["shade"][:7]]
        self.assertEqual(lit, sorted(lit))
        rows = half_rows([[True, False, True], [False, True, True]], rows=1)
        self.assertEqual(rows, [bytes([slot(TOP), slot(BOTTOM), FULL])])
        self.assertEqual(half_rows([[False], [False]], rows=1, ball=(0, 0)), [bytes([slot(BALL_TOP)])])


class ClockTests(unittest.TestCase):
    def test_clock_shows_time_day_and_date(self):
        frame = clock_frame(DISPLAY_ROUTE, MOMENT)
        self.assertIn(b"TUESDAY", frame[("mf", 0, 2)])
        self.assertIn(b"8 DEC 2026", frame[("tk", 0, 2)])
        self.assertEqual([frame[("mf", 1, row)] for row in range(5)], big_time("14:37", True))
        blink = clock_frame(DISPLAY_ROUTE, time.struct_time((2026, 12, 8, 14, 37, 7, 1, 342, 0)))
        self.assertNotEqual(frame[("mf", 1, 1)], blink[("mf", 1, 1)])

    def test_idle_clock_follows_the_wall_clock(self):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        screens.apply_preferences(Preferences(screensaver_pattern="clock", startup_animation=False), 0)
        screens.wall_clock = lambda: MOMENT
        screens.waiting(0)
        screens.advance(IDLE_SECONDS)
        screens.advance(IDLE_SECONDS + VERSION_CARD_SECONDS + 1)
        self.assertEqual(screens.mode, "idle")
        self.assertEqual(screens.shown_rows[("mf", 1, 0)], big_time("14:37", True)[0])
        later = time.struct_time((2026, 12, 8, 14, 38, 0, 1, 342, 0))
        screens.wall_clock = lambda: later
        screens.advance(IDLE_SECONDS + VERSION_CARD_SECONDS + 2)
        self.assertEqual(screens.shown_rows[("mf", 1, 0)], big_time("14:38", True)[0])


class SignatureTests(unittest.TestCase):
    def test_every_screensaver_carries_the_name_and_version(self):
        self.assertEqual(SIGNATURE, f"NUDGE {APP_VERSION}".encode())
        for name in SCREENSAVER_PATTERNS:
            with self.subTest(name=name):
                screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
                screens.apply_preferences(Preferences(screensaver_pattern=name, startup_animation=False), 0)
                screens.waiting(0)
                screens.advance(IDLE_SECONDS)
                screens.advance(IDLE_SECONDS + VERSION_CARD_SECONDS + 0.5)
                self.assertTrue(screens.shown_rows[("kb", 0, 4)].endswith(b" " + SIGNATURE))


class ClassicTests(unittest.TestCase):
    def idle_screens(self, **settings):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        screens.apply_preferences(Preferences(startup_animation=False, **settings), 0)
        screens.waiting(0)
        screens.advance(IDLE_SECONDS)
        screens.advance(IDLE_SECONDS + VERSION_CARD_SECONDS + 0.05)
        return screens

    def test_classic_keeps_the_old_screensaver_without_a_name(self):
        for pattern in ("tide", "clock", "pong"):
            with self.subTest(pattern=pattern):
                screens = self.idle_screens(display_style="classic", screensaver_pattern=pattern)
                self.assertEqual(screens.pattern, "split_pulse")
                self.assertNotIn(SIGNATURE, b"".join(screens.shown_rows.values()))
                self.assertFalse(screens.surface_glyphs)
        screens = self.idle_screens(display_style="classic", screensaver_pattern="code_rain")
        self.assertEqual(screens.pattern, "code_rain")

    def test_classic_turns_off_pictures_on_nearby_panels(self):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        screens.apply_preferences(Preferences(display_style="classic"), 0)
        self.assertFalse(screens.spread_enabled)
        screens.apply_preferences(Preferences(), 0)
        self.assertTrue(screens.spread_enabled)

    def test_style_is_saved_and_old_files_load_as_current(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from element_settings import load_preferences, save_preferences
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            path.write_text('{"screensaver": true}', encoding="utf-8")
            self.assertEqual(load_preferences(path).display_style, "current")
            path.write_text(json.dumps({"display_style": "retro"}), encoding="utf-8")
            self.assertEqual(load_preferences(path).display_style, "current")
            save_preferences(path, Preferences(display_style="classic"))
            self.assertEqual(load_preferences(path).display_style, "classic")


if __name__ == "__main__":
    unittest.main()

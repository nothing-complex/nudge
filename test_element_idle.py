from itertools import groupby
import unittest
from unittest.mock import patch

from element_patterns import DEFAULT_PATTERN
from dataclasses import replace

from element_logo import LOGO_SECONDS
from element_idle import IDLE_SECONDS, VERSION_LABEL, PanelScreens
from element_patterns import SCREENSAVER_PATTERNS, square_frames
from element_settings import APP_VERSION, Preferences


DESK_ORDER = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))
BLANK_ROW = b" " * 32
SQUARE = b"\xa0"


def desk_rows(frame):
    return tuple(b"".join(frame.get((panel, display, row), BLANK_ROW) for panel, display in DESK_ORDER)
                 for row in range(5))


def surface_runs(positions):
    surfaces = (None if column is None else DESK_ORDER[column // 32] for column in positions)
    return [(surface, sum(1 for _ in steps)) for surface, steps in groupby(surfaces)]


SIGNED_ROW = ("kb", 0, 4)


def unsigned(rows):
    """Leave out the bottom Kb row, where every screensaver carries the Nudge name and version."""
    return {key: row for key, row in rows.items() if key != SIGNED_ROW}


def first_frame(screens):
    """What the first animation frame leaves on screen: grid panels drop their text rows."""
    frame = screens.animation_frames[0]
    grid = {name for name, _, row in frame if isinstance(row, tuple)}
    return screens.signed({key: row for key, row in screens.blank_rows.items() if key[0] not in grid} | frame)


class ElementIdleTests(unittest.TestCase):
    def test_theatre_mode_restores_original_labels_and_preserves_graphics(self):
        from element_layout import box
        shown = {}
        screens = PanelScreens(lambda p, d, r, data: shown.update({(p, d, r): data}), ("kb", "mf"))
        raw = box("Lift") + b" " + box("0.013") + b" " + box("")
        key = ("kb", 0, 1)
        screens.publish(*key, raw, priority=False)
        screens.apply_preferences(Preferences(theatre_mode=True), 1)
        self.assertEqual(shown[key], b"   Lift      0.013              ")
        self.assertEqual(screens.base_rows[key], raw)
        screens.mode = "idle"
        screens.write(key, SQUARE * 32)
        self.assertEqual(shown[key], SQUARE * 32)
        screens.mode = None
        screens.draw(screens.live_rows())
        self.assertTrue(shown[key].isascii())
        screens.apply_preferences(Preferences(), 2)
        self.assertEqual(shown[key], raw)

    def square_column(self, frame):
        rows = desk_rows(frame)
        expected_blank = BLANK_ROW * len(DESK_ORDER)
        self.assertTrue(all(row == expected_blank for index, row in enumerate(rows) if index != 2))
        self.assertIn(rows[2].strip(), (b"", SQUARE))
        self.assertEqual(rows[2].replace(SQUARE, b" "), expected_blank)
        return rows[2].find(SQUARE) if SQUARE in rows[2] else None

    def test_startup_crosses_the_desk_with_a_single_square_and_two_dark_gaps(self):
        frames = list(square_frames(DESK_ORDER, startup=True))
        expected_keys = {(panel, display, row) for panel, display in DESK_ORDER for row in range(5)}
        positions = []
        for frame in frames:
            self.assertLessEqual(frame.keys(), expected_keys)
            self.assertTrue(all(len(row) == 32 for row in frame.values()))
            positions.append(self.square_column(frame))
        runs = surface_runs(positions)
        bt, mf_left, mf_right, tk, kb = DESK_ORDER
        self.assertEqual([surface for surface, _ in runs], [bt, mf_left, mf_right, None, tk, None, kb])
        self.assertEqual([periods for surface, periods in runs if surface is None], [3, 3])
        self.assertEqual([column for column in positions if column is not None], list(range(1, 160, 4)))

    def test_idle_reverses_the_square_and_uses_the_same_wide_gaps_returning(self):
        startup_frames = len(list(square_frames(DESK_ORDER, startup=True)))
        cycle = list(square_frames(DESK_ORDER))
        positions = [self.square_column(frame) for frame in [*cycle, cycle[0]]]
        bt, mf_left, mf_right, tk, kb = DESK_ORDER
        runs = surface_runs(positions)
        self.assertEqual([surface for surface, _ in runs],
                         [bt, mf_left, mf_right, None, tk, None, kb, None, tk, None, mf_right, mf_left, bt])
        self.assertEqual([periods for surface, periods in runs if surface is None], [3] * 4)
        self.assertEqual(positions[startup_frames - 1:], positions[:startup_frames][::-1])

    def test_subset_uses_only_the_requested_display(self):
        self.assertEqual(list(square_frames(())), [])
        frame = next(square_frames((("mf", 1),)))
        self.assertEqual(set(frame), {("mf", 1, 2)})

    def test_no_version_card_before_idle_after_startup_or_before_standby(self):
        for style in ("current", "classic"):
            with self.subTest(style=style):
                writes = []
                screens = PanelScreens(lambda *row: writes.append(row[-1]), ("bt", "mf", "tk", "kb"))
                screens.apply_preferences(Preferences(display_style=style, screensaver_signature=False,
                                                      screensaver_pattern="travelling_square"), 0)
                screens.waiting(0, play_intro=True)
                if style == "classic":
                    self.assertEqual(screens.started, 0)
                    self.assertNotIn(VERSION_LABEL, b"".join(writes))
                writes.clear()
                screens.advance(screens.started)
                self.assertEqual(screens.shown_rows, first_frame(screens))
                for step in range(30, 0, -1):
                    screens.advance(screens.intro_until - step / 10)
                screens.advance(screens.intro_until)
                self.assertEqual(screens.shown_rows, screens.waiting_rows)
                screens.advance(IDLE_SECONDS)
                self.assertEqual(screens.shown_rows, first_frame(screens))
                for step in range(30):
                    screens.advance(IDLE_SECONDS + step / 10)
                for step in range(30, -1, -1):
                    screens.advance(screens.standby_seconds - step / 10)
                self.assertEqual(screens.mode, "standby")
                self.assertNotIn(VERSION_LABEL, b"".join(writes))

    def test_startup_logo_decodes_on_every_screen_and_keeps_the_version_on_the_last(self):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        version = f"Nudge {APP_VERSION}".encode("ascii")
        screens.waiting(0, play_intro=True)
        self.assertEqual(screens.mode, "startup")
        logo, last = DESK_ORDER[:-1], DESK_ORDER[-1]
        self.assertTrue(all(any(byte < 0x20 for byte in screens.shown_rows[panel, display, 1]) for panel, display in logo))
        self.assertEqual(screens.shown_rows[(*last, 2)], version.center(32))
        screens.advance(LOGO_SECONDS - 0.01)
        for panel, display in logo:
            rows = [screens.shown_rows[panel, display, row] for row in range(5)]
            self.assertTrue(all(byte in (0x20, 0xA0) for row in rows for byte in row))
            self.assertIn(b"\xa0" * 5, rows[0])
        self.assertEqual(screens.shown_rows[(*last, 2)], version.center(32))
        screens.advance(screens.started)
        self.assertEqual(screens.shown_rows, first_frame(screens))

    def test_wake_restores_newest_labels_and_ignores_empty_or_stale_reports(self):
        shown = {}
        screens = PanelScreens(lambda name, display, row, data: shown.update({(name, display, row): data}),
                               ("kb", "mf"))
        screens.waiting(0, play_intro=True)
        end = screens.intro_until
        screens.advance(end)
        screens.connected(end + 10)
        screens.advance(end + 10)
        self.assertIsNone(screens.mode)
        self.assertEqual(screens.intro_until, end)
        screens.focused(end + 20)
        deadline = end + 20 + IDLE_SECONDS
        screens.advance(deadline - 1)
        self.assertIsNone(screens.mode)
        screens.advance(deadline)
        self.assertEqual(screens.mode, "idle")
        key = "kb", 0, 4
        new_row = b"Updated label".ljust(32)
        screens.display(*key, new_row)
        self.assertNotEqual(shown[key], new_row)
        screens.report("kb", {"buttons": 0, "deltas": (1,)}, deadline + 1, fresh=False)
        screens.report("kb", {"buttons": 0, "deltas": (0,)}, deadline + 1, fresh=True)
        self.assertEqual(screens.mode, "idle")
        screens.report("kb", {"buttons": 1, "deltas": (0,)}, deadline + 2, fresh=True)
        self.assertIsNone(screens.mode)
        self.assertEqual(shown[key], new_row)

    def test_stock_mode_never_overlays_normal_rows(self):
        screens = PanelScreens(lambda *_: None, ("kb",), enabled=False)
        screens.waiting(0, play_intro=True)
        screens.connected(10)
        screens.advance(10)
        self.assertIsNone(screens.mode)
        screens.advance(10 + 16 * 60)
        self.assertIsNone(screens.mode)

    def test_standby_blanks_all_displays_at_fifteen_minutes_and_wakes_on_movement(self):
        writes = []
        screens = PanelScreens(lambda *row: writes.append(row), ("bt", "mf", "tk", "kb"))
        screens.apply_preferences(Preferences(screensaver_pattern="travelling_square"), 10)
        screens.waiting(10)
        screens.advance(10 + IDLE_SECONDS)
        self.assertEqual(screens.mode, "idle")
        self.assertTrue(screens.shown_rows[SIGNED_ROW].endswith(b" NUDGE " + APP_VERSION.encode()))
        self.assertIsNotNone(self.square_column(unsigned(screens.shown_rows)))

        writes.clear()
        cutoff = 10 + 15 * 60
        screens.advance(cutoff - 0.01)
        self.assertEqual(screens.mode, "idle")
        self.assertIn(b" NUDGE " + APP_VERSION.encode(), screens.shown_rows[SIGNED_ROW])
        screens.advance(cutoff)
        self.assertEqual(screens.mode, "standby")
        self.assertTrue(writes)
        self.assertEqual(desk_rows(screens.shown_rows), (BLANK_ROW * len(DESK_ORDER),) * 5)

        writes.clear()
        key = "mf", 1, 4
        newest_row = b"Master Offset".ljust(32)
        screens.display(*key, newest_row)
        screens.report("mf", {"buttons": 0, "deltas": (1,)}, cutoff + 1, fresh=False)
        screens.report("mf", {"buttons": 0, "deltas": (0,)}, cutoff + 1, fresh=True)
        screens.advance(cutoff + 5)
        self.assertEqual(writes, [])

        wake = cutoff + 10
        screens.report("mf", {"buttons": 0, "deltas": (1,)}, wake, fresh=True)
        self.assertIsNone(screens.mode)
        self.assertEqual(screens.shown_rows[key], newest_row)
        screens.advance(wake + IDLE_SECONDS - 0.01)
        self.assertIsNone(screens.mode)
        screens.advance(wake + IDLE_SECONDS)
        self.assertEqual(screens.mode, "idle")

    @patch("element_idle.CUSTOM_GLYPHS_WORK", True)
    def test_selected_patterns_use_startup_and_idle_and_restore_live_rows(self):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        self.assertEqual(screens.pattern, DEFAULT_PATTERN)
        for pattern in SCREENSAVER_PATTERNS:
            with self.subTest(pattern=pattern):
                settings = Preferences(screensaver_pattern=pattern)
                screens.apply_preferences(settings, 0)
                screens.waiting(0, play_intro=True)
                self.assertEqual(screens.mode, "startup")
                screens.advance(screens.started)
                self.assertEqual(screens.shown_rows, first_frame(screens))
                screens.advance(screens.intro_until)
                self.assertIsNone(screens.mode)
                screens.advance(IDLE_SECONDS)
                self.assertEqual(screens.mode, "idle")
                self.assertEqual(screens.started, IDLE_SECONDS)
                if SCREENSAVER_PATTERNS[pattern].live is None:
                    self.assertEqual(screens.shown_rows, first_frame(screens))
                screens.report("mf", {"buttons": 0, "deltas": (1,)}, IDLE_SECONDS + 1, fresh=True)
                self.assertEqual(screens.shown_rows, screens.waiting_rows)

    def test_code_rain_stays_filled_when_looping_and_uses_sparse_writes_only_during_animation(self):
        normal, partial = [], []
        screens = PanelScreens(lambda *row: normal.append(row), ("bt", "mf", "tk", "kb"),
                               animate=lambda *row: partial.append(row))
        settings = Preferences(screensaver_pattern="code_rain", startup_animation=False, animation_speed=2)
        screens.apply_preferences(settings, 0)
        screens.waiting(0, play_intro=True)
        normal.clear()
        start = IDLE_SECONDS
        screens.advance(start)
        self.assertEqual(len(partial), 25)
        self.assertTrue(all(b" " not in row for row in unsigned(screens.shown_rows).values()))
        interval = screens.animation_interval()
        for step in range(1, len(screens.animation_frames)):
            previous = len(partial)
            screens.advance(start + interval * (step + 0.1))
            names = [name for name, *_ in partial[previous:]]
            self.assertEqual(len(names), len(set(names)))
        background = screens.shown_rows.copy()
        previous = len(partial)
        screens.advance(start + interval * (len(screens.animation_frames) + 2))
        self.assertEqual(screens.rain_cycle, 1)
        for name, display, row, payload in partial[previous:]:
            self.assertEqual(sum(a != b for a, b in zip(background[name, display, row], payload)), 1)
        self.assertFalse(normal)

        now = IDLE_SECONDS + 30
        screens.apply_preferences(replace(settings, screensaver_pattern="split_pulse"), now)
        screens.advance(now)
        self.assertEqual(screens.mode, "idle")
        screens.report("mf", {"buttons": 0, "deltas": (1,)}, now + 1, fresh=True)
        self.assertIsNone(screens.mode)
        self.assertTrue(normal)
        self.assertEqual(screens.shown_rows, screens.waiting_rows)

    def test_disabling_stops_startup_and_idle_until_reenabled(self):
        screens = PanelScreens(lambda *_: None, ("bt",))
        screens.waiting(0, play_intro=True)
        screens.set_enabled(False, 1)
        self.assertIsNone(screens.mode)
        screens.connected(10)
        screens.advance(11 + IDLE_SECONDS)
        self.assertIsNone(screens.mode)
        screens.set_enabled(True, 150)
        screens.advance(150 + IDLE_SECONDS - 1)
        self.assertIsNone(screens.mode)
        screens.advance(150 + IDLE_SECONDS)
        self.assertEqual(screens.mode, "idle")

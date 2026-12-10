from itertools import groupby
import unittest
from unittest.mock import patch

from element_patterns import DEFAULT_PATTERN
from dataclasses import replace

from element_logo import LOGO_SECONDS
from element_idle import IDLE_SECONDS, VERSION_CARD_SECONDS, VERSION_FALL_STEP, VERSION_HOLD_SECONDS, PanelScreens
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

    def test_version_card_shifts_one_column_and_falls_off_each_oled(self):
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"))
        screens.classic = True  # Classic opens with the version card; the current look opens with the logo.
        version = f"Nudge {APP_VERSION}".encode("ascii")
        center = (32 - len(version)) // 2
        screens.waiting(0, play_intro=True)
        for panel, display in DESK_ORDER:
            self.assertEqual(screens.shown_rows[panel, display, 0].index(version), center)
        for row in range(5):
            screens.advance(VERSION_HOLD_SECONDS + VERSION_FALL_STEP * row + 0.01)
            for panel, display in DESK_ORDER:
                self.assertEqual(screens.shown_rows[panel, display, row].index(version), center + 1)
                for other in set(range(5)) - {row}:
                    self.assertEqual(screens.shown_rows[panel, display, other], BLANK_ROW)
        screens.advance(VERSION_CARD_SECONDS)
        self.assertNotIn(version, b"".join(screens.shown_rows.values()))
        screens.advance(screens.intro_until - VERSION_CARD_SECONDS + 0.01)
        self.assertIn(version, screens.shown_rows["mf", 1, 0])
        screens.report("kb", {"buttons": 0, "deltas": (1,)}, screens.intro_until - 0.5, fresh=True)
        self.assertEqual(screens.shown_rows, screens.waiting_rows)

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
        screens.advance(screens.intro_until)
        screens.connected(10)
        screens.advance(10)
        self.assertEqual(screens.mode, "startup")
        screens.advance(screens.intro_until)
        screens.focused(20)
        deadline = 20 + IDLE_SECONDS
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
        screens.advance(10 + 15 * 60 - VERSION_CARD_SECONDS - 0.01)
        self.assertEqual(screens.mode, "idle")
        self.assertTrue(screens.shown_rows[SIGNED_ROW].endswith(b" NUDGE " + APP_VERSION.encode()))
        self.assertIsNotNone(self.square_column(unsigned(screens.shown_rows)))

        writes.clear()
        cutoff = 10 + 15 * 60
        screens.advance(cutoff - VERSION_CARD_SECONDS + 0.01)
        self.assertIn(f"Nudge {APP_VERSION}".encode(), screens.shown_rows["mf", 1, 0])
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
                screens.advance(IDLE_SECONDS + VERSION_CARD_SECONDS)
                self.assertEqual(screens.shown_rows, first_frame(screens))
                screens.report("mf", {"buttons": 0, "deltas": (1,)}, IDLE_SECONDS + VERSION_CARD_SECONDS + 1, fresh=True)
                self.assertEqual(screens.shown_rows, screens.waiting_rows)

    def test_code_rain_stays_filled_when_looping_and_uses_sparse_writes_only_during_animation(self):
        normal, partial = [], []
        screens = PanelScreens(lambda *row: normal.append(row), ("bt", "mf", "tk", "kb"),
                               animate=lambda *row: partial.append(row))
        settings = Preferences(screensaver_pattern="code_rain", startup_animation=False, animation_speed=2)
        screens.apply_preferences(settings, 0)
        screens.waiting(0, play_intro=True)
        screens.advance(IDLE_SECONDS)
        normal.clear()
        start = IDLE_SECONDS + VERSION_CARD_SECONDS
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

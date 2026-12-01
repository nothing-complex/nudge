from itertools import groupby
from math import ceil
import unittest

from element_idle import (
    IDLE_SECONDS, STARTUP_FRAME_INTERVAL, STARTUP_SECONDS, PanelScreens, idle_frame,
)


DESK_ORDER = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))
BLANK_ROW = b" " * 32
SQUARE = b"\xa0"


def desk_rows(frame):
    return tuple(b"".join(frame[panel, display, row] for panel, display in DESK_ORDER) for row in range(5))


def surface_runs(positions):
    surfaces = (None if column is None else DESK_ORDER[column // 32] for column in positions)
    return [(surface, sum(1 for _ in steps)) for surface, steps in groupby(surfaces)]


class ElementIdleTests(unittest.TestCase):
    def square_column(self, frame):
        rows = desk_rows(frame)
        expected_blank = BLANK_ROW * len(DESK_ORDER)
        self.assertTrue(all(row == expected_blank for index, row in enumerate(rows) if index != 2))
        self.assertIn(rows[2].strip(), (b"", SQUARE))
        self.assertEqual(rows[2].replace(SQUARE, b" "), expected_blank)
        return rows[2].find(SQUARE) if SQUARE in rows[2] else None

    def test_startup_crosses_the_desk_with_a_single_square_and_two_dark_gaps(self):
        startup_frames = ceil(STARTUP_SECONDS / STARTUP_FRAME_INTERVAL)
        expected_keys = {(panel, display, row) for panel, display in DESK_ORDER for row in range(5)}
        positions = []
        for phase in range(startup_frames):
            frame = idle_frame(phase, startup=True)
            self.assertEqual(frame.keys(), expected_keys)
            self.assertTrue(all(len(row) == 32 for row in frame.values()))
            positions.append(self.square_column(frame))
        runs = surface_runs(positions)
        bt, mf_left, mf_right, tk, kb = DESK_ORDER
        self.assertEqual([surface for surface, _ in runs], [bt, mf_left, mf_right, None, tk, None, kb])
        self.assertEqual([periods for surface, periods in runs if surface is None], [3, 3])
        self.assertEqual([column for column in positions if column is not None], list(range(1, 160, 4)))

    def test_idle_reverses_the_square_and_uses_the_same_wide_gaps_returning(self):
        startup_frames = ceil(STARTUP_SECONDS / STARTUP_FRAME_INTERVAL)
        positions = [self.square_column(idle_frame(phase)) for phase in range(2 * startup_frames - 1)]
        bt, mf_left, mf_right, tk, kb = DESK_ORDER
        runs = surface_runs(positions)
        self.assertEqual([surface for surface, _ in runs],
                         [bt, mf_left, mf_right, None, tk, None, kb, None, tk, None, mf_right, mf_left, bt])
        self.assertEqual([periods for surface, periods in runs if surface is None], [3] * 4)
        self.assertEqual(positions[startup_frames - 1:], positions[:startup_frames][::-1])

    def test_subset_uses_only_the_requested_display(self):
        self.assertEqual(idle_frame(0, ()), {})
        frame = idle_frame(0, (("mf", 1),))
        self.assertEqual(set(frame), {("mf", 1, row) for row in range(5)})
        self.assertTrue(frame["mf", 1, 2].strip())

    def test_wake_restores_newest_labels_and_ignores_empty_or_stale_reports(self):
        shown = {}
        screens = PanelScreens(lambda name, display, row, data: shown.update({(name, display, row): data}),
                               ("kb", "mf"))
        screens.waiting(0, play_intro=True)
        screens.advance(STARTUP_SECONDS)
        screens.connected(10)
        screens.advance(10)
        self.assertEqual(screens.mode, "startup")
        screens.advance(10 + STARTUP_SECONDS)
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
        screens.waiting(10)
        screens.advance(10 + IDLE_SECONDS)
        screens.advance(10 + 15 * 60 - 0.01)
        self.assertEqual(screens.mode, "idle")
        self.assertIsNotNone(self.square_column(screens.shown_rows))

        writes.clear()
        cutoff = 10 + 15 * 60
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

import time
import unittest
from threading import Thread
from dataclasses import replace

from element_display import OUTPUT_BYTES, element_glyph_report
from element_glyphs import (
    CELL_HEIGHT, EMPTY, FULL, GLYPH_SETS, SLOTS, bitmap, column_bars, column_trace, fill_row, render_cell,
)
from element_idle import PanelScreens
from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS
from element_settings import Preferences
from element_workers import PanelWorkers
from tangent_native import PANELS


def lit_dots(rows, glyphs):
    """Count lit dots in each cell column of a five-row screen."""
    counts = []
    for column in range(len(rows[0])):
        total = 0
        for row in rows:
            cell = render_cell(row[column], glyphs)
            total += sum(bin(line).count("1") for line in cell) // 5 if cell else 0
        counts.append(total)
    return counts



# These tests cover the custom-character code, which stays in place while live panels hide it.
_glyphs_on = None


def setUpModule():
    global _glyphs_on
    from unittest.mock import patch
    _glyphs_on = patch("element_idle.CUSTOM_GLYPHS_WORK", True)
    _glyphs_on.start()


def tearDownModule():
    _glyphs_on.stop()

class GlyphReportTests(unittest.TestCase):
    def test_glyph_report_matches_the_hub_layout(self):
        rows = bitmap(("#####", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#####"))
        report = element_glyph_report("mf", 1, 3, rows)
        self.assertEqual(report[:12], bytes.fromhex("00 04 01 03 1f 11 11 11 11 11 11 1f"))
        self.assertEqual(len(report), OUTPUT_BYTES)
        self.assertEqual(report[12:], bytes(OUTPUT_BYTES - 12))

    def test_glyph_report_rejects_bad_slots_and_rows(self):
        for display, slot, rows in ((2, 0, (0,) * 8), (0, 8, (0,) * 8), (0, 0, (0,) * 7), (0, 0, (0x20,) * 8)):
            with self.subTest(display=display, slot=slot), self.assertRaises(ValueError):
                element_glyph_report("mf", display, slot, rows)
        with self.assertRaises(ValueError):
            element_glyph_report("kb", 1, 0, (0,) * 8)


class GlyphDrawingTests(unittest.TestCase):
    def test_every_set_fills_eight_slots_of_five_dots(self):
        for name, glyphs in GLYPH_SETS.items():
            with self.subTest(name=name):
                self.assertEqual(len(glyphs), SLOTS)
                for rows in glyphs:
                    self.assertEqual(len(rows), CELL_HEIGHT)
                    self.assertTrue(all(0 <= row <= 0x1F for row in rows))

    def test_bars_reach_forty_levels(self):
        heights = [level / 40 for level in range(32)]
        rows = column_bars(heights)
        self.assertEqual(lit_dots(rows, GLYPH_SETS["bars"]), list(range(32)))
        full = column_bars([1.0])
        self.assertEqual([row[0] for row in full], [FULL] * 5)
        self.assertEqual([row[0] for row in column_bars([0.0])], [EMPTY] * 5)

    def test_trace_lights_one_dot_per_column(self):
        rows = column_trace([0.0, 0.5, 0.999, None])
        self.assertEqual(lit_dots(rows, GLYPH_SETS["trace"]), [1, 1, 1, 0])
        self.assertEqual(rows[4][0], 0x00)
        self.assertEqual(rows[0][2], 0x07)

    def test_fill_row_steps_one_dot_column_at_a_time(self):
        self.assertEqual(fill_row(0), b" " * 32)
        self.assertEqual(fill_row(1), bytes([FULL]) * 32)
        self.assertEqual(fill_row(7 / 160), bytes([FULL, 0x01]) + b" " * 30)


class GlyphPatternTests(unittest.TestCase):
    def test_glyph_patterns_fill_every_row_with_valid_codes(self):
        expected = {(name, display, row) for name, display in DISPLAY_ROUTE for row in range(PANELS[name].rows)}
        for key, pattern in SCREENSAVER_PATTERNS.items():
            if pattern.glyphs is None:
                continue
            with self.subTest(pattern=key):
                frames = list(pattern.frames(DISPLAY_ROUTE, gap_frames=2))
                self.assertGreater(len(frames), 20)
                for frame in frames:
                    self.assertEqual(set(frame), expected)
                    for payload in frame.values():
                        self.assertEqual(len(payload), 32)
                        self.assertTrue(all(code < SLOTS or 32 <= code <= 126 or code == FULL for code in payload))

    def test_screens_upload_the_glyph_set_once_before_the_first_frame(self):
        events = []
        screens = PanelScreens(lambda *row: events.append(("row", row[:3])), ("bt", "mf", "tk", "kb"),
                               define_glyph=lambda *glyph: events.append(("glyph", glyph[:3])))
        screens.apply_preferences(replace(Preferences(), screensaver_pattern="tide", startup_animation=False), 0)
        screens.advance(0)
        idle = screens.idle_seconds + 1
        for step in range(40):
            screens.advance(idle + step * 0.2)
        glyphs = [event for event in events if event[0] == "glyph"]
        self.assertEqual(len(glyphs), 5 * SLOTS)
        first_glyph = next(i for i, event in enumerate(events) if event[0] == "glyph")
        last_glyph = max(i for i, event in enumerate(events) if event[0] == "glyph")
        # The version card is plain text. The first tide frame follows the upload.
        self.assertEqual(last_glyph - first_glyph + 1, 5 * SLOTS)
        self.assertTrue(any(event[0] == "row" for event in events[last_glyph + 1:]))


class FakePanel:
    name = "mf"
    next_write = 0.0

    def __init__(self):
        self.calls = []

    def define_glyph(self, display, slot, rows):
        self.calls.append(("glyph", display, slot))

    def write_row(self, display, row, payload, partial=False):
        self.calls.append(("row", display, row))

    def read_input(self, timeout):
        time.sleep(0.005)
        return None


class GlyphWorkerTests(unittest.TestCase):
    def test_reconnect_replays_glyphs_before_rows(self):
        workers = PanelWorkers(("mf",))
        workers.display("mf", 1, 0, b"\x00\x01".ljust(32))
        workers.glyph("mf", 1, 0, (0x1F,) * 8)
        workers.glyph("mf", 1, 1, (0x10,) * 8)
        panel = FakePanel()
        worker = Thread(target=workers.run_open_panel, args=(panel,), daemon=True)
        worker.start()
        deadline = time.monotonic() + 2
        while len(panel.calls) < 3 and time.monotonic() < deadline:
            time.sleep(0.005)
        workers.stop.set()
        with workers.condition:
            workers.condition.notify_all()
        worker.join(2)
        self.assertEqual(panel.calls, [("glyph", 1, 0), ("glyph", 1, 1), ("row", 1, 0)])


if __name__ == "__main__":
    unittest.main()

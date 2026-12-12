import unittest
from unittest.mock import patch

from element_display import ElementPanel, element_cell_report, element_row_report, mf_ruler_report
from element_idle import PanelScreens
from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS, desk_route, is_grid_row
from element_settings import SETTING_CHOICES, read_settings
from element_workers import PanelWorkers


class FakeHid:
    def __init__(self):
        self.reports = []

    def write_report(self, handle, report, deadline):
        self.reports.append(report)


class CellReportTests(unittest.TestCase):
    def test_meter_and_text_layouts(self):
        self.assertEqual(element_cell_report("bt", 4, ("meter", 0x02, 20, 70))[:6], bytes((0, 0x0B, 4, 2, 20, 70)))
        self.assertEqual(element_cell_report("tk", 0, ("text", 0x04, b"LIFT"))[:9], b"\0\x0a\0\x04\x04LIFT")
        self.assertEqual(len(element_cell_report("mf", 8, ("meter", 0, 0, 100))), 65)

    def test_meters_clamp_and_equal_ends_stay_empty(self):
        self.assertEqual(element_cell_report("bt", 0, ("meter", 0xFF, -5, 140))[3:6], bytes((0x06, 0, 100)))
        self.assertEqual(element_cell_report("bt", 0, ("meter", 0, 0, 0))[4:6], bytes((1, 1)))

    def test_cell_text_stays_short_and_printable(self):
        # A long write of 0x80+ bytes once switched an Mf's cell graphics off until it was replugged.
        for text in (b"TEN CHARS!", b"\xa0", b"\x01"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                element_cell_report("bt", 0, ("text", 0, text))
        with self.assertRaises(ValueError):
            element_cell_report("bt", 9, ("meter", 0, 1, 2))

    def test_ruler_line_layout(self):
        self.assertEqual(mf_ruler_report(1, b"NUDGE")[:10], b"\0\x0c\x01\0\x05NUDGE")
        with self.assertRaises(ValueError):
            mf_ruler_report(3, b"HIDDEN")


class PanelModeTests(unittest.TestCase):
    def setUp(self):
        self.hid = FakeHid()
        self.panel = ElementPanel("bt", hid=self.hid)
        self.panel.handle = object()
        self.panel.next_owner_check = float("inf")

    def test_switching_modes_resends_what_the_other_mode_blanked(self):
        row = b"LIFT".ljust(32)
        self.assertTrue(self.panel.write_row(0, 0, row))
        self.assertFalse(self.panel.write_row(0, 0, row))
        self.assertTrue(self.panel.write_cell(0, ("meter", 0, 10, 40)))
        self.assertFalse(self.panel.write_cell(0, ("meter", 0, 10, 40)))
        self.assertTrue(self.panel.write_row(0, 0, row))
        self.assertTrue(self.panel.write_cell(0, ("meter", 0, 10, 40)))
        self.assertEqual([report[1] for report in self.hid.reports], [0x01, 0x0B, 0x01, 0x0B])


class WorkerReplayTests(unittest.TestCase):
    def test_reconnect_replays_only_the_newest_mode(self):
        workers = PanelWorkers(("bt",))
        workers.display("bt", 0, 0, b" " * 32)
        workers.display("bt", 0, ("cell", 0), ("meter", 0, 1, 2))
        self.assertEqual(set(workers.latest["bt"]), {(0, ("cell", 0))})
        workers.display("bt", 0, 1, b" " * 32)
        self.assertEqual(set(workers.latest["bt"]), {(0, 1)})


class ScreenModeTests(unittest.TestCase):
    def test_leaving_grid_mode_redraws_every_text_row(self):
        writes = []
        screens = PanelScreens(lambda *row: writes.append(row[:3]), ("bt",))
        screens.draw(screens.waiting_rows)
        screens.write(("bt", 0, ("cell", 0)), ("meter", 0, 1, 50))
        writes.clear()
        screens.draw(screens.waiting_rows)
        self.assertEqual(sorted(writes), sorted(screens.waiting_rows))


class TextAndGridPatternTests(unittest.TestCase):
    TEXT = ("static", "fog", "static_rain", "decode", "ascii_tide")

    def test_grading_patterns_work_with_text_only_and_follow_the_desk(self):
        for name in ("node_run", "rgb_parade", "print_wipe"):
            pattern = SCREENSAVER_PATTERNS[name]
            self.assertIn(name, SETTING_CHOICES["screensaver_pattern"])
            self.assertEqual(read_settings({"screensaver_pattern": name}).screensaver_pattern, name)
            self.assertIsNone(pattern.glyphs)
            self.assertTrue(pattern.partial_rows)
            for route in (DISPLAY_ROUTE, desk_route("kb,mf,bt,tk"), (("mf", 0), ("mf", 1)), (("tk", 0),)):
                frames = list(pattern.frames(route, gap_frames=2))
                keys = {(*s, row) for s in route for row in range(5)}
                for frame in frames:
                    self.assertEqual(set(frame), keys)
                    for address, payload in frame.items():
                        element_row_report(*address, payload)
                for screen in route:
                    self.assertTrue(any(f[k] != frames[0][k] for f in frames for k in keys if k[:2] == screen))
                if name == "node_run":
                    self.assertIn(b"01 INPUT", frames[0][*route[0], 2])
                    self.assertTrue(all(c & 128 for c in frames[4][*route[0], 2][3:14]))
                elif name == "rgb_parade":
                    self.assertTrue(all(f[*route[0], 4][5::11] == b"RGB" for f in frames))
                else:
                    self.assertEqual(frames[0], frames[-1])
                    self.assertNotEqual(frames[0], frames[len(frames)//2])
                    # The moving boundary changes only a narrow slice on a single screen.
                    for before, after in zip(frames, frames[1:]):
                        changed = [key for key in before if before[key] != after[key]]
                        self.assertLessEqual(len(changed), 5)
                        for k in changed:
                            self.assertLessEqual(sum(a != b for a, b in zip(before[k], after[k])), 3)

    def test_text_patterns_draw_full_rows(self):
        for name in self.TEXT:
            pattern = SCREENSAVER_PATTERNS[name]
            self.assertIsNone(pattern.glyphs)
            for frame in pattern.frames(DISPLAY_ROUTE, gap_frames=2):
                self.assertTrue(all(isinstance(row, int) and len(payload) == 32
                                    for (_, _, row), payload in frame.items()), name)

    def test_meter_wave_keeps_grid_panels_free_of_text_rows(self):
        for frame in SCREENSAVER_PATTERNS["meter_wave"].frames(DISPLAY_ROUTE, gap_frames=2):
            grid = {name for name, _, row in frame if is_grid_row(row)}
            self.assertEqual(grid, {"bt", "mf", "tk"})
            self.assertTrue(all(name == "kb" for name, _, row in frame if not is_grid_row(row)))
            for (name, _, row), payload in frame.items():
                if is_grid_row(row) and row[0] == "cell":
                    element_cell_report(name, row[1], payload)


if __name__ == "__main__":
    unittest.main()

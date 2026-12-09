from dataclasses import replace
from decimal import Decimal
import unittest
from unittest.mock import patch

from element_idle import HANDBACK_STEP, PanelScreens
from element_patterns import DISPLAY_ROUTE
from element_readout import Readouts
from element_settings import Preferences
from element_spread import COLUMNS, ROWS, neighbours, spread, views_for
from element_value_map import OFFSET_FIELDS, ValueTarget

D = Decimal


@patch("element_glyphs.CUSTOM_GLYPHS_WORK", True)
class SpreadViewTests(unittest.TestCase):
    def test_neighbours_run_outward_from_the_source_panel(self):
        self.assertEqual(neighbours(DISPLAY_ROUTE, "tk"), [("mf", 1), ("kb", 0), ("mf", 0), ("bt", 0)])
        self.assertEqual(neighbours(DISPLAY_ROUTE, "kb"), [("tk", 0), ("mf", 1), ("mf", 0), ("bt", 0)])
        # Both Mf screens belong to the source, so Bt and Tk are equally near. Left goes first.
        self.assertEqual(neighbours(DISPLAY_ROUTE, "mf"), [("bt", 0), ("tk", 0), ("kb", 0)])

    def test_every_supported_control_draws_valid_screens(self):
        cases = [
            (("lift_r", "lift_g", "lift_b"), {"lift_r": D("0.03"), "lift_g": D("-0.01"), "lift_b": D("-0.02")}),
            (("gain_r", "gain_g", "gain_b"), {"gain_r": D("1.10"), "gain_g": D("1.00"), "gain_b": D("0.95")}),
            (OFFSET_FIELDS, {"offset_r": D("26.0"), "offset_g": D("25.0"), "offset_b": D("24.0")}),
            (("contrast",), {"contrast": D("1.300"), "pivot": D("0.435")}),
            (("pivot",), {"pivot": D("0.300")}),
            (("saturation",), {"saturation": D("80.0")}),
            (("hue",), {"hue": D("56.0")}),
            (("gamma_y",), {"gamma_y": D("0.05")}),
        ]
        for fields, values in cases:
            with self.subTest(fields=fields):
                views = views_for(fields, values)
                self.assertTrue(views)
                for view in views:
                    rows, glyphs = view.payload()
                    self.assertEqual(len(rows), ROWS)
                    self.assertTrue(all(len(row) == COLUMNS for row in rows))
                    self.assertLessEqual(len(glyphs), 8)
                    used = {code for row in rows for code in row if code < 8}
                    self.assertLessEqual(used, set(range(len(glyphs))))

    def test_unknown_or_incomplete_values_draw_nothing(self):
        self.assertEqual(views_for(("temperature",), {"temperature": D(1)}), [])
        self.assertEqual(views_for(("lift_r", "lift_g", "lift_b"), {"lift_r": D(0)}), [])

    def test_contrast_ruler_spreads_tones_away_from_the_pivot(self):
        flat, steep = (views_for(("contrast",), {"contrast": D(value), "pivot": D("0.5")})[1].payload()[0]
                       for value in ("1.0", "1.5"))
        def ticks(row):
            return [column for column, code in enumerate(row) if code < 8]
        self.assertEqual(ticks(flat[1]), ticks(flat[3]))
        # The tone at 0.375 moves from column 14 to 12, and 0.625 from 20 to 22. The ends bunch up.
        self.assertIn(14, ticks(flat[3]))
        self.assertIn(12, ticks(steep[3]))
        self.assertNotIn(14, ticks(steep[3]))
        self.assertIn(22, ticks(steep[3]))
        self.assertLess(len(ticks(steep[3])), 9)

    def test_spread_places_the_wheel_next_to_the_tk(self):
        pictures = spread(DISPLAY_ROUTE, "tk", ("lift_r", "lift_g", "lift_b"),
                          {"lift_r": D("0.05"), "lift_g": D(0), "lift_b": D(0)})
        self.assertEqual(list(pictures), [("mf", 1), ("kb", 0), ("mf", 0)])
        self.assertTrue(pictures["mf", 1][0][0].startswith(b" lift"))


class ScreensSpreadTests(unittest.TestCase):
    def setUp(self):
        glyphs = patch("element_glyphs.CUSTOM_GLYPHS_WORK", True)
        glyphs.start()
        self.addCleanup(glyphs.stop)
        self.rows, self.glyphs = [], []
        self.screens = PanelScreens(lambda *row, **_: self.rows.append(row[:4]), ("bt", "mf", "tk", "kb"),
                                    enabled=False, define_glyph=lambda *glyph: self.glyphs.append(glyph[:3]))
        for name, display in self.screens.surfaces:
            for row in range(5):
                self.screens.display(name, display, row, f"{name} {display} {row}".encode().ljust(32))
        self.rows.clear()
        self.pictures = spread(self.screens.surfaces, "kb", ("contrast",), {"contrast": D("1.3"), "pivot": D("0.4")})

    def shown(self, name, display=0, row=0):
        return self.screens.shown_rows[name, display, row]

    def test_borrowed_screens_return_outside_in_after_the_hold(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        self.assertTrue(self.shown("tk").startswith(b" contrast"))
        self.assertTrue(self.shown("mf", 1).startswith(b" tones"))
        self.assertEqual(self.shown("kb"), b"kb 0 0".ljust(32))
        self.screens.advance(14.0)
        self.assertEqual(self.shown("mf", 1), b"mf 1 0".ljust(32))
        self.assertTrue(self.shown("tk").startswith(b" contrast"))
        self.screens.advance(14.0 + HANDBACK_STEP)
        self.assertEqual(self.shown("tk"), b"tk 0 0".ljust(32))

    def test_touching_a_borrowed_panel_restores_it_at_once(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        self.screens.report("tk", {"buttons": 0, "deltas": (1, 0)}, 10.5, True)
        self.assertEqual(self.shown("tk"), b"tk 0 0".ljust(32))
        self.assertTrue(self.shown("mf", 1).startswith(b" tones"))

    def test_labels_change_underneath_and_appear_on_hand_back(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        self.screens.display("tk", 0, 0, b"PRIMARIES B".ljust(32))
        self.assertTrue(self.shown("tk").startswith(b" contrast"))
        self.screens.advance(20.0)
        self.assertEqual(self.shown("tk"), b"PRIMARIES B".ljust(32))

    def test_glyphs_are_uploaded_only_when_they_change(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        first = len(self.glyphs)
        self.assertGreater(first, 0)
        self.screens.show_spread("kb", self.pictures, 10.5, 4.0)
        self.assertEqual(len(self.glyphs), first)

    def test_switching_off_or_zero_hold_keeps_the_labels(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 0)
        self.assertEqual(self.shown("tk"), b"tk 0 0".ljust(32))
        self.screens.apply_preferences(replace(Preferences(), panel_focus=False, screensaver=False), 10.0)
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        self.assertEqual(self.shown("tk"), b"tk 0 0".ljust(32))


class ReadoutListenerTests(unittest.TestCase):
    def test_contrast_reads_pivot_too_and_reports_both(self):
        heard = []
        readouts = Readouts(lambda *_: None)
        readouts.listener = lambda panel, fields, values: heard.append((panel, fields, values))
        target = ValueTarget(1, 0, ("contrast",))
        readouts.move("kb", target, 1.0)
        self.assertEqual(readouts.pending(1.1), ["contrast", "pivot"])
        readouts.update({"contrast": D("1.2"), "pivot": D("0.4")}, 1.1)
        self.assertEqual(heard, [("kb", ("contrast",), {"contrast": D("1.2"), "pivot": D("0.4")})])

    def test_without_a_listener_only_the_target_is_read(self):
        readouts = Readouts(lambda *_: None)
        readouts.move("kb", ValueTarget(1, 0, ("contrast",)), 1.0)
        self.assertEqual(readouts.pending(1.1), ["contrast"])


if __name__ == "__main__":
    unittest.main()

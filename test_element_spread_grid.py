from decimal import Decimal
import unittest

from element_display import element_cell_report, mf_ruler_report
from element_idle import PanelScreens
from element_patterns import DISPLAY_ROUTE, desk_route, is_grid_row
from element_spread import spread
import element_spread_grid as grid

D = Decimal


def check(picture, panel):
    for (display, row), payload in picture.rows_for(panel).items():
        if row[0] == "cell":
            element_cell_report(panel, row[1], payload)
        else:
            mf_ruler_report(row[1], payload[0], wide=payload[1])


class GridViewTests(unittest.TestCase):
    def test_every_picture_encodes_as_safe_cells(self):
        pictures = [
            *grid.views_for(("lift_r", "lift_g", "lift_b"), {"lift_r": D("0.05"), "lift_g": 0, "lift_b": D("-0.2")}),
            *grid.views_for(("contrast",), {"contrast": D("1.4"), "pivot": D("0.4")}),
            *grid.views_for(("saturation",), {"saturation": D("72.5")}),
            *grid.views_for(("hue",), {"hue": D("41")}),
            *grid.views_for(("gamma_y",), {"gamma_y": D("0.03")}),
            grid.reframe_rows([("Zoom", "1.25"), ("Position X", "-200"), ("Crop Left", "12")]),
            grid.ofx_rows({"effect": "Glow", "page": 1, "count": 3, "short": "Threshold", "kind": "slider",
                           "value": D("0.766"), "start": D("0.7"), "others": [("Spread", "0.5"), ("Gain", "1.2")]}),
            grid.ofx_rows({"effect": "Film Grain", "page": 2, "count": 2, "short": "Preset", "kind": "option",
                           "value": "35mm 200T", "start": "16mm 500T", "others": []}),
        ]
        self.assertEqual(len(pictures), 12)
        for picture in pictures:
            if isinstance(picture, grid.GridPicture):
                for panel in grid.GRID_PANELS:
                    check(picture, panel)
            else:
                lines, glyphs = picture
                self.assertEqual(glyphs, ())
                self.assertEqual([len(line) for line in lines], [32] * 5)
                # Only ASCII, inverted ASCII and spaces: no custom or junk character codes.
                self.assertTrue(all(32 <= code & 0x7F <= 126 for line in lines for code in line))

    def test_bipolar_bars_grow_from_the_shared_edge(self):
        self.assertEqual(grid.bipolar(0.4), (grid.EMPTY_METER, ("meter", 0, 0, 40)))
        self.assertEqual(grid.bipolar(-0.4), (("meter", 0, 100, 60), grid.EMPTY_METER))
        self.assertEqual(grid.bipolar(0), (grid.EMPTY_METER, grid.EMPTY_METER))

    def test_numbers_go_next_to_the_control_and_graphics_further_out(self):
        fields = ("lift_r", "lift_g", "lift_b")
        values = {"lift_r": D("0.05"), "lift_g": D(0), "lift_b": D(0)}
        # Kb at the right end: numbers on the Tk, the curve on the Mf screen nearer to it, balance on the Bt.
        pictures = spread(DISPLAY_ROUTE, "kb", fields, values)
        self.assertEqual(list(pictures), [("tk", 0), ("mf", 1), ("bt", 0)])
        self.assertIsInstance(pictures["tk", 0], grid.GridPicture)
        # Tk in the middle: numbers on one side (the Mf, left for Lift), the curve on the other (the Kb).
        pictures = spread(DISPLAY_ROUTE, "tk", fields, values)
        self.assertEqual(list(pictures), [("mf", 0), ("kb", 0), ("bt", 0)])
        # Gain prefers the right side, so its numbers land on the Kb, drawn as text there.
        gain = {"gain_r": D("1.1"), "gain_g": D(1), "gain_b": D(1)}
        pictures = spread(DISPLAY_ROUTE, "tk", ("gain_r", "gain_g", "gain_b"), gain)
        self.assertEqual(list(pictures)[0], ("kb", 0))
        lines, _ = pictures["kb", 0]
        self.assertIn(b"R +0.100", lines[1])

    def test_placement_follows_the_desk_order(self):
        fields = ("contrast",)
        values = {"contrast": D("1.3"), "pivot": D("0.4")}
        route = desk_route("kb,tk,bt,mf")
        self.assertEqual(list(spread(route, "bt", fields, values)), [("tk", 0), ("mf", 0)])
        self.assertEqual(list(spread(route, "kb", fields, values)), [("tk", 0), ("bt", 0)])

    def test_ties_follow_the_ball_or_a_chosen_side(self):
        # Kb, Bt, Tk, Mf: the Bt and Mf are both next to the Tk, so Gain reads right and Lift left.
        route = desk_route("kb,bt,tk,mf")
        gain = {"gain_y": D("1.1")}
        self.assertEqual(list(spread(route, "tk", ("gain_y",), gain))[0], ("mf", 0))
        self.assertEqual(list(spread(route, "tk", ("lift_y",), {"lift_y": D("0.02")}))[0], ("bt", 0))
        left = grid.ReadoutOptions(ties="left")
        self.assertEqual(list(spread(route, "tk", ("gain_y",), gain, left))[0], ("bt", 0))

    def test_fixed_layout_uses_the_chosen_panels(self):
        route = desk_route("kb,bt,tk,mf")
        lift = {"lift_r": D("0.01"), "lift_g": D(0), "lift_b": D(0)}
        fields = ("lift_r", "lift_g", "lift_b")
        fixed = grid.ReadoutOptions(layout="fixed", numbers="kb", graphics="bt")
        pictures = spread(route, "tk", fields, lift, fixed)
        self.assertEqual(list(pictures), [("kb", 0), ("bt", 0)])
        self.assertIn(b"R +0.010", pictures["kb", 0][0][1])
        # Gain lands in the same places as Lift.
        gain = spread(route, "tk", ("gain_y",), {"gain_y": D("1.1")}, fixed)
        self.assertEqual(list(gain), [("kb", 0), ("bt", 0)])
        # A panel's own control skips its fixed picture, and graphics can be turned off.
        self.assertEqual(list(spread(route, "kb", ("gain_y",), {"gain_y": D("1.1")}, fixed)), [("bt", 0)])
        off = grid.ReadoutOptions(layout="fixed", numbers="mf", graphics="off")
        self.assertEqual(list(spread(route, "tk", fields, lift, off)), [("mf", 0)])

    def test_curve_follows_contrast_and_marks_the_pivot(self):
        lines, _ = grid.curve_lines(lambda x: (x - 0.5) * 1.6 + 0.5, "contrast", mark=0.5)
        self.assertTrue(lines[0].startswith(b"'CONTRAST") or lines[0][1:9] == b"CONTRAST")
        self.assertTrue(any(code & 0x80 for line in lines for code in line))
        # Shadows sit on the bottom row, highlights on the top row.
        self.assertIn(b"_", lines[4][:4])


class DeskOrderTests(unittest.TestCase):
    def test_screens_follow_the_saved_desk_order(self):
        from element_settings import Preferences, read_settings
        screens = PanelScreens(lambda *_: None, ("bt", "mf", "tk", "kb"), enabled=False)
        screens.apply_preferences(Preferences(desk_order="kb,mf,tk,bt"), 0)
        self.assertEqual(screens.surfaces, (("kb", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("bt", 0)))
        # Old profiles have no desk order and keep today's layout; nonsense falls back too.
        self.assertEqual(read_settings({}).desk_order, "bt,mf,tk,kb")
        self.assertEqual(read_settings({"desk_order": "bt,bt,tk,kb"}).desk_order, "bt,mf,tk,kb")


class DeskGapTests(unittest.TestCase):
    def test_wide_gaps_sit_beside_the_tk_on_any_desk(self):
        from element_patterns import WIDE_GAPS, desk_columns, is_wide_gap
        default = DISPLAY_ROUTE
        self.assertEqual({pair for pair in zip(default, default[1:]) if is_wide_gap(*pair)}, WIDE_GAPS)
        route = desk_route("kb,bt,tk,mf")
        self.assertEqual([pair for pair in zip(route, route[1:]) if is_wide_gap(*pair)],
                         [(("bt", 0), ("tk", 0)), (("tk", 0), ("mf", 0))])
        # The desk is equally wide in any order: two wide gaps, two narrow ones.
        self.assertEqual(desk_columns(route)[1], desk_columns(default)[1])


class GridBorrowTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.screens = PanelScreens(lambda *row, **_: self.rows.append(row[:4]), ("bt", "mf", "tk", "kb"),
                                    enabled=False)
        for name, display in self.screens.surfaces:
            for row in range(5):
                self.screens.display(name, display, row, f"{name} {display} {row}".encode().ljust(32))
        self.rows.clear()
        self.pictures = spread(self.screens.surfaces, "kb", ("contrast",), {"contrast": D("1.3"), "pivot": D("0.4")})

    def test_a_grid_borrows_both_mf_screens_and_hands_them_back_together(self):
        pictures = spread(self.screens.surfaces, "tk", ("lift_r", "lift_g", "lift_b"),
                          {"lift_r": D("0.05"), "lift_g": D(0), "lift_b": D(0)})
        self.screens.show_spread("tk", pictures, 10.0, 4.0)
        self.assertIn(("mf", 1), self.screens.borrowed)
        self.assertTrue(any(name == "mf" and is_grid_row(row) for name, _, row, _ in self.rows))
        self.rows.clear()
        # Live labels for a borrowed grid panel wait underneath instead of breaking the grid.
        self.screens.display("mf", 1, 2, b"new label".ljust(32))
        self.assertEqual(self.rows, [])
        self.screens.report("mf", {"buttons": 1, "deltas": ()}, 11.0, True)
        self.assertNotIn(("mf", 0), self.screens.borrowed)
        self.assertNotIn(("mf", 1), self.screens.borrowed)
        restored = {(name, display, row) for name, display, row, _ in self.rows}
        self.assertEqual(restored, {("mf", display, row) for display in (0, 1) for row in range(5)})
        self.assertIn(("mf", 1, 2, b"new label".ljust(32)), self.rows)

    def test_hold_expiry_restores_text(self):
        self.screens.show_spread("kb", self.pictures, 10.0, 4.0)
        self.rows.clear()
        for step in range(10):
            self.screens.advance(14.0 + step * 0.2)
        self.assertEqual(self.screens.borrowed, {})
        self.assertFalse(any(is_grid_row(row) for _, _, row, _ in self.rows))
        self.assertEqual(self.screens.grid_panels, set())



class WheelBarTests(unittest.TestCase):
    def width(self, amount):
        left, right = grid.wheel_bar(amount)
        return (right[3] - right[2]) if right != grid.EMPTY_METER else -(left[2] - left[3])

    def test_bars_never_fill_and_keep_growing(self):
        widths = [self.width(amount) for amount in (0.05, 1, 3, 10, 40)]
        self.assertEqual(widths, sorted(widths))
        self.assertLess(widths[-1], 100)
        self.assertEqual(self.width(1), 50)
        self.assertEqual(self.width(-3), -75)

    def test_a_typical_gain_grade_leaves_room(self):
        picture = grid.channel_rows("gain", [0.3, 0.25, 0.2])
        meters = [cell for cell in picture.cells.values() if cell[0] == "meter" and cell != grid.EMPTY_METER]
        self.assertTrue(all(cell[3] < 100 for cell in meters))

if __name__ == "__main__":
    unittest.main()

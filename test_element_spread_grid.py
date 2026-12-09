from decimal import Decimal
import unittest

from element_display import element_cell_report, mf_ruler_report
from element_idle import PanelScreens
from element_patterns import DISPLAY_ROUTE, is_grid_row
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

    def test_pictures_go_to_grid_panels_nearest_first(self):
        fields = ("lift_r", "lift_g", "lift_b")
        values = {"lift_r": D("0.05"), "lift_g": D(0), "lift_b": D(0)}
        # Grids go to the nearest grid panels; the text curve takes the next free screen.
        self.assertEqual(list(spread(DISPLAY_ROUTE, "kb", fields, values)), [("tk", 0), ("mf", 0), ("bt", 0)])
        # The Kb has never been seen in grid mode, so a Tk ball's grids skip it and its curve goes there.
        self.assertEqual(list(spread(DISPLAY_ROUTE, "tk", fields, values)), [("mf", 0), ("bt", 0), ("kb", 0)])

    def test_curve_follows_contrast_and_marks_the_pivot(self):
        lines, _ = grid.curve_lines(lambda x: (x - 0.5) * 1.6 + 0.5, "contrast", mark=0.5)
        self.assertTrue(lines[0].startswith(b"'CONTRAST") or lines[0][1:9] == b"CONTRAST")
        self.assertTrue(any(code & 0x80 for line in lines for code in line))
        # Shadows sit on the bottom row, highlights on the top row.
        self.assertIn(b"_", lines[4][:4])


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


if __name__ == "__main__":
    unittest.main()

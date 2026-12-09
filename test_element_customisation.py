"""Settings that customise the nearby readouts, screensaver signature and OFX pages."""

import json
import unittest

import element_spread_grid as grid
from element_ofx import BLEND_KNOB, knob_pages, parse_snapshot
from element_settings import Preferences, read_settings
from test_element_ofx import snapshot

LIFT = ("lift_r", "lift_g", "lift_b")
LIFT_VALUES = {"lift_r": 0.02, "lift_g": 0.0, "lift_b": -0.01}
ROUTE = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))


class ReadoutOptionTests(unittest.TestCase):
    def test_defaults_match_preferences_defaults(self):
        self.assertEqual(grid.ReadoutOptions.from_preferences(Preferences()), grid.DEFAULT_OPTIONS)

    def test_old_settings_files_keep_every_readout(self):
        preferences = read_settings({"panel_focus": True})
        self.assertEqual(grid.ReadoutOptions.from_preferences(preferences), grid.DEFAULT_OPTIONS)

    def test_scene_off_draws_nothing(self):
        options = grid.ReadoutOptions(scenes=frozenset(grid.SCENES) - {"wheels"})
        self.assertEqual(grid.views_for(LIFT, LIFT_VALUES, options), [])
        self.assertTrue(grid.views_for(("hue",), {"hue": 60}, options))

    def test_curves_and_balance_can_be_dropped(self):
        everything = grid.views_for(LIFT, LIFT_VALUES)
        self.assertEqual(len(everything), 3)
        only_numbers = grid.views_for(LIFT, LIFT_VALUES, grid.ReadoutOptions(curves=False, balance=False))
        self.assertEqual([view.title for view in only_numbers], ["lift RGB"])

    def test_numbers_only_reach(self):
        views = grid.views_for(("contrast",), {"contrast": 1.2, "pivot": 0.4}, grid.ReadoutOptions(reach="one"))
        self.assertEqual(len(views), 1)

    def test_styles_change_label_and_meter_attributes(self):
        options = grid.ReadoutOptions(labels="marker", meters="grey")
        picture = grid.views_for(("hue",), {"hue": 70}, options)[0]
        self.assertEqual(picture.cells[0][:2], ("text", grid.MARK))
        meters = [payload for payload in picture.cells.values()
                  if payload[0] == "meter" and payload != grid.EMPTY_METER]
        self.assertTrue(meters)
        self.assertTrue(all(payload[1] == grid.GREY for payload in meters))

    def test_hue_names_off(self):
        picture = grid.views_for(("hue",), {"hue": 70}, grid.ReadoutOptions(hue_names=False))[0]
        self.assertNotIn(b"< RED-MAG", [payload[2] for payload in picture.cells.values() if payload[0] == "text"])

    def test_sides_limit_placement(self):
        pictures = grid.views_for(("contrast",), {"contrast": 1.2, "pivot": 0.4})
        both = grid.place(ROUTE, "mf", pictures)
        self.assertEqual({name for name, _ in both}, {"bt", "tk"})
        right = grid.place(ROUTE, "mf", pictures, options=grid.ReadoutOptions(sides="right"))
        self.assertEqual({name for name, _ in right}, {"tk", "kb"})
        left = grid.place(ROUTE, "mf", pictures, options=grid.ReadoutOptions(sides="left"))
        self.assertEqual({name for name, _ in left}, {"bt"})

    def test_kb_can_be_skipped(self):
        pictures = grid.views_for(LIFT, LIFT_VALUES)
        placed = grid.place(ROUTE, "tk", pictures, options=grid.ReadoutOptions(kb=False))
        self.assertNotIn("kb", {name for name, _ in placed})


class SettingsRoundTripTests(unittest.TestCase):
    def test_new_settings_round_trip(self):
        changed = {"readout_hue": False, "readout_reach": "one", "readout_sides": "left", "readout_labels": "plain",
                   "readout_meters": "grey", "screensaver_signature": False, "ofx_curated": False,
                   "ofx_blend_last": False, "ofx_auto": True}
        preferences = read_settings(json.loads(json.dumps(changed)))
        for key, value in changed.items():
            self.assertEqual(getattr(preferences, key), value)

    def test_unknown_choice_falls_back(self):
        self.assertEqual(read_settings({"readout_sides": "up"}).readout_sides, "both")


class OfxPageOptionTests(unittest.TestCase):
    def test_blend_unpinned_fills_twelve_knobs(self):
        binding = parse_snapshot(snapshot("Glow"))
        pinned = knob_pages(binding)
        self.assertTrue(all(page.get(BLEND_KNOB, (None, ""))[1] == "Blend" for page in pinned))
        free = knob_pages(binding, pin_blend=False)
        self.assertTrue(any(BLEND_KNOB in page and page[BLEND_KNOB][1] != "Blend" for page in free)
                        or len(free) < len(pinned))

    def test_curated_off_uses_inspector_order(self):
        binding = parse_snapshot(snapshot("Glow"))
        curated = knob_pages(binding)[0]
        plain = knob_pages(binding, curated=False)[0]
        self.assertNotEqual([param.key for param, _ in curated.values()], [param.key for param, _ in plain.values()])


if __name__ == "__main__":
    unittest.main()

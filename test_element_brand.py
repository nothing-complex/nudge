import unittest
from dataclasses import replace
from unittest.mock import patch

from element_brand import (BRAND_SECONDS, HOLD_FRAMES, REVEAL_FRAMES, STYLE_CHOICES, BrandOptions, brand_frames,
                           clean, corner_label, layout)
from element_idle import PanelScreens
from element_logo import LIT, SPACE
from element_patterns import desk_route
from element_settings import Preferences, read_settings


def letters(cells):
    return {column for row in cells for column, code in enumerate(row) if code is not None}


class BrandLayoutTests(unittest.TestCase):
    def test_fill_uses_all_five_in_desk_order(self):
        for order in ("bt,mf,tk,kb", "kb,tk,mf,bt"):
            route = desk_route(order)
            for name in ("NUDGE", "A LONG STUDIO NAME", "X", "1234567890" * 3):
                cells = layout(route, BrandOptions(name, lettering="text", spread="fill"))
                pieces = ["".join(chr(c) for line in cells[s] for c in line if c) for s in route]
                self.assertTrue(all(pieces))
                self.assertEqual("".join(pieces), name.replace(" ", "") if name != "X" else "XXXXX")
            self.assertTrue(all(letters(lines) for lines in layout(route, BrandOptions("NUDGE", spread="fill")).values()))

    def test_custom_labels_stay_on_physical_screens_and_blank_stays_dark(self):
        settings = read_settings({"brand_spread": "custom", "brand_show": "both", "brand_mf_left": "Left",
                                  "brand_mf_left_tagline": "Below", "brand_mf_right": "Right",
                                  "brand_tk": "!" * 50, "brand_style": "inverted", "brand_lettering": "text"})
        self.assertEqual(settings.brand_tk, "!" * 32)
        options = BrandOptions.from_preferences(settings)
        self.assertTrue(options.at_startup and options.on_screensavers)
        route = desk_route("kb,mf,bt,tk")
        cells = layout(route, options)
        self.assertIn(ord("L"), cells["mf", 0][1])
        self.assertIn(ord("B"), cells["mf", 0][2])
        self.assertIn(ord("R"), cells["mf", 1][2])
        self.assertEqual(corner_label(options, b"NUDGE", ("mf", 1)), b"Right")
        for frame in brand_frames(route, options):
            self.assertTrue(all(not row.strip() for (name, _, _), row in frame.items() if name in ("bt", "kb")))
        empty = BrandOptions.from_preferences({"brand_spread": "custom", "brand_show": "both", "brand_text": "old"})
        self.assertFalse(empty.has_content or empty.at_startup or empty.on_screensavers)

    def test_name_flows_across_screens_in_desk_order(self):
        for order in ("bt,mf,tk,kb", "kb,tk,mf,bt"):
            surfaces = desk_route(order)
            cells = layout(surfaces, BrandOptions("NUDGE LAB", show="both"))
            used = [surface for surface in surfaces if letters(cells[surface])]
            self.assertEqual(len(used), 2)
            first, second = used
            # The first word lands on the screen that sits further left on this desk.
            self.assertLess(surfaces.index(first), surfaces.index(second))

    def test_too_long_for_big_letters_falls_back_to_text(self):
        surfaces = desk_route("bt,mf,tk,kb")
        cells = layout(surfaces, BrandOptions("THE VERY LONG STUDIO NAME GOES HERE", show="both"))
        codes = {code for surface in surfaces for row in cells[surface] for code in row if code is not None}
        self.assertNotIn(LIT, codes)
        self.assertIn(ord("A"), codes)

    def test_every_screen_repeats_the_name(self):
        surfaces = desk_route("bt,mf,tk,kb")
        cells = layout(surfaces, BrandOptions("HI", spread="every", show="both"))
        self.assertTrue(all(letters(cells[surface]) for surface in surfaces))

    def test_wide_letters_are_twice_as_wide(self):
        surfaces = desk_route("bt,mf,tk,kb")
        narrow = layout(surfaces, BrandOptions("HI", spread="every"))
        wide = layout(surfaces, BrandOptions("HI", spread="every", style="wide"))
        self.assertGreater(len(letters(wide[surfaces[0]])), len(letters(narrow[surfaces[0]])))

    def test_every_style_and_reveal_renders_full_rows(self):
        surfaces = desk_route("bt,mf,tk,kb")
        for style in STYLE_CHOICES:
            for reveal in ("decode", "type", "sweep", "none"):
                frames = brand_frames(surfaces, BrandOptions("LUKA K", "colour", "both", style=style, reveal=reveal))
                self.assertEqual(len(frames), REVEAL_FRAMES + HOLD_FRAMES)
                for frame in frames:
                    self.assertTrue(all(len(payload) == 32 for payload in frame.values()))

    def test_inverted_lights_the_background(self):
        surfaces = desk_route("bt,mf,tk,kb")
        last = brand_frames(surfaces, BrandOptions("HI", style="inverted", reveal="none"))[-1]
        self.assertIn(LIT, last["kb", 0, 0])
        solid = brand_frames(surfaces, BrandOptions("HI", reveal="none"))[-1]
        self.assertEqual(solid["kb", 0, 0], bytes([SPACE]) * 32)

    def test_clean_keeps_printable_ascii(self):
        self.assertEqual(clean("  Café\tGrade  "), "Caf Grade")
        self.assertEqual(len(clean("x" * 80)), 32)

    def test_corner_label(self):
        self.assertEqual(corner_label(BrandOptions("Luka", show="both"), b"NUDGE"), b"Luka")
        self.assertEqual(corner_label(BrandOptions("Luka", show="startup"), b"NUDGE"), b"NUDGE")


class BrandSettingsTests(unittest.TestCase):
    def test_settings_round_trip_and_reject_junk(self):
        preferences = read_settings({"brand_text": "Grade\x00 House", "brand_style": "shimmer", "brand_show": "nope"})
        self.assertEqual(preferences.brand_text, "Grade House")
        self.assertEqual(preferences.brand_style, "shimmer")
        self.assertEqual(preferences.brand_show, "off")
        self.assertEqual(read_settings({"brand_text": 12}).brand_text, "")


class BrandScreensTests(unittest.TestCase):
    def screens(self, **brand):
        rows = {}
        screens = PanelScreens(lambda name, display, row, payload, **_: rows.__setitem__((name, display, row), payload),
                               ("bt", "mf", "tk", "kb"))
        screens.apply_preferences(replace(Preferences(), **brand), 0.0)
        return screens, rows

    def test_startup_plays_name_after_logo(self):
        screens, rows = self.screens(brand_text="HI", brand_show="startup", brand_reveal="none")
        screens.waiting(0.0, play_intro=True)
        self.assertGreater(screens.intro_until, BRAND_SECONDS)
        screens.advance(6.0)  # past the NUDGE logo, inside the name
        self.assertTrue(any(LIT in payload for payload in rows.values()))

    def test_custom_startup_instead_of_logo_is_not_replayed_on_connection(self):
        screens, rows = self.screens(brand_text="HI", brand_show="startup", brand_startup="instead",
                                     brand_reveal="none")
        screens.waiting(2.0, play_intro=True)
        self.assertEqual(screens.started, 2.0 + BRAND_SECONDS)
        self.assertEqual(rows, screens.brand_rows(screens.brand, 0))
        end = screens.intro_until
        screens.advance(end)
        screens.connected(end + 1)
        screens.advance(end + 1)
        self.assertIsNone(screens.mode)
        self.assertEqual(rows, screens.waiting_rows)

    def test_preview_uses_draft_order_without_reordering_the_desk(self):
        screens, rows = self.screens()
        screens.waiting(0.0)
        order = screens.surfaces
        screens.preview_brand({"brand_spread": "fill", "brand_text": "ABCDE", "brand_lettering": "text",
                               "brand_reveal": "none", "desk_order": "kb,tk,mf,bt"}, 1.0)
        self.assertEqual(rows["kb", 0, 2].strip(), b"A")
        self.assertEqual(rows["mf", 1, 2].strip(), b"D")
        self.assertEqual(screens.surfaces, order)
        screens.advance(20.0)
        self.assertIsNone(screens.preview_surfaces)

    def test_preview_shows_then_hands_back(self):
        screens, rows = self.screens()
        screens.waiting(0.0)
        screens.preview_brand({"brand_text": "HI", "brand_reveal": "none"}, 1.0)
        screens.advance(2.0)
        self.assertTrue(any(LIT in payload for payload in rows.values()))
        screens.advance(20.0)
        self.assertEqual(rows["bt", 0, 0].strip(), b"Waiting for Resolve")

    def test_failed_preview_returns_to_live_controls_and_can_retry(self):
        screens, rows = self.screens()
        screens.waiting(0.0)
        screens.preview_brand({"brand_text": "TEST"}, 1.0)
        screens.display("kb", 0, 0, b"Contrast")
        with patch.object(screens, "brand_rows", side_effect=ValueError("test render failure")), \
                self.assertLogs("element_idle", level="ERROR"):
            screens.advance(1.1)
        self.assertIsNone(screens.preview)
        self.assertEqual(rows["kb", 0, 0], b"Contrast")
        screens.preview_brand({"brand_text": "OK", "brand_reveal": "none"}, 2.0)
        self.assertTrue(any(LIT in payload for payload in rows.values()))

    def test_screensaver_opens_with_name(self):
        screens, rows = self.screens(brand_text="HI", brand_show="screensavers", brand_reveal="none")
        screens.waiting(0.0)
        screens.advance(screens.idle_seconds + 1.0)
        self.assertEqual(screens.mode, "idle")
        screens.advance(screens.idle_seconds + 5.0)
        self.assertTrue(any(LIT in payload for payload in rows.values()))


if __name__ == "__main__":
    unittest.main()

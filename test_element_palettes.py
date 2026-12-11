import unittest
from unittest.mock import Mock

from element_palettes import (BLACK_OFFSET, HDR_PAGE, PaletteWatch, hdr_label, hdr_slots, palette_tool,
                              parse_palettes)


class PaletteHelpersTests(unittest.TestCase):
    def test_parse_and_labels(self):
        lit, sliders = parse_palettes({"palette:btnHdr": 1, "palette:btnCurves": 1, "palettes": 1,
                                       "hdrfield:sliderTint": 1, "hdrfield:sliderTemperature": 0})
        self.assertEqual(lit, {"btnHdr", "btnCurves"})
        self.assertEqual(sliders, ["sliderTemperature", "sliderTint"])
        self.assertEqual(hdr_label("hdr:sliderTemperature"), "Temp")
        self.assertEqual(hdr_label("hdr:sliderHighlightSpread"), "Highlight")
        self.assertEqual(palette_tool("btnQualifier"), "Qualifier")
        self.assertEqual(palette_tool("btnColorWheels"), "Primary A")
        self.assertIsNone(palette_tool("btnMotionEffects"))

    def test_black_offset_keeps_its_knob(self):
        slots = hdr_slots(["sliderTemp", "sliderBlackOffset", "sliderTint"], black_offset_knob=5)
        self.assertEqual(slots[5], BLACK_OFFSET)
        self.assertEqual(slots[0], "hdr:sliderTemp")
        self.assertEqual(slots[1], "hdr:sliderTint")
        self.assertNotIn("hdr:sliderBlackOffset", slots.values())

    def test_watch_looks_only_after_quiet_input_or_a_press(self):
        watch = PaletteWatch()
        self.assertFalse(watch.due(0.0, 100, 0.1))  # still moving
        self.assertTrue(watch.due(0.0, 100, 0.5))
        self.assertFalse(watch.due(1.0, 100, 2.0))  # nothing new
        watch.hint(1.0)
        self.assertTrue(watch.due(1.5, 100, 2.0))
        self.assertEqual(watch.changed({"btnHdr"}), {"btnHdr"})
        self.assertEqual(watch.changed({"btnHdr", "btnCurves"}), {"btnCurves"})


class HdrPageTests(unittest.TestCase):
    def setUp(self):
        from test_element_layout import ElementLayoutTests
        case = ElementLayoutTests("test_ofx_bank_requires_a_deliberate_button_and_one_supported_knob")
        case.setUp()
        case.primary()
        self.layout = case.layout
        self.layout.set_hdr_black_offset = Mock()
        self.layout.set_rgb_channel = Mock()
        self.layout.resolve_color_action = Mock()

    def test_hdr_page_routes_black_offset_and_sliders_then_kb_a_leaves(self):
        from element_layout import plain
        self.assertTrue(self.layout.enter_hdr_page(["sliderTemp", "sliderBlackOffset"]))
        self.assertEqual(self.layout.extra_bank, HDR_PAGE)
        self.assertIn("HDR Wheels", plain(self.layout.feedback("kb", 0, 0)))
        self.assertIn("Black Ofs", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.move("kb", 0, 2, 1.0)
        self.layout.move("kb", 1, 2, 1.1)
        self.assertEqual(self.layout.set_hdr_black_offset.call_args.args[0], 0)
        self.assertEqual(self.layout.set_rgb_channel.call_args.args[0], "hdr:sliderTemp")
        self.assertTrue(self.layout.leave_hdr_page())
        self.assertIsNone(self.layout.extra_bank)


if __name__ == "__main__":
    unittest.main()

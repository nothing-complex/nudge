import unittest
from decimal import Decimal
from unittest.mock import Mock

from element_assignments import OFX_STRENGTH
from element_ofx import knob_slots, leaves_bank, parse_snapshot, status_text


def snapshot(effect, rows, enabled=True):
    """rows: (group, label, value, visible). Mirrors --probe-ofx-params from Resolve Studio 21.0.4.5."""
    return {"effect": effect, "enabled": enabled, "token": 77, "input_tick": 1234, "params": [
        {"key": f"{group}/{label}" if group else label, "group": group, "label": label, "value": value,
         "visible": visible, "keyed": False} for group, label, value, visible in rows]}


VIGNETTE = snapshot("Vignette", [("Shape", "Size", "0.500", True), ("Shape", "Anamorphism", "1.780", True),
                                 ("Appearance", "Softness", "0.500", True), ("Global Blend", "Blend", "1.000", False)])
SHARPEN = snapshot("Sharpen", [("", "Sharpen Amount", "1.800", True),
                               ("Detail Levels", "Fine Detail Size", "0.050", True),
                               ("Detail Levels", "Fine Details", "1.000", True),
                               ("Detail Levels", "Medium Details", "1.000", True),
                               ("Detail Levels", "Large Details", "1.000", True),
                               ("Chroma", "Sharpen Chroma", "1.000", True), ("Global Blend", "Blend", "1.000", False)])
FILM_GRAIN = snapshot("Film Grain", [("", "Opacity", "0.500", True)] + [
    ("Grain Params", name, value, True) for name, value in (
        ("Texture", "0.704"), ("Grain Size", "0.660"), ("Grain Aspect Ratio", "1.000"), ("Grain Strength", "0.149"),
        ("Offset", "0.482"), ("Symmetry", "0.500"), ("Softness", "0.298"), ("Saturation", "0"))] + [
    ("Advanced", "Red", "1", False), ("Global Blend", "Blend", "1.000", False)])
GLOW = snapshot("Glow", [("", "Shine Threshold", "0.750", True), ("Shape And Spread", "Spread", "0.5", True),
                         ("Color and Composite", "Gain", "0.5", True), ("Secondary Glow", "Gain", "0.75", True),
                         ("Atmosphere", "Strength", "0.25", False), ("Global Blend", "Blend", "1", False)])


def labels(payload, configured=None):
    binding = parse_snapshot(payload)
    return {index: (param.key, label) for index, (param, label) in knob_slots(binding, configured).items()}


class EffectMapTest(unittest.TestCase):
    def test_vignette_puts_shape_on_the_top_row_and_blend_on_knob_twelve(self):
        self.assertEqual(labels(VIGNETTE), {0: ("Shape/Size", "Size"), 1: ("Appearance/Softness", "Softness"),
                                            2: ("Shape/Anamorphism", "Anamorph"), 11: ("Global Blend/Blend", "Blend")})

    def test_film_grain_and_sharpen_use_curated_rows(self):
        grain = labels(FILM_GRAIN)
        self.assertEqual([grain[i][1] for i in range(9)],
                         ["Opacity", "Strength", "Size", "Texture", "Softness", "Sat", "Aspect", "Offset", "Symmetry"])
        sharpen = labels(SHARPEN)
        self.assertEqual([sharpen[i][1] for i in range(6)], ["Amount", "Fine Size", "Chroma", "Fine", "Medium", "Large"])

    def test_unknown_effect_falls_back_to_visible_rows_with_group_keys(self):
        glow = labels(GLOW)
        self.assertEqual(glow[2], ("Color and Composite/Gain", "Gain"))
        self.assertEqual(glow[3], ("Secondary Glow/Gain", "Gain"))
        self.assertNotIn("Atmosphere/Strength", [key for key, _ in glow.values()])
        self.assertEqual(glow[11][0], "Global Blend/Blend")

    def test_gaussian_blur_keeps_the_saved_strength_knob(self):
        blur = snapshot("Gaussian Blur", [("", "Strength", "0.400", True), ("Global Blend", "Blend", "1", False)])
        moved = labels(blur, lambda index: OFX_STRENGTH if index == 4 else "off")
        self.assertEqual(moved[4], ("Strength", "Strength"))
        self.assertNotIn(0, moved)

    def test_snapshot_rejects_bad_tokens_and_skips_bad_values(self):
        self.assertIsNone(parse_snapshot({"effect": "Glow", "token": 0, "input_tick": 1}))
        self.assertIsNone(parse_snapshot({"effect": "", "token": 1, "input_tick": 1}))
        binding = parse_snapshot(snapshot("Glow", [("", "A", "nan", True), ("", "B", "x", True), ("", "C", "2", True)]))
        self.assertEqual([p.key for p in binding.params], ["C"])
        self.assertEqual(binding.params[0].value, Decimal("2"))

    def test_status_words_and_bank_exit(self):
        self.assertEqual(status_text("fx_param_hidden"), "Open group")
        self.assertEqual(status_text("fx_param_keyed"), "Keyframed")
        self.assertTrue(leaves_bank("fx_inspector_closed"))
        self.assertFalse(leaves_bank("fx_target_changed"))


class LayoutRoutingTest(unittest.TestCase):
    def setUp(self):
        from test_element_layout import ElementLayoutTests
        case = ElementLayoutTests("test_ofx_bank_requires_a_deliberate_button_and_one_supported_knob")
        case.setUp()
        case.primary()
        self.layout, self.host = case.layout, case.host
        self.layout.resolve_color_action = Mock()
        self.layout.arm_ofx = Mock()
        self.layout.set_ofx_strength = Mock()
        self.layout.set_ofx_param = Mock()

    def test_bound_effect_routes_every_mapped_knob_and_press_resets(self):
        from element_layout import plain
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.bind_ofx_slots("FX Vignette", {0: ("Shape/Size", "Size"), 11: ("Global Blend/Blend", "Blend")})
        self.assertIn("FX Vignette", plain(self.layout.feedback("kb", 0, 0)))
        self.assertIn("Blend", plain(self.layout.feedback("kb", 0, 4)))
        self.layout.move("kb", 0, 3, 1.2, captured_at=1.18)
        self.layout.move("kb", 5, 3, 1.3)
        self.layout.button("kb", 11, True, 1.4, True)
        calls = self.layout.set_ofx_param.call_args_list
        self.assertEqual([c.args[0] for c in calls], [0, 11])
        self.assertIsNone(calls[1].args[1])
        self.layout.set_ofx_strength.assert_not_called()
        self.assertEqual(self.host.events, [])

    def test_node_without_effect_drops_back_to_normal_grading(self):
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.leave_ofx("No FX on node", 1.1)
        self.assertIsNone(self.layout.extra_bank)
        self.assertEqual(self.layout.ofx_slots, {})


if __name__ == "__main__":
    unittest.main()

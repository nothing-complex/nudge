from decimal import Decimal
import unittest
from unittest.mock import Mock, call

from element_layout import BT_A, BT_AB, BT_B, BT_LAST_TOOL, KB_A, KB_B, ElementLayout, line, plain
from element_settings import Preferences
from element_workflow import MENU_B


class Host:
    def __init__(self):
        self.events = []

    def button(self, panel, index, pressed):
        self.events.append(("button", panel, index, pressed))
        return True

    def move_encoder(self, panel, index, delta):
        self.events.append(("move", panel, index, delta))
        return True


class ElementLayoutTests(unittest.TestCase):
    def setUp(self):
        self.host = Host()
        self.rows = {}
        self.layout = ElementLayout(self.host, self.display)

    def display(self, panel, display, row, value):
        self.rows[panel, display, row] = value

    def primary(self):
        self.layout.set_active(True, 0)
        self.layout.advance(0)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(0.1)
        self.layout.on_display("kb", 0, 0, line("Primary"))
        self.layout.on_display("kb", 0, 2, line("Contrast Pivot Lum Mix"))
        self.layout.on_display("kb", 0, 3, line("Saturation Hue Master Offset"))
        self.layout.on_display("bt", 0, 0, line("Primary"))
        self.layout.advance(0.2)
        self.assertTrue(self.layout.grade)
        self.host.events.clear()

    def report(self, panel, buttons, deltas=(), now=1, fresh=True):
        self.layout.input(panel, {"buttons": buttons, "deltas": deltas}, now, fresh)

    def test_grade_starts_with_native_primary_and_waits_for_feedback(self):
        self.layout.set_active(True, 0)
        self.layout.advance(0)
        self.report("mf", 0, (0, 0, 9), 0.05)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(0.1)
        self.layout.advance(0.2)
        self.report("mf", 0, (0, 0, 9), 0.2)
        self.assertFalse(self.layout.grade)
        self.assertEqual(self.host.events, [
            ("button", "bt", 12, True), ("button", "bt", 12, False),
            ("button", "bt", 1, True), ("button", "bt", 1, False),
        ])

    def test_frequent_knobs_and_offset_send_exact_native_controls(self):
        self.primary()
        self.assertIn("Contrast", plain(self.rows["kb", 0, 1]))
        self.report("kb", 1, (3, -2, 0))
        self.report("kb", 0)
        self.report("mf", 0, (0, 0, -3))
        self.report("tk", 0, (0, 0, -5))
        self.assertEqual(self.host.events[:5], [
            ("button", "kb", 3, True), ("move", "kb", 3, 3),
            ("move", "kb", 4, -2), ("button", "kb", 3, False),
            ("move", "kb", 8, -1.5),
        ])
        self.assertEqual(self.host.events[5], ("move", "tk", 2, -5))

    def test_hdr_knob_replaces_only_the_assigned_color_slot_and_shows_confirmed_value(self):
        self.primary()
        self.layout.set_hdr_black_offset = Mock()
        self.layout.apply_preferences(Preferences(assignments={
            "Color/kb/HDR shortcut/0": "hdr-black-offset",
        }))
        self.assertIn("Black Ofs", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.input("kb", {"buttons": 0, "deltas": (2, -3)}, 1.1, captured_at=1.05)
        self.report("kb", 1, now=1.2)
        self.report("kb", 0, now=1.3)
        self.assertEqual(self.layout.set_hdr_black_offset.call_args_list, [
            call(0, 2, 1.05), call(0, None, 1.2),
        ])
        self.assertEqual(self.host.events, [("move", "kb", 4, -3)])
        self.layout.show_hdr_feedback(0, Decimal("-0.013"), "", 1.4)
        self.assertIn("-0.013", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.advance(5.41)
        self.assertIn("Black Ofs", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.show_hdr_feedback(0, None, "Open HDR", 5.5)
        self.assertIn("Open HDR", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.set_active(False, 6)
        self.assertEqual(self.layout.hdr_feedback, {})
        self.report("kb", 1, (4,), now=6.1)
        self.assertEqual(self.layout.set_hdr_black_offset.call_count, 2)

    def test_assigned_hdr_button_opens_palette_without_forwarding_native_press(self):
        self.primary()
        self.layout.open_hdr_wheels = Mock()
        self.layout.apply_preferences(Preferences(assignments={
            "Color/bt/Tools/0": "hdr-wheels", "Color/bt/Keys/0": "hdr-wheels",
        }))
        for keys in (False, True):
            self.layout.tool_keys = keys
            self.assertIn("HDR Wheels", plain(self.layout.feedback("bt", 0, 1)))
            self.layout.input("bt", {"buttons": 1, "deltas": ()}, 1.1, captured_at=1.05)
            self.report("bt", 0, now=1.2)
        self.assertEqual(self.layout.open_hdr_wheels.call_args_list, [call(1.05), call(1.05)])
        self.assertEqual(self.host.events, [])
        self.layout.show_hdr_tool_notice("HDR Wheels open", 1.3)
        self.assertIn("HDR Wheels open", plain(self.layout.feedback("bt", 0, 0)))
        self.layout.advance(2.81)
        self.assertNotIn("HDR Wheels open", plain(self.layout.feedback("bt", 0, 0)))
        self.layout.set_active(False, 3)
        self.report("bt", 1, now=3.1)
        self.assertEqual(self.layout.open_hdr_wheels.call_count, 2)

    def test_mixed_rgb_bank_uses_native_saturation_and_verified_hdr_route(self):
        from element_settings import MotionResponse
        self.primary()
        self.layout.set_rgb_channel = Mock()
        self.layout.set_hdr_black_offset = Mock()
        self.layout.apply_preferences(Preferences(resolve_rgb=MotionResponse(.05), assignments={
            "Color/kb/RGB LGG/9": "a:2", "Color/kb/RGB LGG/10": "hdr-black-offset",
            "Color/kb/RGB LGG/11": "a:1"}))
        self.layout.extra_bank = "rgb-lgg"
        self.assertFalse(self.layout.enter_hdr_page([]))
        labels = plain(self.layout.feedback("kb", 0, 4))
        for label in ("Saturation", "Black Ofs", "Pivot"):
            self.assertIn(label, labels)
        self.layout.move("kb", 9, 1, 1)
        self.layout.readouts.update({"saturation": Decimal("51.22")}, 1.1)
        self.assertIn("51.22", plain(self.layout.feedback("kb", 0, 4)))
        self.layout.button("kb", 9, True, 1.2, True)
        self.assertEqual(self.host.events, [("move", "kb", 6, .05), ("button", "kb", 6, True),
                                           ("button", "kb", 6, False)])
        self.layout.move("kb", 10, 20, 2)
        self.layout.button("kb", 10, True, 2.1, True)
        self.assertEqual(self.layout.set_hdr_black_offset.call_args_list, [call(10, 1, 2), call(10, None, 2.1)])
        self.layout.set_rgb_channel.assert_not_called()

    def test_rgb_primary_b_waits_for_confirmed_bank_and_restores_rgb(self):
        self.primary()
        self.offset_mode()
        self.layout.apply_preferences(Preferences(assignments={"Color/kb/RGB LGG/11": "b:2"}))
        self.layout.extra_bank = "rgb-lgg"
        self.layout.move("kb", 11, 3, 1)
        self.layout.button("kb", 11, True, 1.05, True)
        self.layout.advance(1.1)
        self.assertEqual(self.host.events, [("button", "bt", 11, True), ("button", "bt", 11, False)])
        self.primary_adjustments()
        self.layout.advance(1.2)
        self.assertEqual(self.host.events[2:5], [
            ("move", "kb", 2, 3), ("button", "kb", 2, True), ("button", "kb", 2, False)])
        self.layout.advance(2)
        self.offset_mode()
        self.layout.advance(2.1)
        self.assertIsNone(self.layout.offset_hop)
        self.assertEqual(self.layout.extra_bank, "rgb-lgg")
        self.assertIn("Temperatur", plain(self.layout.feedback("kb", 0, 4)))

    def test_slow_rgb_drag_accumulates_and_clears_on_reversal_pause_and_reset(self):
        from element_settings import MotionResponse
        self.primary()
        self.layout.set_rgb_channel = Mock()
        self.layout.apply_preferences(Preferences(resolve_rgb=MotionResponse(.01)))
        self.layout.extra_bank = "rgb-lgg"
        for t, delta in [(1, 99), (1.1, -99), (3, -1), (3.4, -98)]:
            self.layout.move("kb", 0, delta, t)
        self.layout.set_rgb_channel.assert_not_called()
        self.layout.move("kb", 0, -1, 3.8)
        self.layout.move("kb", 0, 99, 4)
        self.layout.button("kb", 0, True, 4.1, True)
        self.layout.move("kb", 0, 1, 4.2)
        self.assertEqual(self.layout.set_rgb_channel.call_args_list,
                         [call("lift_r", 0, -1, 3.8), call("lift_r", 0, None, 4.1)])

    def test_windows_rgb_bank_routes_nine_controls_and_restores_primary(self):
        self.primary()
        self.layout.resolve_color_action = Mock()
        self.layout.set_rgb_channel = Mock()
        self.layout.open_bt_tool("rgb-lgg", 1, captured_at=0.98)
        self.layout.resolve_color_action.assert_called_once_with("primaries", 0.98)
        self.layout.pulses.clear()
        self.layout.next_pulse = 0
        self.host.events.clear()
        self.layout.move("kb", 5, 16, 1.1, captured_at=1.09)
        self.layout.button("kb", 8, True, 1.2, True)
        self.layout.move("kb", 9, 8, 1.3)
        self.assertEqual(self.layout.set_rgb_channel.call_args_list, [
            call("gamma_b", 5, 16, 1.09), call("gain_b", 8, None, 1.2),
        ])
        self.assertIn("G Gamma", plain(self.layout.feedback("kb", 0, 2)))
        self.assertEqual(self.host.events, [])
        self.layout.select_kb_page("Primary", 1.4)
        self.assertIsNone(self.layout.extra_bank)

    def test_ofx_bank_requires_a_deliberate_button_and_one_supported_knob(self):
        self.primary()
        self.layout.resolve_color_action = Mock()
        self.layout.arm_ofx = Mock()
        self.layout.set_ofx_strength = Mock()
        self.layout.open_bt_tool("ofx-knobs", 1, captured_at=0.98)
        self.layout.arm_ofx.assert_called_once_with(0.98)
        self.layout.move("kb", 0, 3, 1.2, captured_at=1.18)
        self.layout.move("kb", 1, 3, 1.3)
        self.layout.button("kb", 0, True, 1.4, True)
        self.assertEqual(self.layout.set_ofx_strength.call_args_list, [call(0, 3, 1.18)])
        self.assertIn("Strength", plain(self.layout.feedback("kb", 0, 1)))
        self.assertEqual(self.host.events, [])

    def test_ofx_knob_accumulates_fine_motion_and_discards_it_on_rearm(self):
        self.primary()
        self.layout.resolve_color_action = Mock()
        self.layout.arm_ofx = Mock()
        self.layout.set_ofx_strength = Mock()
        self.layout.motion_controls.move = Mock(return_value=0.4)
        self.layout.open_bt_tool("ofx-knobs", 1)
        for now in (1.01, 1.02):
            self.layout.move("kb", 0, 1, now)
        self.layout.set_ofx_strength.assert_not_called()
        self.layout.open_bt_tool("ofx-knobs", 1.03)
        for now in (1.04, 1.05, 1.06):
            self.layout.move("kb", 0, 1, now)
        self.layout.set_ofx_strength.assert_called_once_with(0, 1, 1.06)

    def test_tracker_action_opens_a_transport_bank_and_b_returns(self):
        self.primary()
        self.layout.resolve_color_action = Mock()
        self.layout.open_bt_tool("tracker", 1, captured_at=0.98)
        labels = plain(self.layout.feedback("bt", 0, 1))
        for label in ("Track Back", "Track Stop", "Track Fwd"):
            self.assertIn(label, labels)
        for index in range(3):
            self.layout.button("bt", index, True, 1.1 + index, True)
        self.assertEqual(self.layout.resolve_color_action.call_args_list, [
            call("tracker", 0.98), call("track-backward", 1.1),
            call("track-stop", 2.1), call("track-forward", 3.1),
        ])
        self.layout.button("bt", BT_B, True, 5, True)
        self.assertFalse(self.layout.tracker_keys)
        self.assertFalse(self.layout.tool_keys)

    def test_node_keys_fill_unused_slots_and_use_the_visible_mf_commands(self):
        self.primary()
        self.layout.tool_keys = True
        self.layout.on_display("bt", 0, 0, line("Node"))
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.on_display("mf", 0, 4, line("Next Node   Prev Node   Base Mem"))
        self.assertIn("Prev Node", plain(self.layout.feedback("bt", 0, 4)))
        self.layout.button("bt", 9, True, 1, True)
        self.layout.advance(1.05)
        self.assertEqual(self.host.events, [("button", "mf", 10, True), ("button", "mf", 10, False)])

    def test_mf_grading_shortcut_uses_current_native_label_and_never_resets_a_different_scope(self):
        self.primary()
        self.layout.apply_preferences(Preferences(assignments={
            "Color/mf/Shortcuts/0": "menu:18:11",
        }))
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.on_display("mf", 0, 1, line("Base Mem All"))
        self.report("mf", 1, now=1)
        self.layout.advance(1.1)
        self.assertEqual(self.host.events, [])
        self.layout.on_display("mf", 0, 2, line("            Base Mem"))
        self.layout.advance(1.3)
        self.assertEqual(self.host.events, [("button", "mf", 4, True), ("button", "mf", 4, False)])

    def test_windows_black_offset_collects_fractional_pointer_steps(self):
        self.primary()
        self.layout.set_hdr_black_offset = Mock()
        self.layout.motion_controls.move = Mock(side_effect=[0.4, 0.4, 0.4, -0.5, -0.5])
        for step in range(5):
            now = 1 + step * 0.05
            self.layout.hdr_input(0, 1, now, None)
        self.assertEqual(self.layout.set_hdr_black_offset.call_args_list, [
            call(0, 1, 1.1), call(0, -1, 1.2),
        ])

    def test_soft_clip_finds_the_native_key_and_waits_for_both_panels(self):
        self.primary()
        self.layout.apply_preferences(Preferences(assignments={
            "Color/bt/Tools/0": "high-clip", "Color/bt/Tools/1": "low-clip",
        }))
        self.layout.button("bt", 0, True, 1, True)
        self.layout.advance(1)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.on_display("bt", 0, 2, line("             Primary"))
        self.layout.advance(2.6)
        self.layout.on_display("bt", 0, 0, line("Master Menu B"))
        self.layout.on_display("bt", 0, 3, line("  H Clip               Blur"))
        self.layout.advance(2.8)
        self.layout.on_display("bt", 0, 0, line("H Clip"))
        self.layout.advance(3)
        self.layout.move("kb", 3, 0.5, 3)
        self.layout.button("kb", 3, True, 3, True)
        self.assertEqual(self.host.events, [
            ("button", "bt", index, state) for index in (12, 13, 6) for state in (True, False)
        ])
        self.layout.on_display("kb", 0, 0, line("High Clip"))
        self.layout.on_display("kb", 0, 2, line("             H Soft"))
        self.layout.on_display("bt", 0, 3, line("           Low Clip >"))
        self.layout.advance(3.1)
        self.layout.move("kb", 3, 0.5, 3.2)
        self.layout.button("kb", 3, True, 3.2, True)
        self.layout.button("kb", 3, False, 3.2, True)
        self.assertEqual(self.host.events[-3:], [
            ("move", "kb", 3, 0.5), ("button", "kb", 3, True), ("button", "kb", 3, False),
        ])
        self.assertEqual(self.layout.last_tool.label, "High Clip")
        self.layout.button("bt", 1, True, 3.3, True)
        self.layout.advance(3.3)
        self.assertEqual(self.host.events[-2:], [("button", "bt", 7, True), ("button", "bt", 7, False)])
        self.layout.on_display("kb", 0, 0, line("L Clip"))
        self.layout.on_display("bt", 0, 0, line("Low Clip"))
        self.layout.advance(3.5)
        self.assertEqual(self.layout.last_tool.label, "Low Clip")
        self.layout.on_display("kb", 0, 0, line("Primary"))
        self.layout.on_display("bt", 0, 0, line("Primary"))
        self.layout.open_bt_tool(str(BT_LAST_TOOL), 4)
        self.assertEqual(self.layout.tool.label, "Low Clip")

    def test_soft_clip_ignores_stale_and_duplicate_matches(self):
        self.primary()
        self.layout.on_display("bt", 0, 2, line("  H Clip"))
        self.layout.open_bt_tool("high-clip", 1)
        self.layout.advance(1)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(1.2)
        self.assertEqual(len(self.host.events), 2)
        self.layout.advance(2.6)
        self.layout.on_display("bt", 0, 0, line("Master Menu B"))
        self.layout.on_display("bt", 0, 1, line("  H Clip     High Clip"))
        self.layout.advance(2.8)
        self.layout.advance(4.2)
        self.assertEqual(self.host.events, [
            ("button", "bt", index, state) for index in (12, 13) for state in (True, False)
        ])
        self.assertEqual(self.layout.tool.label, "Primary A")
        self.assertIsNone(self.layout.clip_selection)

    def test_soft_clip_wait_is_cancelled_on_focus_loss(self):
        self.primary()
        self.layout.open_bt_tool("low-clip", 1)
        self.layout.advance(1)
        self.layout.set_active(False, 1.1)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.on_display("bt", 0, 1, line("  L Clip"))
        self.layout.advance(1.3)
        self.assertEqual(self.host.events, [("button", "bt", 12, True), ("button", "bt", 12, False)])
        self.assertIsNone(self.layout.clip_selection)

    def test_baselight_style_tk_color_uses_verified_primary_controls_and_resets(self):
        self.primary()
        self.layout.on_display("kb", 0, 4, line("R Offset   G Offset   B Offset"))
        self.layout.apply_preferences(Preferences(tk_layout="baselight"))
        self.assertIn("Contrast", plain(self.rows["tk", 0, 1]))
        self.report("tk", 0, (0, 0, 2, 0, 0, 3, 0, 1, 4))
        self.assertEqual(self.host.events, [
            ("move", "kb", 9, 0.15), ("move", "kb", 10, -0.075), ("move", "kb", 11, -0.075),
            ("move", "kb", 3, 2), ("move", "kb", 4, 3), ("move", "kb", 8, 2),
        ])
        self.host.events.clear()
        self.report("tk", (1 << 2) | (1 << 4) | (1 << 5) | (1 << 6))
        self.report("tk", 0)
        self.assertEqual(self.host.events, [
            ("button", "kb", index, state) for index in (3, 4, 9, 10, 11, 8) for state in (True, False)
        ])
        self.layout.on_display("kb", 0, 0, line("Curves"))
        self.host.events.clear()
        self.report("tk", 0, (0, 0, 2))
        self.assertEqual(self.host.events, [("move", "tk", 2, 2)])
        self.assertNotIn("Contrast", plain(self.rows["tk", 0, 1]))

    def test_tk_a_switches_the_baselight_style_color_wheels_in_place(self):
        self.primary()
        self.layout.apply_preferences(Preferences(tk_layout="baselight"))
        self.report("tk", 1, now=1)
        self.report("tk", 0, (0, 0, 4), now=1.1)
        self.assertIn("A Baselight-style", plain(self.rows["tk", 0, 3]))
        self.assertEqual(self.host.events, [("move", "tk", 2, 4)])
        self.report("tk", 1, now=1.2)
        self.report("tk", 0, (0, 0, 5), now=1.3)
        self.assertIn("Contrast", plain(self.rows["tk", 0, 1]))
        self.assertEqual(self.host.events[-1], ("move", "kb", 3, 5))

    def test_mixed_kb_knobs_wait_for_the_destination_and_restore_the_visible_bank(self):
        self.primary()
        self.offset_mode()
        self.layout.apply_preferences(Preferences(assignments={"Color/kb/Primary A/4": "b:2"}))
        self.layout.move("kb", 4, 3, 1)
        self.layout.button("kb", 4, True, 1.05, True)
        self.layout.move("kb", 0, 2, 1.06)
        self.assertIn("Temperatur", plain(self.rows["kb", 0, 2]))
        self.layout.advance(1.1)
        self.assertEqual(self.host.events, [("button", "bt", 11, True), ("button", "bt", 11, False)])
        self.primary_adjustments()
        self.layout.advance(1.2)
        self.assertIn("Primary A", plain(self.rows["kb", 0, 0]))
        self.assertEqual(self.host.events[2:], [
            ("move", "kb", 2, 3), ("button", "kb", 2, True), ("button", "kb", 2, False),
            ("button", "bt", 8, True), ("button", "bt", 8, False),
        ])
        self.offset_mode()
        self.layout.advance(1.3)
        self.assertEqual(self.host.events[-1], ("move", "kb", 3, 2))
        self.assertIsNone(self.layout.offset_hop)

    def test_mixed_kb_input_expires_if_resolve_never_confirms_the_other_primary_bank(self):
        self.primary()
        self.primary_adjustments()
        self.layout.advance(0.5)
        self.layout.apply_preferences(Preferences(assignments={"Color/kb/Primary B/9": "a:0"}))
        self.layout.move("kb", 9, 6, 1)
        self.layout.advance(2.6)
        self.offset_mode()
        self.layout.advance(2.7)
        self.assertEqual(self.host.events, [("button", "bt", 8, True), ("button", "bt", 8, False)])
        self.assertIsNone(self.layout.offset_hop)

    def test_mixed_kb_borrow_does_not_send_the_tk_preset_ring_as_lift(self):
        self.primary()
        self.offset_mode()
        self.layout.apply_preferences(Preferences(tk_layout="baselight", assignments={
            "Color/kb/Primary A/4": "b:2",
        }))
        self.layout.move("kb", 4, 3, 1)
        self.primary_adjustments()
        self.layout.advance(1.1)
        self.assertIn("Contrast", plain(self.rows["tk", 0, 1]))
        self.report("tk", 0, (0, 0, 6), now=1.15)
        self.assertNotIn(("move", "tk", 2, 6), self.host.events)

    def test_baselight_style_tk_edit_reframes_preserving_left_ring_and_default(self):
        self.layout.set_page("edit", 0.5)
        self.layout.set_active(True, 0.6)
        self.layout.reframe_edit = Mock(return_value=None)
        self.layout.jump_edit = Mock()
        self.layout.apply_preferences(Preferences(tk_layout="baselight"))
        self.assertIn("Rotation", plain(self.rows["tk", 0, 1]))
        self.report("tk", 0, (0, 0, 4, 1, 2, 3, 4, 5, 6))
        self.layout.jump_edit.assert_called_once_with("cuts", 4, 1)
        self.assertEqual(self.layout.reframe_edit.call_args_list,
                         [call(index, ticks, 1) for index, ticks in zip((12, 13, 3, 1, 2, 0), range(1, 7))])
        self.layout.show_reframe_feedback(12, "0.12", None, 1.1)
        self.assertIn("0.12", plain(self.rows["tk", 0, 2]))
        self.layout.advance(5.2)
        self.assertIn("Yaw", plain(self.rows["tk", 0, 2]))
        self.layout.reframe_edit.reset_mock()
        self.report("tk", (1 << 3) | (1 << 5))
        self.assertEqual(self.layout.reframe_edit.call_args_list, [call(i, None, 1) for i in (12, 13, 1, 2)])
        self.layout.apply_preferences(Preferences())
        self.assertIn("Markers", plain(self.rows["tk", 0, 1]))
        self.report("tk", 0, (0, 0, 0, 0, 0, 1))
        self.layout.jump_edit.assert_called_with("markers", 1, 1)

    def test_tray_preferences_apply_to_the_current_color_layout(self):
        self.primary()
        self.layout.on_display("kb", 0, 4, line("R Offset   G Offset   B Offset"))
        self.layout.apply_preferences(Preferences(mf_color_offset=True, offset_speed=0.25))
        self.assertIn(b"Ball: Color Offset", self.rows["mf", 1, 2])
        self.report("mf", 0, (0, 0, 8))
        self.assertIn(("move", "kb", 8, 2), self.host.events)
        self.layout.apply_preferences(Preferences())
        self.assertEqual(self.rows["mf", 1, 2].strip(), b"RGB ball: enable in Settings")

    def test_mf_native_ring_on_both_pages_keeps_its_physical_encoder_and_reset(self):
        self.primary()
        self.layout.apply_preferences(Preferences(assignments={
            "Color/mf/Offset/2": "native", "Edit/mf/Ring/2": "native",
        }))
        for page in ("color", "edit"):
            self.layout.set_page(page, 0.5)
            self.layout.set_active(True, 0.6)
            self.host.events.clear()
            self.report("mf", 1 << 20, (0, 0, 18))
            self.report("mf", 0, (0, 0, 0))
            self.assertEqual(self.host.events, [
                ("button", "mf", 20, True), ("move", "mf", 2, 18), ("button", "mf", 20, False),
            ])

    def test_mf_transport_forwards_reverse_stop_and_forward_on_both_pages(self):
        self.primary()
        for page in ("color", "edit"):
            self.layout.set_page(page, 0.5)
            self.layout.set_active(True, 0.6)
            self.host.events.clear()
            for index in (15, 13, 14):
                self.report("mf", 1 << index)
                self.report("mf", 0)
            self.assertEqual(self.host.events, [
                ("button", "mf", index, pressed) for index in (15, 13, 14) for pressed in (True, False)
            ])

    def test_mf_transport_uses_one_shortcut_and_cancels_pending_jog(self):
        self.primary()
        self.layout.set_page("edit", 0.5)
        self.layout.set_active(True, 0.6)
        self.layout.playback_key = Mock(return_value=True)
        self.layout.cancel_jog = Mock()
        self.layout.jog_edit = Mock()
        for index in (13, 14, 15):
            self.report("mf", 1 << index, (0, 0, 29))
            self.report("mf", 0)
        self.assertEqual(self.layout.playback_key.call_args_list, [call(ord("J")), call(ord("K")), call(ord("L"))])
        self.assertEqual(self.layout.cancel_jog.call_count, 3)
        self.layout.jog_edit.assert_not_called()
        self.assertEqual(self.host.events, [])

        self.layout.apply_preferences(Preferences(mf_playback_shortcuts=False))
        self.report("mf", 1 << 14)
        self.report("mf", 0)
        self.assertEqual(self.layout.playback_key.call_count, 3)
        self.assertEqual(self.host.events[-2:], [("button", "mf", 14, True), ("button", "mf", 14, False)])

        self.layout.apply_preferences(Preferences())
        self.layout.playback_key.return_value = False
        self.report("mf", 1 << 13)
        self.report("mf", 0)
        self.assertEqual(self.host.events[-2:], [("button", "mf", 13, True), ("button", "mf", 13, False)])

    def test_mf_global_warp_override_replaces_the_bank_label(self):
        self.layout.show_warp_buttons = True
        self.layout.apply_preferences(Preferences(assignments={"Global/mf/Warp shortcut/11": "warp"}))
        for label in ("Nodes & Stills", "Shortcuts"):
            row = self.layout.assigned_labels(line("                         Base Mem"), "Color", "mf", label, 4)
            self.assertIn("Warp", plain(row))
            self.assertNotIn("Base Mem", plain(row))

    def test_tk_a_warp_shortcut_replaces_the_a_legend_on_color_and_edit(self):
        self.primary()
        self.layout.show_warp_buttons = True
        self.layout.apply_preferences(Preferences(assignments={"Global/tk/Warp shortcut/0": "warp"}))
        color = plain(self.layout.feedback("tk", 0, 3))
        self.assertTrue(color.startswith("A Warp"), color)
        self.assertTrue(color.rstrip().endswith("B Bypass"), color)
        self.assertNotIn("Alternate", color)
        native = line("Resolve Tk legend")
        self.assertIn("A Warp", plain(self.layout.tk_a_legend(native)))
        self.layout.set_page("edit", 1)
        edit = plain(self.layout.feedback("tk", 0, 4))
        self.assertTrue(edit.startswith("A Warp"), edit)
        self.assertTrue(edit.rstrip().endswith("B Marker Color"), edit)

    def test_tk_a_legend_is_unchanged_without_a_warp_shortcut_or_tray(self):
        self.primary()
        self.assertIn("A Alternate", plain(self.layout.feedback("tk", 0, 3)))
        self.layout.apply_preferences(Preferences(assignments={"Global/tk/Warp shortcut/0": "warp"}))
        self.assertIn("A Alternate", plain(self.layout.feedback("tk", 0, 3)))

    def test_numeric_knob_labels_expire_independently_from_the_last_turn(self):
        self.primary()
        key = "kb", 0, 1
        original = self.rows[key]
        amounts = {"contrast": Decimal("1.031"), "pivot": Decimal("0.445")}
        self.report("kb", 0, (3, 2), now=1)
        self.layout.readouts.update(amounts, 1.04)
        self.assertEqual(self.rows[key], original)
        self.assertEqual(self.layout.readouts.pending(1.09), ["contrast", "pivot"])
        self.layout.readouts.update(amounts, 1.09)
        self.assertIn("1.031", plain(self.rows[key]))
        self.assertIn("0.445", plain(self.rows[key]))
        self.assertEqual(self.rows[key][22:], original[22:])
        self.report("kb", 0, (3,), now=3)
        self.layout.readouts.update({"contrast": Decimal("1.047")}, 3.09)
        self.assertFalse(self.layout.readouts.pending(3.2))
        self.layout.readouts.update({"contrast": Decimal("1.500")}, 3.5)
        self.layout.advance(5)
        self.assertIn("1.047", plain(self.rows[key]))
        self.assertEqual(self.rows[key][11:], original[11:])
        self.layout.advance(7)
        self.assertEqual(self.rows[key], original)

    def test_rgb_trackball_and_offset_show_confirmed_channels_then_restore(self):
        self.primary()
        self.layout.on_display("tk", 0, 2, line("         DaVinci Resolve"))
        self.report("tk", 0, (5, 3), now=1)
        self.report("mf", 0, (0, 0, 5), now=1)
        self.report("kb", 0, (0, 0, 0, 0, 0, 5), now=1)
        values = {f"{group}_{channel}": Decimal(value) for group, amounts in
                  (("lift", ("0.02", "-0.03", "0.01")), ("offset", ("25.00", "25.15", "25.20")))
                  for channel, value in zip("rgb", amounts)}
        self.layout.readouts.update(values, 1.1)
        self.assertIn("G -0.03", plain(self.rows["tk", 0, 3]))
        self.assertIn("Gamma", plain(self.rows["tk", 0, 1]))
        self.assertIn(b"25.00 25.15 25.20", self.rows["mf", 1, 4])
        self.assertIn("G 25.15", plain(self.rows["kb", 0, 0]))
        self.assertIn("RGB", plain(self.rows["kb", 0, 2]))
        self.layout.advance(5)
        self.assertIn(b"DaVinci Resolve", self.rows["tk", 0, 2])
        self.assertIn(b"Ring: Offset", self.rows["mf", 1, 4])
        self.assertEqual(plain(self.rows["kb", 0, 0]).strip(), "Primary A")

    def test_labels_only_keeps_labels_and_asks_resolve_for_nothing(self):
        self.layout.apply_preferences(Preferences(labels_only=True))
        self.primary()
        key = "kb", 0, 1
        original = self.rows[key]
        self.report("kb", 0, (3, 2), now=1)
        self.assertEqual(self.layout.readouts.pending(1.09), [])
        self.layout.readouts.update({"contrast": Decimal("1.031"), "pivot": Decimal("0.445")}, 1.09)
        self.assertEqual(self.rows[key], original)
        self.layout.show_hdr_feedback(0, Decimal("-0.013"), "", 1.4)
        self.assertNotIn("-0.013", plain(self.layout.feedback("kb", 0, 1)))
        self.layout.apply_preferences(Preferences())
        self.report("kb", 0, (3,), now=3)
        self.assertEqual(self.layout.readouts.pending(3.09), ["contrast"])

    def test_new_bank_invalidates_retained_and_inflight_values(self):
        self.primary()
        self.report("kb", 0, (3,), now=1)
        self.layout.readouts.update({"contrast": Decimal("1.020")}, 1.1)
        epoch = self.layout.feedback_epoch
        self.primary_adjustments()
        self.layout.advance(1.3)
        self.assertGreater(self.layout.feedback_epoch, epoch)
        self.assertFalse(self.layout.readouts.pending(1.4))
        self.assertFalse(self.layout.readouts.visible("kb", 1))
        self.report("kb", 0, (0, 3), now=1.5)
        self.layout.readouts.update({"color_boost": Decimal("2.00")}, 1.6)
        self.assertIn("2.00", plain(self.rows["kb", 0, 1]))
        self.assertIn("Highlights", plain(self.rows["kb", 0, 1]))
        self.layout.set_active(False, 1.7)
        self.assertFalse(self.layout.readouts.visible("kb", 1))

    def test_focus_and_expiry_release_held_buttons_without_replay(self):
        self.primary()
        self.report("tk", 1)
        self.report("mf", 0, (0, 0, 5), fresh=False)
        self.layout.set_active(False, 1.2)
        self.report("tk", 1)
        self.layout.set_active(True, 1.3)
        self.report("tk", 1)
        self.assertEqual(self.host.events, [("button", "tk", 0, True), ("button", "tk", 0, False)])

    def test_mf_ring_reset_and_fine_use_the_native_offset_destination(self):
        self.primary()
        self.report("kb", 1 << 12)
        self.report("mf", 1 << 20, (0, 0, 4))
        self.report("mf", 0)
        self.report("kb", 0)
        self.assertEqual(self.host.events, [
            ("button", "kb", 8, True), ("button", "kb", 8, False), ("move", "kb", 8, 0.2),
        ])

    def primary_adjustments(self):
        self.layout.on_display("kb", 0, 0, line("Primary Adj"))
        self.layout.on_display("bt", 0, 0, line("Primary Adj"))
        self.layout.on_display("bt", 0, 3, line("                       Primary >"))

    def offset_mode(self):
        self.layout.on_display("kb", 0, 0, line("Primary"))
        self.layout.on_display("kb", 0, 3, line("Saturation    Hue  Master Offset"))
        self.layout.on_display("bt", 0, 0, line("Primary"))
        self.layout.on_display("bt", 0, 4, line("Primary Adj >".rjust(32)))

    def test_mf_ring_uses_log_offset_and_never_jogs_in_unsupported_tools(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("Log"))
        self.layout.on_display("kb", 0, 2, line("Master Offset"))
        self.layout.advance(0.4)
        self.assertTrue(self.layout.offset_available)
        self.report("mf", 0, (0, 0, 7))
        self.report("mf", 1 << 20)
        self.layout.on_display("kb", 0, 0, line("Curves"))
        self.layout.advance(1.1)
        self.assertFalse(self.layout.offset_available)
        self.report("mf", 0, (0, 0, 9), now=1.2)
        self.assertEqual(self.host.events, [
            ("move", "kb", 3, 3.5), ("button", "kb", 3, True), ("button", "kb", 3, False),
        ])

    def test_mf_ball_is_opt_in_and_uses_only_confirmed_rgb_controls(self):
        self.primary()
        self.layout.on_display("kb", 0, 4, line("R Offset   G Offset   B Offset"))
        self.report("mf", 0, (20, -10, 0))
        self.assertEqual(self.host.events, [])
        self.layout.mf_color_offset = True
        self.report("mf", 0, (20, -10, 0), now=1.1)
        moves = self.host.events.copy()
        self.assertEqual([event[:3] for event in moves], [("move", "kb", index) for index in (9, 10, 11)])
        red, green, blue = (event[3] for event in moves)
        self.assertGreater(red, 0)
        self.assertGreater(blue, 0)
        self.assertAlmostEqual(red + green + blue, 0)
        self.layout.advance(1.2)
        self.layout.readouts.update(dict(offset_r=Decimal("25.10"), offset_g=Decimal("24.80"),
                                         offset_b=Decimal("25.10")), 1.2)
        self.assertIn(b"25.10 24.80 25.10", self.rows["mf", 1, 4])
        self.layout.on_display("kb", 0, 4, line("R Offset G Offset"))
        self.report("mf", 0, (20, -10, 0), now=1.3)
        self.assertEqual(self.host.events, moves)

    def test_mf_ball_routes_through_primary_b_without_moving_the_master_ring(self):
        self.layout.mf_color_offset = True
        self.primary()
        self.primary_adjustments()
        self.layout.advance(0.4)
        self.report("mf", 0, (16, 0, 0), now=1.0)
        self.assertEqual(self.host.events, [("button", "bt", 8, True), ("button", "bt", 8, False)])
        self.offset_mode()
        self.layout.on_display("kb", 0, 4, line("R Offset  G Offset  B Offset"))
        self.layout.advance(1.1)
        self.assertEqual([event[:3] for event in self.host.events[2:]], [("move", "kb", 10), ("move", "kb", 11)])
        self.layout.advance(1.5)
        self.assertEqual(self.host.events[-2:], [("button", "bt", 11, True), ("button", "bt", 11, False)])

    def test_kb_usb_loss_releases_buttons_and_waits_for_new_offset_labels(self):
        self.primary()
        self.report("kb", 1, now=1)
        self.layout.module_connection_changed("kb", False, 1.1)
        self.assertEqual(self.host.events, [("button", "kb", 3, True), ("button", "kb", 3, False)])
        self.report("mf", 0, (0, 0, 8), now=1.2)
        self.report("tk", 0, (0, 0, 8), now=1.2)
        self.assertEqual(self.host.events[2:], [("move", "tk", 2, 8)])
        self.layout.module_connection_changed("kb", True, 1.3)
        self.report("mf", 0, (0, 0, 8), now=1.4)
        self.assertEqual(len(self.host.events), 3)
        self.offset_mode()
        self.report("mf", 0, (0, 0, 8), now=1.5)
        self.assertEqual(self.host.events[-1], ("move", "kb", 8, 4.0))

    def test_interrupted_offset_hop_recovers_only_after_both_modules_return(self):
        self.primary()
        self.primary_adjustments()
        self.layout.advance(0.4)
        self.report("mf", 0, (0, 0, 8), now=1.0)
        self.layout.module_connection_changed("bt", False, 1.1)
        self.layout.module_connection_changed("kb", False, 1.2)
        self.layout.module_connection_changed("bt", True, 1.3)
        self.layout.advance(1.4)
        self.assertEqual(self.host.events, [("button", "bt", 8, True), ("button", "bt", 8, False)])
        self.layout.module_connection_changed("kb", True, 1.5)
        self.layout.advance(1.5)
        self.assertEqual(self.host.events[-2:], [("button", "bt", 12, True), ("button", "bt", 12, False)])
        self.assertFalse(any(event[0] == "move" for event in self.host.events))

    def test_finer_defaults_are_specific_to_the_native_knob_bank(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("PowerWindow"))
        self.layout.advance(0.3)
        self.layout.move("kb", 3, 9, 1.0)
        self.layout.move("kb", 0, 9, 1.0)
        self.layout.on_display("kb", 0, 0, line("HSL Qualifier"))
        self.layout.move("kb", 1, 9, 1.0)
        self.layout.move("kb", 0, 9, 1.0)
        self.layout.on_display("kb", 0, 0, line("Log"))
        self.layout.move("kb", 11, 9, 1.0)
        self.assertEqual(self.host.events, [
            ("move", "kb", 3, 4.5), ("move", "kb", 0, 9.0),
            ("move", "kb", 1, 4.5), ("move", "kb", 0, 9.0), ("move", "kb", 11, 9.0),
        ])

    def test_wipe_collects_small_turns_and_discards_remainders_on_bank_change(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("Gallery/Wipe Position"))
        self.layout.advance(0.3)
        for _ in range(19):
            self.layout.move("kb", 11, 1, 1.0)
        self.assertEqual(self.host.events, [])
        self.layout.move("kb", 11, 1, 1.0)
        self.assertEqual(self.host.events, [("move", "kb", 11, 8.0)])
        self.layout.move("kb", 11, 19, 1.05)
        self.layout.on_display("kb", 0, 0, line("Log"))
        self.layout.on_display("kb", 0, 0, line("Gallery/Wipe Position"))
        self.layout.move("kb", 11, 1, 1.06)
        self.assertEqual(len(self.host.events), 1)

    def test_wipe_paces_a_fast_report_and_reverses_without_replaying_it(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("Gallery/Wipe Position"))
        self.layout.advance(0.3)
        self.layout.move("kb", 11, 60, 1.0)
        self.layout.advance(1.01)
        self.assertEqual(self.host.events, [("move", "kb", 11, 8.0)])
        self.layout.move("kb", 11, -21, 1.02)
        self.layout.advance(1.03)
        self.layout.advance(1.11)
        self.assertEqual(self.host.events, [("move", "kb", 11, 8.0), ("move", "kb", 11, -8.0)])

    def test_wipe_discards_a_stalled_burst(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("Gallery/Wipe Position"))
        self.layout.advance(0.3)
        self.layout.move("kb", 11, 60, 1.0)
        self.layout.advance(2.0)
        self.layout.move("kb", 11, 1, 2.1)
        self.assertEqual(self.host.events, [("move", "kb", 11, 8.0)])

    def test_stock_layout_preserves_original_wipe_speed(self):
        self.layout = ElementLayout(self.host, self.display, stock=True)
        self.layout.set_active(True, 0)
        self.layout.on_display("kb", 0, 0, line("Gallery/Wipe Position"))
        self.layout.move("kb", 11, 7, 1.0)
        self.assertEqual(self.host.events, [("move", "kb", 11, 7)])

    def test_mf_ring_borrows_and_restores_primary_without_relabeling_kb(self):
        self.primary()
        self.primary_adjustments()
        self.layout.advance(0.4)
        header = self.rows["kb", 0, 0]
        self.assertTrue(self.layout.offset_available)
        self.report("mf", 0, (0, 0, 6), now=1)
        self.report("mf", 0, (0, 0, -2), now=1.1)
        self.layout.advance(1.15)
        self.assertEqual(self.host.events, [("button", "bt", 8, True), ("button", "bt", 8, False)])

        self.offset_mode()
        self.layout.advance(1.2)
        self.assertEqual(self.rows["kb", 0, 0], header)
        self.assertEqual(self.host.events[-2:], [("move", "kb", 8, 3), ("move", "kb", 8, -1)])
        self.layout.advance(1.6)
        self.assertEqual(self.host.events[-2:], [("button", "bt", 11, True), ("button", "bt", 11, False)])
        self.primary_adjustments()
        self.layout.advance(1.7)
        self.report("kb", 0, (2,), now=1.8)
        self.assertEqual(self.host.events[-1], ("move", "kb", 0, 2))

    def test_temporary_primary_drops_pending_movement_on_focus_loss(self):
        self.primary()
        self.primary_adjustments()
        self.layout.advance(0.4)
        self.report("mf", 0, (0, 0, 10))
        self.layout.set_active(False, 1.1)
        self.offset_mode()
        self.layout.set_active(True, 1.2)
        self.layout.advance(1.2)
        self.assertEqual(self.host.events, [
            ("button", "bt", 8, True), ("button", "bt", 8, False),
            ("button", "bt", 11, True), ("button", "bt", 11, False),
        ])

    def test_tools_have_direct_shortcuts_and_b_toggles_native_keys(self):
        self.layout.toggle_screensaver = lambda _: self.fail("A single tap toggled the screensaver")
        self.primary()
        self.report("bt", 1 << 2, now=1)
        self.layout.advance(1)
        self.layout.on_display("bt", 0, 0, line("Master Menu B"))
        self.layout.advance(1.1)
        self.report("bt", 0, now=1.2)
        self.report("bt", 1 << 13, now=1.3)
        self.report("bt", 1, now=1.4)
        self.report("bt", 0, now=1.5)
        self.assertEqual(self.host.events, [
            ("button", "bt", 13, True), ("button", "bt", 13, False),
            ("button", "bt", 2, True), ("button", "bt", 2, False),
            ("button", "bt", 0, True), ("button", "bt", 0, False),
        ])
        self.assertIn(b"B Tools", self.rows["bt", 0, 0])

    def test_last_tool_returns_from_both_primary_pages(self):
        self.primary()
        self.assertEqual(plain(self.rows["bt", 0, 2][22:]).strip(), "Last Tool")
        self.report("bt", 1 << BT_LAST_TOOL, now=0.5)
        self.report("bt", 0, now=0.6)
        self.assertEqual(self.host.events, [])

        self.report("bt", 1 << 2, now=1)
        self.report("bt", 0, now=1.02)
        self.layout.advance(1.03)
        self.layout.on_display("bt", 0, 0, line("Master Menu B"))
        self.layout.advance(1.2)
        self.layout.on_display("kb", 0, 0, line("PowerWindow"))
        self.layout.on_display("bt", 0, 0, line("PowerWindow"))
        self.layout.advance(1.4)

        for now, kb_button, title, native_key in (
            (2, KB_A, "Primary", 1),
            (3, KB_B, "Primary Adj", 7),
        ):
            with self.subTest(title=title):
                self.host.events.clear()
                self.report("kb", 1 << kb_button, now=now)
                self.report("kb", 0, now=now + 0.05)
                self.layout.advance(now + 0.05)
                self.layout.on_display("bt", 0, 0, line("Master Menu A"))
                self.layout.advance(now + 0.2)
                self.layout.on_display("kb", 0, 0, line(title))
                self.layout.on_display("bt", 0, 0, line(title))
                self.layout.advance(now + 0.4)
                self.assertEqual(self.host.events[-2:],
                                 [("button", "bt", native_key, True),
                                  ("button", "bt", native_key, False)])

                self.host.events.clear()
                self.report("bt", 1 << BT_LAST_TOOL, now=now + 0.5)
                self.report("bt", 0, now=now + 0.55)
                self.layout.advance(now + 0.55)
                self.layout.advance(now + 0.65)
                self.assertEqual(self.host.events,
                                 [("button", "bt", 13, True), ("button", "bt", 13, False)])
                self.layout.on_display("bt", 0, 0, line("Master Menu B"))
                self.layout.advance(now + 0.7)
                self.assertEqual(self.host.events[-2:],
                                 [("button", "bt", 2, True), ("button", "bt", 2, False)])
                self.layout.on_display("kb", 0, 0, line("PowerWindow"))
                self.layout.on_display("bt", 0, 0, line("PowerWindow"))
                self.layout.advance(now + 0.9)

    def test_last_tool_keeps_confirmed_node_when_new_tool_title_is_uncorroborated(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line(""))
        self.layout.on_display("bt", 0, 0, line("Node"))
        self.layout.advance(0.5)

        self.layout.on_display("bt", 0, 0, line("Curves"))
        self.layout.advance(0.6)
        self.primary_adjustments()
        self.layout.advance(0.7)
        self.report("bt", 1 << BT_LAST_TOOL, now=1)
        self.report("bt", 0, now=1.05)
        self.layout.advance(1.05)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(1.2)
        self.assertEqual(self.host.events, [
            ("button", "bt", 12, True), ("button", "bt", 12, False),
            ("button", "bt", 6, True), ("button", "bt", 6, False),
        ])

    def test_last_tool_slot_keeps_native_action_in_bt_keys_and_stock_layout(self):
        self.primary()
        self.report("bt", 1 << BT_B, now=0.5)
        self.report("bt", 0, now=0.6)
        for stock in (False, True):
            with self.subTest(stock=stock):
                self.layout.stock = stock
                if stock:
                    self.layout.tool_keys = False
                self.host.events.clear()
                self.report("bt", 1 << BT_LAST_TOOL, now=1)
                self.report("bt", 0, now=1.1)
                self.assertEqual(self.host.events, [
                    ("button", "bt", BT_LAST_TOOL, True),
                    ("button", "bt", BT_LAST_TOOL, False),
                ])

    def test_bt_keys_boxes_native_labels_without_shifting_empty_slots(self):
        self.layout.toggle_screensaver = lambda *_: self.fail("A B tap toggled the screensaver")
        self.primary()
        native_rows = (
            line("            Primary"),
            line(" Base Mem  Auto Color Switch TL"),
            line("Base Mem All           A/C Mode"),
            line("Base Mem Reset        Cursor On"),
            line("            Log >  Primary Adj >"),
        )
        for row, native in enumerate(native_rows):
            self.layout.on_display("bt", 0, row, native)
        shortcut_rows = [self.rows["bt", 0, row] for row in range(5)]

        self.report("bt", 1 << BT_B, now=1)
        self.report("bt", 0, now=1.1)
        self.assertIn(b"B Tools", self.rows["bt", 0, 0])
        expected = (
            ("Base Mem", "Auto Color", "Switch TL"),
            ("Base All", "", "A/C Mode"),
            ("Base Reset", "", "Cursor On"),
            ("", "Log >", "Prim B >"),
        )
        for row, labels in enumerate(expected, 1):
            with self.subTest(row=row):
                formatted = self.rows["bt", 0, row]
                self.assertEqual(len(formatted), 32)
                self.assertEqual(formatted[10:11] + formatted[21:22], b"  ")
                for start, label in zip((0, 11, 22), labels):
                    cell = formatted[start:start + 10]
                    self.assertEqual(plain(cell).strip(), label)
                    if label:
                        self.assertTrue(all(byte & 0x80 for byte in cell))
                    else:
                        self.assertEqual(cell, b" " * 10)
                self.assertEqual(self.layout.rows["bt", 0, row], native_rows[row])

        self.report("bt", 1 << BT_B, now=2)
        self.report("bt", 0, now=2.1)
        self.assertEqual([self.rows["bt", 0, row] for row in range(5)], shortcut_rows)
        self.assertEqual(self.host.events, [])

    def test_bt_chord_toggles_once_and_restores_the_live_header(self):
        toggled = []

        def toggle_screensaver(now):
            toggled.append(now)
            return "Screensaver off" if len(toggled) == 1 else "Screensaver on"

        self.layout.toggle_screensaver = toggle_screensaver
        self.primary()
        self.report("bt", 1 << BT_B, now=1)
        self.report("bt", BT_AB, now=1.25)
        self.layout.advance(3.24)
        self.assertEqual(toggled, [])
        self.layout.advance(3.25)
        self.assertEqual(toggled, [3.25])
        self.assertIn(b"Screensaver off", self.rows["bt", 0, 0])
        self.report("bt", 1 << BT_A, now=4)
        self.report("bt", BT_AB, now=4.5)
        self.layout.advance(7)
        self.assertEqual(toggled, [3.25])
        self.assertIn(b"A Prim A", self.rows["bt", 0, 0])
        self.assertEqual(self.host.events, [])
        self.report("bt", 0, now=7.1)
        self.report("bt", BT_AB, now=8)
        self.layout.advance(10)
        self.assertEqual(toggled, [3.25, 10])
        self.assertIn(b"Screensaver on", self.rows["bt", 0, 0])

    def test_bt_chord_cancels_on_early_release_stale_input_or_focus_loss(self):
        self.layout.toggle_screensaver = lambda _: self.fail("An interrupted chord toggled the screensaver")
        self.primary()
        self.report("bt", BT_AB, now=1)
        self.report("bt", 1 << BT_B, now=2)
        self.report("bt", 0, now=2.1)
        self.layout.advance(3)
        self.assertFalse(self.layout.tool_keys)
        self.report("bt", BT_AB, now=4)
        self.report("bt", BT_AB, now=4.5, fresh=False)
        self.layout.advance(6)
        self.report("bt", 0, now=7)
        self.report("bt", BT_AB, now=8)
        self.layout.set_active(False, 9)
        self.layout.set_active(True, 11)
        self.report("bt", BT_AB, now=11.1)
        self.layout.advance(14)
        self.assertEqual(self.host.events, [])

    def test_mf_shortcut_changes_native_menu_only_when_needed(self):
        self.primary()
        self.layout.on_display("mf", 0, 0, line("Menu A"))
        self.assertIn("Grab Still", plain(self.rows["mf", 0, 1]))
        self.report("mf", 1 << 3, now=1)
        self.layout.advance(1)
        self.layout.advance(1.1)
        self.assertEqual(self.host.events, [
            ("button", "mf", 18, True), ("button", "mf", 18, False),
        ])
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.on_display("mf", 0, 4, line("Prev Node  Next Node   Base Mem"))
        self.layout.advance(1.2)
        self.assertEqual(self.host.events[-2:], [
            ("button", "mf", 9, True), ("button", "mf", 9, False),
        ])
        self.report("mf", 0, now=1.3)
        self.report("mf", 1 << 4, now=1.3)
        self.layout.advance(1.3)
        self.assertEqual(self.host.events[-2:], [
            ("button", "mf", 10, True), ("button", "mf", 10, False),
        ])

    def test_cancel_mf_shortcut_if_native_menu_does_not_change(self):
        self.primary()
        self.layout.on_display("mf", 0, 0, line("Menu A"))
        self.report("mf", 1 << 3, now=1)
        self.layout.advance(1)
        self.layout.advance(2.6)
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.advance(2.7)
        self.assertEqual(self.host.events, [
            ("button", "mf", 18, True), ("button", "mf", 18, False),
        ])

    def test_mf_timeline_slot_can_borrow_a_nodes_command_and_restore_timeline(self):
        self.primary()
        self.layout.apply_preferences(Preferences(assignments={"Color/mf/Timeline/0": "menu:18:2"}))
        self.report("mf", 1 << 12, now=1)
        self.layout.on_display("mf", 0, 0, line("Menu A"))
        self.layout.advance(1.1)
        self.report("mf", 0, now=1.2)
        self.host.events.clear()
        self.report("mf", 1, now=1.3)
        self.layout.advance(1.3)
        self.assertEqual(self.host.events, [("button", "mf", 18, True), ("button", "mf", 18, False)])
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.advance(1.4)
        self.assertIn("Add Layer", plain(self.rows["mf", 0, 1]))
        self.assertEqual(self.host.events[-4:], [
            ("button", "mf", 2, True), ("button", "mf", 2, False),
            ("button", "mf", 12, True), ("button", "mf", 12, False),
        ])

    def test_bt_keys_can_put_a_tool_next_to_a_native_button(self):
        self.primary()
        self.layout.apply_preferences(Preferences(assignments={"Color/bt/Keys/1": "primary-b"}))
        self.report("bt", 1 << BT_B, now=1)
        self.report("bt", 0, now=1.1)
        self.assertIn("Primary B", plain(self.rows["bt", 0, 1]))
        self.host.events.clear()
        self.report("bt", 1, now=1.2)
        self.report("bt", 0, now=1.3)
        self.assertEqual(self.host.events, [("button", "bt", 0, True), ("button", "bt", 0, False)])
        self.report("bt", 2, now=1.4)
        self.assertEqual(self.layout.tool.label, "Primary B")
        self.assertTrue(self.layout.tool_keys)

    def test_custom_display_labels_use_three_equal_boxes(self):
        self.primary()
        for panel in ("kb", "bt", "mf"):
            with self.subTest(panel=panel):
                for row in range(1, 5):
                    payload = self.rows[panel, 0, row]
                    self.assertEqual(len(payload), 32)
                    separators = (10, 21)
                    self.assertEqual([payload[index] for index in separators], [32, 32])
                    self.assertTrue(all(glyph & 0x80 for index, glyph in enumerate(payload)
                                        if index not in separators))
                self.assertTrue(all(glyph < 0x80 for glyph in self.rows[panel, 0, 0]))
        labels = plain(self.rows["kb", 0, 1])
        self.assertEqual([labels[start:start + 10].strip() for start in (0, 11, 22)],
                         ["Contrast", "Pivot", "Saturation"])

    def test_kb_buttons_select_primary_pages_after_both_native_titles_agree(self):
        self.primary()
        self.report("bt", 1 << BT_B, now=0.5)
        self.report("bt", 0, now=0.6)
        for now, kb_button, title, label, native_key, knob_index in (
            (1, KB_B, "Primary Adj", "Primary B", 7, 0),
            (2, KB_A, "Primary", "Primary A", 1, 3),
        ):
            with self.subTest(title=title):
                self.host.events.clear()
                self.report("kb", 1 << kb_button, now=now)
                self.report("kb", 0, now=now + 0.05)
                self.layout.advance(now + 0.05)
                self.layout.advance(now + 0.2)
                self.assertEqual(self.host.events, [
                    ("button", "bt", 12, True), ("button", "bt", 12, False),
                ])

                self.layout.on_display("bt", 0, 0, line("Master Menu A"))
                self.layout.advance(now + 0.25)
                self.assertEqual(self.host.events[-2:], [
                    ("button", "bt", native_key, True), ("button", "bt", native_key, False),
                ])
                self.layout.on_display("kb", 0, 0, line(title))
                if title == "Primary":
                    self.layout.on_display("kb", 0, 2, line(" Contrast    Pivot     Lum Mix"))
                    self.layout.on_display("kb", 0, 3, line("Saturation    Hue  Master Offset"))
                self.layout.advance(now + 0.4)
                self.report("kb", 0, (2,), now=now + 0.45)
                self.assertEqual(len(self.host.events), 4)
                self.assertIn(b"Switching", self.rows["kb", 0, 0])

                self.layout.on_display("bt", 0, 0, line(title))
                self.layout.advance(now + 0.5)
                self.report("kb", 0, (2,), now=now + 0.55)
                self.assertEqual(self.host.events[4:], [("move", "kb", knob_index, 2)])
                self.assertIn(b"B Tools", self.rows["bt", 0, 0])
                self.assertEqual(plain(self.rows["kb", 0, 0]).strip(), label)
                self.report("kb", 1 << kb_button, now=now + 0.6)
                self.report("kb", 0, now=now + 0.65)
                self.layout.advance(now + 0.7)
                self.assertEqual(len(self.host.events), 5)

    def test_kb_a_is_fine_with_motion_and_returns_to_primary_a_on_a_tap(self):
        self.primary()
        self.report("kb", 1 << KB_A, now=1)
        self.report("kb", 1 << KB_A, (5,), now=1.04)
        self.report("kb", 0, now=1.1)
        self.report("kb", 1 << KB_A, now=2)
        self.report("mf", 0, (0, 0, 8), now=2.04)
        self.report("kb", 0, now=2.1)
        self.layout.advance(2.2)
        self.assertEqual(self.host.events, [("move", "kb", 3, 0.5), ("move", "kb", 8, 0.4)])

        self.primary_adjustments()
        self.layout.advance(2.8)
        self.report("kb", 1 << KB_A, now=3)
        self.report("kb", 0, now=3.1)
        self.assertIn(b"Switching to Primary A", self.rows["kb", 0, 0])
        self.layout.advance(3.1)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(3.2)
        self.assertEqual(self.host.events[-2:], [("button", "bt", 1, True), ("button", "bt", 1, False)])

    def test_unconfirmed_kb_page_recovers_grade_without_exiting_bt_keys(self):
        self.primary()
        self.report("bt", 1 << BT_B, now=0.5)
        self.report("bt", 0, now=0.6)
        self.report("kb", 1 << KB_B, now=1)
        self.layout.advance(1)
        self.layout.on_display("bt", 0, 0, line("Master Menu A"))
        self.layout.advance(1.2)
        self.layout.on_display("kb", 0, 0, line("Primary Adj"))
        self.layout.advance(3)
        self.report("kb", 0, (2,), now=3.01)
        self.assertEqual(self.layout.tool.label, "Primary A")
        self.assertTrue(self.layout.tool_keys)
        self.assertTrue(self.layout.is_transitioning(3.01))
        self.assertFalse(any(event[0] == "move" for event in self.host.events))

    def test_native_kb_and_mf_b_boxes_keep_offset_heading_in_keys_and_paused(self):
        self.primary()
        self.layout.on_display("kb", 0, 0, line("Log"))
        self.layout.on_display("bt", 0, 0, line("Log"))
        self.layout.on_display("kb", 0, 2, line("Master Offset"))
        self.layout.advance(0.4)
        self.report("bt", 1 << BT_B, now=0.5)
        self.report("mf", 1 << MENU_B, now=0.6)
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.on_display("mf", 0, 1, line("Add Serial  Add Par.  Add Layer"))
        self.layout.on_display("mf", 1, 0, line("Resolve host title"))
        self.layout.on_display("mf", 1, 2, line("Resolve host body"))
        self.layout.advance(0.7)

        offset = self.rows["kb", 0, 2][:10]
        node = self.rows["mf", 0, 1][:10]
        for label, box in (("Offset", offset), ("Add Serial", node)):
            self.assertEqual(plain(box).strip(), label)
            self.assertTrue(all(glyph & 0x80 for glyph in box))
        self.assertIn(b"Master Offset", self.rows["mf", 1, 0])
        self.assertEqual(plain(self.rows["mf", 1, 2]).strip(), "RGB ball: enable in Settings")
        self.assertIn(b"Ring: Offset", self.rows["mf", 1, 4])
        self.layout.set_active(False, 0.8)
        self.assertIn(b"Master Offset", self.rows["mf", 1, 0])
        self.assertFalse(plain(self.rows["mf", 1, 2]).strip())
        self.assertIn(b"Paused: focus Resolve", self.rows["mf", 1, 4])


class FakePointer:
    def __init__(self):
        self.events = []

    def reset_precision(self):
        pass

    def move(self, x, y, *, precision=False):
        self.events.append(("move", x, y))

    def scroll(self, counts, *, precision_at=None):
        self.events.append(("scroll", counts))

    def click(self, button, pressed):
        self.events.append(("click", button, pressed))

    def release(self):
        self.events.append(("release",))


class TkAOptionTests(ElementLayoutTests.__base__):
    """Tk A's opt-in Offset and Cursor options for the Nudge default Tk layout."""

    setUp = ElementLayoutTests.setUp
    display = ElementLayoutTests.display
    primary = ElementLayoutTests.primary
    report = ElementLayoutTests.report

    def choose(self, action, **changes):
        self.layout.apply_preferences(Preferences(tk_a_action=action, **changes))

    def test_tk_a_stays_with_resolve_by_default(self):
        self.assertEqual(Preferences().tk_a_action, "resolve")
        self.primary()
        self.report("tk", 1)
        self.report("tk", 0)
        self.assertEqual(self.host.events, [("button", "tk", 0, True), ("button", "tk", 0, False)])
        self.assertFalse(self.layout.tk_offset_mode or self.layout.cursor_mode)

    def test_offset_option_switches_balls_and_rings_to_offset_and_back(self):
        self.primary()
        self.choose("offset")
        self.assertIn("A Offset", plain(self.rows["tk", 0, 3]))
        self.report("tk", 1)
        self.report("tk", 0)
        self.assertTrue(self.layout.tk_offset_mode)
        self.assertEqual(self.host.events, [])
        self.assertIn("Offset", plain(self.rows["tk", 0, 1]))
        self.report("tk", 0, (0, 0, -4), 2)
        self.report("tk", 0, (0, 0, 0, 0, 0, 2), 3)
        self.assertEqual([event for event in self.host.events if event[0] == "move"],
                         [("move", "kb", 8, -2.0), ("move", "kb", 8, 1.0)])
        self.host.events.clear()
        self.report("tk", 1 << 3, now=4)
        self.report("tk", 0, now=4.1)
        self.assertIn(("button", "kb", 8, True), self.host.events)
        self.report("tk", 1, now=5)
        self.report("tk", 0, now=5.1)
        self.assertFalse(self.layout.tk_offset_mode)
        self.host.events.clear()
        self.report("tk", 0, (0, 0, -5), 6)
        self.assertEqual(self.host.events, [("move", "tk", 2, -5)])

    def test_cursor_option_drives_the_pointer_and_leaves_resolve_alone(self):
        self.choose("cursor")
        self.primary()
        pointer = self.layout.pointer = FakePointer()
        self.report("tk", 1)
        self.report("tk", 0)
        self.assertTrue(self.layout.cursor_mode)
        self.assertIn("Cursor control", plain(self.rows["tk", 0, 0]))
        self.report("tk", 0, (3, -2, 0, 1, 0, 0, 0, 0, 4), 2)
        self.report("tk", 1 << 1, now=3)
        self.report("tk", 0, now=3.1)
        self.report("tk", 1 << 2, now=4)
        self.report("tk", 0, now=4.1)
        self.report("mf", 0, (5, 1, -2), 5)
        self.assertEqual(pointer.events, [
            ("move", 4, -2), ("scroll", 4), ("click", "left", True), ("click", "left", False),
            ("click", "right", True), ("click", "right", False), ("move", 5, 1), ("scroll", -2)])
        self.assertEqual(self.host.events, [])
        self.report("tk", 1, now=6)
        self.report("tk", 0, now=6.1)
        self.assertFalse(self.layout.cursor_mode)
        self.assertEqual(pointer.events[-1], ("release",))

    def test_cursor_keeps_working_when_resolve_loses_focus(self):
        self.choose("cursor")
        self.primary()
        pointer = self.layout.pointer = FakePointer()
        self.report("tk", 1)
        self.report("tk", 0)
        self.layout.set_active(False, 2)
        self.report("tk", 0, (2, 0), 3)
        self.assertEqual(pointer.events, [("move", 2, 0)])

    def test_baselight_layout_keeps_its_own_a_switch(self):
        self.choose("offset", tk_layout="baselight")
        self.assertFalse(self.layout.tk_a_free)
        self.choose("cursor", tk_layout="baselight")
        self.primary()
        self.report("tk", 1)
        self.report("tk", 0)
        self.assertFalse(self.layout.cursor_mode)


class MfCursorTests(TkAOptionTests.__base__):
    """Settings → Mf cursor: the Mf drives the mouse without the Tk's cursor mode."""

    setUp = ElementLayoutTests.setUp
    display = ElementLayoutTests.display
    primary = ElementLayoutTests.primary
    report = ElementLayoutTests.report

    def choose(self, choice, **changes):
        self.layout.apply_preferences(Preferences(mf_cursor=choice, **changes))

    def test_off_by_default(self):
        self.assertEqual(Preferences().mf_cursor, "off")
        self.assertFalse(self.layout.mf_cursor_active())

    def test_precision_and_classic_switch_live_without_changing_the_mf_job(self):
        from element_pointer import Pointer, MOUSEEVENTF_MOVE, MOUSEEVENTF_WHEEL
        self.primary()
        self.choose("on")
        pointer = self.layout.pointer = Pointer()
        pointer.send = Mock()
        self.layout.set_active(False, 2)
        self.report("mf", 0, (2, 0, 3), 3)
        self.assertEqual(pointer.send.call_args_list, [
            call(MOUSEEVENTF_MOVE, 2, 0), call(MOUSEEVENTF_WHEEL, data=60)])
        self.choose("on", mf_cursor_feel="classic")
        pointer.send.reset_mock()
        self.report("mf", 0, (2, 0, 3), 4)
        self.assertEqual(pointer.send.call_args_list, [
            call(MOUSEEVENTF_MOVE, 4, 0), call(MOUSEEVENTF_WHEEL, data=120)])
        self.assertTrue(self.layout.mf_cursor_active())
        self.assertEqual(self.host.events, [])

    def test_precision_drops_scroll_history_on_focus_or_disconnect(self):
        from element_pointer import Pointer
        self.primary()
        self.choose("on")
        pointer = self.layout.pointer = Pointer()
        pointer.send = Mock()
        self.layout.set_active(False, 2)
        self.report("mf", 0, (0, 0, 22), 2.01)
        self.layout.set_active(True, 2.02)
        self.layout.set_active(False, 2.03)
        self.report("mf", 0, (0, 0, 1), 2.04)
        pointer.send.assert_called_with(0x0800, data=20)
        self.layout.module_connection_changed("mf", False, 2.05)
        self.assertIsNone(pointer.last_scroll)
        pointer.send.reset_mock()
        self.report("mf", 0, (4, 1, 2), 2.06, fresh=False)
        pointer.send.assert_not_called()

    def test_always_moves_and_clicks_while_tk_keeps_grading(self):
        self.primary()
        self.choose("on")
        pointer = self.layout.pointer = FakePointer()
        self.assertIn("Mf cursor", plain(self.rows["mf", 1, 0]))
        self.host.events.clear()
        self.report("mf", 0, (5, 1), 2)
        self.report("mf", 1 << 19, now=3)
        self.report("mf", 0, now=3.1)
        self.report("mf", 1 << 20, now=4)
        self.report("mf", 0, now=4.1)
        self.assertEqual(pointer.events, [
            ("move", 5, 1), ("click", "left", True), ("click", "left", False),
            ("click", "right", True), ("click", "right", False)])
        self.assertEqual(self.host.events, [])
        self.assertFalse(self.layout.cursor_mode)
        # The Tk is untouched: its ring still goes to Resolve.
        self.report("tk", 0, (0, 0, -5), 5)
        self.assertEqual(self.host.events, [("move", "tk", 2, -5)])

    def test_mf_dot_drag_scroll_stale_release_and_disconnect(self):
        self.primary()
        self.choose("scroll", assignments={"Color/mf/Reset buttons/19": "mouse-right",
                                           "Color/mf/Reset buttons/20": "mouse-right"})
        self.layout.assigned_keys = Mock(held={})
        pointer = self.layout.pointer = FakePointer()
        self.report("mf", 1 << 19, now=2, fresh=False)
        self.report("mf", 0, now=2.1)
        self.assertEqual(pointer.events, [])
        self.report("mf", 1 << 19, now=3)
        self.report("mf", 3 << 19, (4, 2, 1), 3.1)
        self.report("mf", 1 << 20, now=3.2)
        self.assertEqual(pointer.events, [("click", "right", True), ("move", 4, 2), ("scroll", 1)])
        self.report("mf", 0, now=3.3, fresh=False)
        self.report("mf", 1 << 20, now=3.4)
        self.layout.module_connection_changed("mf", False, 3.5)
        self.assertEqual(pointer.events[-3:], [("click", "right", False), ("click", "right", True),
                                              ("click", "right", False)])
        self.assertFalse(self.layout.mouse_holds)
        self.assertEqual(self.host.events, [])

    def test_always_leaves_the_ring_its_job_while_resolve_is_in_front(self):
        self.primary()
        self.choose("on")
        pointer = self.layout.pointer = FakePointer()
        self.assertEqual(plain(self.rows["mf", 1, 2]).strip(), "Ring: Master Offset")
        self.host.events.clear()
        self.report("mf", 0, (0, 0, -2), 2)
        self.assertNotIn(("scroll", -2), pointer.events)
        self.assertTrue(self.host.events)

    def test_always_ring_stays_resolve_jog_shuttle(self):
        self.primary()
        self.choose("on", tk_layout="baselight", assignments={"Color/mf/Offset/2": "native"})
        pointer = self.layout.pointer = FakePointer()
        self.assertEqual(plain(self.rows["mf", 1, 2]).strip(), "Ring: Resolve jog/shuttle")
        self.host.events.clear()
        self.report("mf", 0, (0, 0, 3), 2)
        self.assertEqual(pointer.events, [])
        self.assertEqual(self.host.events, [("move", "mf", 2, 3)])

    def test_scroll_override_on_both_pages_never_jogs_or_grades_and_restores_assignment(self):
        self.primary()
        self.layout.cancel_jog = Mock()
        self.layout.jog_edit = Mock()
        settings = {"Color/mf/Offset/2": "native", "Edit/mf/Buttons/0": "custom:0:37:Prev Frame"}
        self.choose("scroll", assignments=settings, mf_color_offset=True)
        self.layout.cancel_jog.assert_called_once()
        pointer = self.layout.pointer = FakePointer()
        for page in ("color", "edit"):
            self.layout.set_page(page, 1)
            self.layout.set_active(True, 1)
            self.host.events.clear()
            pointer.events.clear()
            self.report("mf", 0, (3, 1, -6), 2)
            self.report("mf", 0, (0, 0, 5), 3)
            self.report("mf", 0, (0, 0, 4), 4, fresh=False)
            self.assertEqual(pointer.events, [("move", 3, 1), ("scroll", -6), ("scroll", 5)])
            self.assertEqual(self.host.events, [])
            self.layout.jog_edit.assert_not_called()
            self.assertEqual(plain(self.layout.feedback("mf", 1, 2)).strip(), "Ring scrolls")
        self.choose("on", assignments=settings)
        self.report("mf", 0, (0, 0, 5), 5)
        self.layout.jog_edit.assert_called_once_with(5, False, 5)
        self.assertEqual(self.layout.preferences.assignments, settings)

    def test_always_ring_scrolls_outside_resolve(self):
        self.primary()
        self.choose("on")
        pointer = self.layout.pointer = FakePointer()
        self.layout.set_active(False, 2)
        self.assertEqual(plain(self.rows["mf", 1, 2]).strip(), "Ring scrolls")
        self.host.events.clear()
        self.report("mf", 0, (0, 0, -2), 3)
        self.assertEqual(pointer.events, [("scroll", -2)])
        self.assertEqual(self.host.events, [])
        self.layout.set_active(True, 4)
        self.assertEqual(plain(self.rows["mf", 1, 2]).strip(), "Ring: Master Offset")

    def test_outside_resolve_follows_focus(self):
        self.primary()
        self.choose("outside")
        pointer = self.layout.pointer = FakePointer()
        self.assertFalse(self.layout.mf_cursor_active())
        self.layout.set_active(False, 2)
        self.assertTrue(self.layout.mf_cursor_active())
        pointer.events.clear()
        self.report("mf", 0, (2, 0), 3)
        self.assertEqual(pointer.events, [("move", 2, 0)])
        self.layout.set_active(True, 4)
        self.assertFalse(self.layout.mf_cursor_active())
        self.assertEqual(pointer.events[-1], ("release",))


class PointerTests(unittest.TestCase):
    def test_precision_fine_motion_fractional_diagonals_and_fast_sweeps(self):
        from element_pointer import Pointer, precision_gain
        p = Pointer()
        p.available = False
        for dx, dy in [(1, 0), (-1, 0), (1, -1), (-2, 0), (0, 2)]:
            self.assertEqual(p.move(dx, dy, precision=True), (dx, -dy))
        total = [sum(axis) for axis in zip(*(p.move(4, 3, precision=True) for _ in range(100)))]
        for actual, expected in zip(total, (400, -300)):
            self.assertAlmostEqual(actual, expected * precision_gain(4, 3), delta=0.5)
        self.assertEqual(p.move(-1, 1, precision=True), (-1, -1))
        self.assertGreater(p.move(10, 0, precision=True)[0], 45)
        self.assertLess(precision_gain(127, 127), 6)

    def test_scroll_eases_with_speed_stops_and_reverses_immediately(self):
        from element_pointer import Pointer
        p = Pointer()
        p.send = Mock()
        ramp = [p.scroll(2, precision_at=i * 0.005) for i in range(20)]
        self.assertEqual(ramp[:2], [40, 40])
        self.assertEqual(ramp[-1], 60)
        self.assertTrue(all(40 <= n <= 60 for n in ramp))
        self.assertLess(p.scroll(2, precision_at=0.14), 60)
        self.assertEqual(p.scroll(2, precision_at=0.235), 40)
        self.assertEqual(p.scroll(-1, precision_at=0.24), -20)
        p.scroll(-24, precision_at=0.25)
        self.assertEqual(p.scroll(-1, precision_at=0.50), -20)
        p.send.reset_mock()
        self.assertEqual(p.scroll(0, precision_at=0.51), 0)
        p.send.assert_not_called()

    def test_pointer_accumulates_fractions_and_wheel_notches(self):
        from element_pointer import Pointer, WHEEL_DELTA, RING_COUNTS_PER_NOTCH
        pointer = Pointer()
        pointer.available = False
        self.assertEqual(pointer.move(0, 0), (0, 0))
        dx, dy = pointer.move(1, 1)
        self.assertGreater(dx, 0)
        self.assertLess(dy, 0)
        self.assertEqual(pointer.scroll(RING_COUNTS_PER_NOTCH), WHEEL_DELTA)

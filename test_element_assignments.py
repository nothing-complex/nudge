import unittest
from unittest.mock import Mock, call

from element_assignments import groups, warp_button_masks
from element_capture_one import Snapshot
from element_capture_one_stock import CaptureOneStock
from element_layout import ElementLayout, line, plain
from element_settings import Preferences, apply_changes, read_settings


class AssignmentTests(unittest.TestCase):
    def setUp(self):
        self.host = Mock()
        self.layout = ElementLayout(self.host, Mock(), mark_edit=Mock(return_value="Marker"),
                                    jump_edit=Mock(), reframe_edit=Mock(return_value=None))

    def report(self, module, buttons=0, deltas=(), now=1.1):
        self.layout.input(module, {"buttons": buttons, "deltas": deltas}, now)

    def test_profile_only_accepts_supported_slots_and_actions(self):
        assignments = {"Color/kb/Primary A/0": "2", "Edit/ripple/Buttons/1": "timeline:Rose",
                       "Color/bt/Tools/0": "off", "Color/kb/Primary A/12": "1",
                       "Edit/tk/Rings/2": "arbitrary", "Edit/tk/Rings/5": True}
        prefs = read_settings({"assignments": assignments})
        self.assertEqual(prefs.assignments, dict(list(assignments.items())[:3]))
        self.assertEqual(apply_changes(prefs, {"assignments": {}}).assignments, {})
        self.assertEqual(Preferences().assignments, {})

    def test_warp_shortcuts_are_saved_for_each_panel_and_reserved_for_button_presses(self):
        bound = {f"Global/{panel}/Warp shortcut/{index}": "warp"
                 for panel, index in (("bt", 0), ("mf", 11), ("kb", 5), ("tk", 1), ("ripple", 6))}
        prefs = read_settings({"assignments": {**bound, "Edit/tk/Rings/2": "warp",
                                              "Global/ripple/Warp shortcut/7": "warp"}})
        self.assertEqual(prefs.assignments, bound)
        self.assertEqual(warp_button_masks(prefs.assignments), {"bt": 1, "mf": 2048, "kb": 32, "tk": 2, "ripple": 64})
        self.assertFalse(any(warp_button_masks(Preferences().assignments).values()))

    def test_tk_a_accepts_a_warp_shortcut_but_ripple_a_stays_a_modifier(self):
        bound = {"Global/tk/Warp shortcut/0": "warp"}
        prefs = read_settings({"assignments": {**bound, "Global/ripple/Warp shortcut/0": "warp",
                                              "Global/tk/Warp shortcut/7": "warp"}})
        self.assertEqual(prefs.assignments, bound)
        self.assertEqual(warp_button_masks(prefs.assignments)["tk"], 1)
        self.assertEqual(warp_button_masks(prefs.assignments)["ripple"], 0)
        self.assertEqual(groups()["Global", "tk", "Warp shortcut"].slots[0], "A")

    def test_color_labels_and_physical_knob_reset_track_the_assignment(self):
        self.layout.set_active(True, 1)
        self.layout.pulses.clear()
        self.layout.grade = True
        self.layout.rows["kb", 0, 0] = line("Primary")
        self.layout.apply_preferences(Preferences(assignments={
            "Color/kb/Primary A/0": "2", "Color/bt/Tools/0": "1", "Color/mf/Shortcuts/0": "7",
            "Color/tk/Reset buttons/1": "4", "Color/tk/Rings/2": "5"}))
        self.assertIn("Saturation", plain(self.layout.feedback("kb", 0, 1))[:10])
        self.assertIn("Qualifier", plain(self.layout.feedback("bt", 0, 1))[:10])
        self.assertIn("Redo", plain(self.layout.feedback("mf", 0, 1))[:10])
        self.report("kb", 1, (10,))
        self.report("kb")
        self.report("tk", 2, (0, 0, 8))
        self.report("tk")
        self.assertEqual(self.host.button.call_args_list,
                         [call("kb", 6, True), call("kb", 6, False), call("tk", 4, True), call("tk", 4, False)])
        self.assertEqual(self.host.move_encoder.call_args_list, [call("kb", 6, 10), call("tk", 5, 8)])

    def test_edit_assignments_select_the_target_for_each_panel_and_ripple(self):
        self.layout.set_page("edit", 1)
        self.layout.set_active(True, 1)
        self.layout.apply_preferences(Preferences(assignments={
            "Edit/bt/Buttons/0": "clip:Rose", "Edit/mf/Ring/2": "clip",
            "Edit/tk/Rings/2": "markers", "Edit/kb/Knobs/0": "3",
            "Edit/ripple/Buttons/1": "timeline:Mint", "Edit/ripple/Buttons/2": "off",
            "Edit/ripple/Dials/2": "clip", "Edit/ripple/Dials · hold B/2": "4"}))
        self.assertIn("Clip Rose", plain(self.layout.feedback("bt", 0, 1)))
        self.report("bt", 1)
        self.report("mf", 0, (0, 0, 8))
        self.report("tk", 0, (0, 0, 9))
        self.report("kb", 1, (10,))
        self.layout.ripple = True
        self.report("tk", 2, (0, 0, 11))
        self.report("tk", 4)
        self.report("tk", 128, (0, 0, 12))
        self.assertEqual(self.layout.mark_edit.call_args_list, [call("clip", "Rose", 1.1),
                         call("timeline", "Mint", 1.1)])
        self.assertEqual(self.layout.jump_edit.call_args_list, [call("clip", 8, 1.1),
                         call("markers", 9, 1.1), call("clip", 11, 1.1)])
        self.assertEqual(self.layout.reframe_edit.call_args_list, [call(3, None, 1.1),
                         call(3, 10, 1.1), call(4, 12, 1.1)])

    def test_edit_disabling_a_slot_clears_its_inverse_pixels_without_moving_neighbours(self):
        layout = self.layout
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        for panel, group in (("bt", "Buttons"), ("mf", "Buttons"), ("kb", "Knobs")):
            for index in range(12):
                with self.subTest(panel=panel, index=index):
                    row, start = 1 + index // 3, 11 * (index % 3)
                    original = layout.feedback(panel, 0, row)
                    layout.emit.reset_mock()
                    layout.apply_preferences(Preferences(assignments={f"Edit/{panel}/{group}/{index}": "off"}))
                    cleared = original[:start] + b" " * 10 + original[start + 10:]
                    self.assertEqual(layout.feedback(panel, 0, row), cleared)
                    layout.emit.assert_any_call(panel, 0, row, cleared)
                    layout.apply_preferences(Preferences())
                    self.assertEqual(layout.feedback(panel, 0, row), original)

    def test_edit_shortcuts_title_and_live_overrides(self):
        layout = self.layout
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        layout.show_warp_buttons = True
        layout.apply_preferences(Preferences(assignments={
            "Edit/bt/Buttons/0": "off", "Edit/bt/Buttons/1": "custom:0:67:-",
            "Global/bt/Warp shortcut/0": "warp", "Edit/mf/Buttons/1": "off"}))
        buttons = layout.feedback("bt", 0, 1)
        self.assertIn("Warp", plain(buttons[:10]))
        self.assertEqual(plain(buttons[11:21]).strip(), "-")
        self.assertTrue(all(b & 0x80 for b in buttons[11:21]))
        for panel in ("bt", "mf"):
            self.assertEqual(layout.feedback(panel, 0, 0).strip(), b"Edit - Shortcuts")
        layout.show_marker_status("Marker added", 2)
        self.assertIn(b"Marker added", layout.feedback("mf", 0, 0))
        layout.advance(6)
        self.assertEqual(layout.feedback("mf", 0, 0).strip(), b"Edit - Shortcuts")

    def test_disabled_edit_ring_labels_clear_without_hiding_active_controls(self):
        layout = self.layout
        layout.set_page("edit", 1)
        layout.set_active(True, 1)
        layout.show_jog_timecode("01:00:02:09")
        disabled = {"Edit/tk/Rings/2": "off", "Edit/mf/Ring/2": "off"}
        layout.emit.reset_mock()
        layout.apply_preferences(Preferences(assignments=disabled))
        for row in range(5):
            layout.emit.assert_any_call("mf", 1, row, b" " * 32)
        self.assertEqual(layout.feedback("tk", 0, 1)[:10], b" " * 10)
        self.assertIn("Markers", plain(layout.feedback("tk", 0, 1)))
        layout.apply_preferences(Preferences(assignments=disabled, tk_layout="baselight", mf_cursor="on"))
        self.assertEqual(layout.feedback("tk", 0, 1)[:10], b" " * 10)
        self.assertEqual(layout.feedback("mf", 1, 2), b" " * 32)
        self.assertIn(b"Ball moves", layout.feedback("mf", 1, 1))

    def test_stock_capture_one_uses_the_snapshot_and_label_for_a_reassigned_control(self):
        layout = CaptureOneStock(Mock(), foreground=Mock())
        group = groups()["Capture One", "ripple", "Dials"]
        layout.apply_preferences(Preferences(assignments={
            group.key(2): "temperature", "Capture One/bt/Buttons/0": "bank:Finishing",
            "Capture One/mf/Buttons/0": "compare", "Capture One/kb/Exposure/0": "layer.opacity"
        }), 1, ripple=True)
        layout.focus = object()
        layout.snapshot = Snapshot("capture-one", "", {"temperature": 5000, "layer.opacity": 100},
                                   frozenset({"temperature", "layer.opacity"}), frozenset({"compare"}))
        self.assertIn("Finishing", plain(layout.rows(1)["bt", 0, 1]))
        self.assertIn("Temp", plain(layout.rows(1)["tk", 0, 4]))
        layout.input("tk", {"buttons": 0, "deltas": (0, 0, 3)}, 1.1, 1.1)
        layout.input("kb", {"buttons": 0, "deltas": (4,)}, 1.1, 1.1)
        layout.input("mf", {"buttons": 0, "deltas": ()}, 1.1, 1.1)
        layout.input("mf", {"buttons": 1, "deltas": ()}, 1.15, 1.15)
        self.assertEqual([event["id"] for _, event in layout.pending],
                         ["temperature", "layer.opacity", "compare"])

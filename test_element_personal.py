"""Local customisation checks. No system input, devices or live project required."""

from unittest import TestCase
from unittest.mock import Mock, call, patch
import sys
from unittest import skipUnless

from element_calibration import Calibration
from element_assignments import groups
from element_focus import AssignedKeys, ProjectWindow, ResolveProjectWindow
from element_keys import chord, custom_key, make_custom, resolve_key
from element_layout import ElementLayout, MF_BANK_NAMES, plain
from element_settings import MotionResponse, Preferences, read_settings


@skipUnless(sys.platform == "win32", "Windows notification area")
class CursorTrayTests(TestCase):
    def test_existing_cursor_mode_is_checked_and_choice_queues_only_cursor(self):
        from element_tray import CURSOR_MODES, MF_CHECKED, Tray
        tray = Mock(ready=True, stock=False, devices={"mf"}, hub_handoff=None, handoff_error=None)
        tray.preferences.return_value = Preferences(mf_cursor="on", mf_color_offset=True)
        tray.create_menu.side_effect = [100, 101, 102]
        tray.track.return_value = next(i for i, mode in CURSOR_MODES.items() if mode == "outside")
        Tray.menu(tray, 20)
        tray.append.assert_any_call(101, MF_CHECKED, next(i for i, mode in CURSOR_MODES.items() if mode == "on"), "Always")
        tray.commands.put.assert_called_once_with(("mf_cursor", "outside"))
        tray.create_menu.side_effect = [103, 104, 105]
        tray.track.return_value = next(i for i, mode in CURSOR_MODES.items() if mode == "scroll")
        Tray.menu(tray, 20)
        tray.commands.put.assert_called_with(("mf_cursor", "scroll"))


class CalibrationTests(TestCase):
    def measure(self, group, counts, ripple=False, prefs=Preferences(), strength=3):
        capture = Calibration(group, ripple, 1)
        for t, delta in enumerate(counts, 1):
            capture.feed(capture.panel, {"deltas": (delta,) * 3}, 1, t)
        samples, moving, error = capture.snapshot(4)
        self.assertFalse(error or moving)
        return capture.recommend(samples, prefs, strength)

    def test_only_the_requested_axis_session_and_recent_samples_count(self):
        capture = Calibration("jog", False, 2)
        report = {"deltas": (10, 0, 5)}
        capture.feed("mf", report, 1, 1)
        capture.feed("tk", report, 1, 2)
        capture.feed("mf", {"deltas": (10, 10, 0)}, 1, 2)
        self.assertEqual(capture.snapshot(2), ((), False, ""))
        capture.feed("mf", report, 1, 2.1)
        capture.feed("mf", report, 1, 2.15)
        self.assertTrue(capture.snapshot(2.2)[1])
        self.assertEqual(capture.snapshot(3)[0], (((2.1, 5), (2.15, 5)),))
        capture.feed("mf", report, 2, 3.1)
        self.assertIn("reconnected", capture.snapshot(4)[2])

    def test_jog_and_navigation_use_replayed_one_step_and_ignore_outlier(self):
        self.assertEqual(self.measure("jog", [30, 30, 200]), 25)
        self.assertEqual(self.measure("jog", [6, 6, 6], True), 5)
        for group in ("navigation", "ripple_navigation"):
            self.assertEqual(self.measure(group, [20, 20, -20], group.startswith("ripple")), 17)
        with self.assertRaises(ValueError):
            self.measure("jog", [1, 1, 2])

    def test_motion_uses_median_draft_deadzone_and_limits(self):
        prefs = Preferences(resolve_rgb=MotionResponse(2, deadzone=2, inverted=True))
        self.assertEqual(self.measure("resolve_rgb", [8, 8, 100], prefs=prefs), 0.5)
        self.assertEqual(self.measure("resolve_ripple_balls", [1] * 3, True, strength=6), 4)
        self.assertEqual(self.measure("resolve_offset", [100] * 3), 0.1)
        with self.assertRaisesRegex(ValueError, "deadzone"):
            self.measure("resolve_rgb", [1, 2, 2], prefs=prefs)

    def test_reversal_rejected_and_targets_follow_device(self):
        for group, ripple, expected in (("jog", True, ("ripple", 0)), ("resolve_rgb", True, ("kb", 0)),
                                        ("resolve_ripple_rings", True, ("ripple", 2)),
                                        ("resolve_balls", False, ("tk", 0)), ("navigation", False, ("tk", 2))):
            capture = Calibration(group, ripple, 0)
            self.assertEqual((capture.panel, capture.axis), expected)
            for t, delta in ((1, 3), (1.1, -3)):
                capture.feed(capture.panel, {"deltas": (delta,) * 3}, 1, t)
            self.assertTrue(capture.snapshot(2)[2])


class AssignedKeysTests(TestCase):
    def setUp(self):
        project = self.project = ProjectWindow(10, 3, "DaVinci Resolve Studio - Test")
        window = self.window = object.__new__(ResolveProjectWindow)
        window.foreground = Mock(return_value=10)
        window.map_virtual_key = Mock(return_value=1)
        window.key_state = Mock(return_value=0)
        window.playback_target = Mock(return_value=12)
        check = patch.object(ResolveProjectWindow, "__call__", return_value=project)
        check.start()
        self.addCleanup(check.stop)
        self.events = []

        def send(count, array, size):
            self.events.extend((item.u.ki.vk, item.u.ki.flags) for item in array)
            return count

        window.send_input = Mock(side_effect=send)
        self.keys = AssignedKeys(window, lambda: project)
        self.c = make_custom(0, 67, "Pointer")

    def layout(self, group, index):
        layout = ElementLayout(Mock(), Mock(), mark_edit=Mock())
        layout.assigned_keys = self.keys
        layout.send_resolve_key = Mock(return_value=True)
        layout.apply_preferences(read_settings({"assignments": {group.key(index): self.c}}))
        layout.ripple = group.panel == "ripple"
        layout.set_page(group.page.lower(), 0)
        layout.set_active(True, 0)
        layout.pulses.clear()
        layout.grade = True
        layout.tool_keys = group.title == "Keys"
        layout.mf_bank = next((bank for bank, title in MF_BANK_NAMES.items() if title == group.title), None)
        return layout

    def test_saved_c_tracks_physical_button_on_every_shortcut_bank(self):
        for group in groups().values():
            if not group.allows_shortcut:
                continue
            for index in group.slots:
                with self.subTest(button=group.key(index)):
                    self.events.clear()
                    layout = self.layout(group, index)
                    panel = "tk" if layout.ripple else group.panel
                    mask = 1 << index
                    if group.title.endswith("hold A"):
                        mask |= 1
                    for t in (1, 1.1):
                        layout.input(panel, {"buttons": mask, "deltas": ()}, t)
                    if group.title == "A/B taps":
                        self.assertEqual(self.events, [])
                        layout.input(panel, {"buttons": 0, "deltas": ()}, 1.2)
                        layout.send_resolve_key.assert_called_once_with((), 67)
                        continue
                    self.assertEqual(self.events, [(67, 0)])
                    layout.tool_keys = not layout.tool_keys
                    layout.mf_bank = None
                    layout.input(panel, {"buttons": 0, "deltas": ()}, 2, fresh=False)
                    self.assertEqual(self.events, [(67, 0), (67, 2)])
                    layout.mark_edit.assert_not_called()
                    layout.send_resolve_key.assert_not_called()

    def test_reset_dot_holds_shortcut_in_scroll_mode_without_clicking(self):
        from dataclasses import replace
        layout = self.layout(groups()["Edit", "mf", "Reset buttons"], 19)
        layout.apply_preferences(replace(layout.preferences, mf_cursor="scroll"))
        pointer = layout.pointer = Mock()
        for t in (1, 1.1):
            layout.input("mf", {"buttons": 1 << 19, "deltas": (2, 1, 3)}, t)
        self.assertEqual(self.events, [(67, 0)])
        self.assertEqual(pointer.move.call_count, 2)
        self.assertEqual(pointer.scroll.call_count, 2)
        layout.set_active(False, 1.2)
        layout.input("mf", {"buttons": 0, "deltas": ()}, 2, fresh=False)
        self.assertEqual(self.events, [(67, 0), (67, 2)])
        pointer.click.assert_not_called()

    def test_interruption_releases_once_without_replaying_a_held_button(self):
        for cancel in (lambda w: w.set_active(False, 2), lambda w: w.set_page("color", 2),
                       lambda w: w.module_connection_changed("mf", False, 2), lambda w: w.reset_project(),
                       lambda w: w.apply_preferences(Preferences()), lambda w: self.keys.poll(None),
                       lambda w: self.keys.clear()):
            self.events.clear()
            layout = self.layout(groups()["Edit", "mf", "Buttons"], 0)
            layout.input("mf", {"buttons": 1, "deltas": ()}, 1)
            cancel(layout)
            self.assertEqual(self.events, [(67, 0), (67, 2)])
            layout.input("mf", {"buttons": 0, "deltas": ()}, 3)
            self.assertEqual(len(self.events), 2)

    def test_overlapping_assignments_share_only_compatible_keys(self):
        keys = self.keys
        self.assertTrue(keys.press(("mf", 0), (17,), 67))
        self.assertTrue(keys.press(("bt", 1), (17,), 67))
        self.assertFalse(keys.press(("mf", 1), (), 66))
        self.assertTrue(keys.press(("mf", 2), (17,), 37))
        keys.release(("mf", 0))
        self.assertEqual(self.events, [(17, 0), (67, 0), (37, 1)])
        keys.release(("bt", 1))
        self.window.playback_target.return_value = 15
        keys.poll(self.project)
        self.assertEqual(self.events[3:], [(67, 2), (37, 3), (17, 2)])
        self.assertFalse(keys.held)

    def test_transport_and_assignments_cannot_release_each_others_keys(self):
        from element_workflow import MF_STOP
        layout = self.layout(groups()["Edit", "mf", "Buttons"], 0)
        layout.apply_preferences(Preferences(assignments={"Edit/mf/Buttons/0": make_custom(0, 75, "K")}))
        layout.playback = Mock(held={75: 1})
        for buttons in (1, 0):
            layout.input("mf", {"buttons": buttons, "deltas": ()}, 1)
        self.assertEqual(self.events, [])
        layout.playback.held.clear()
        for buttons in (1, 1 | (1 << MF_STOP), 1):
            layout.input("mf", {"buttons": buttons, "deltas": ()}, 2)
        layout.playback.press.assert_not_called()
        self.assertEqual(self.events, [(75, 0)])
        layout.input("mf", {"buttons": 0, "deltas": ()}, 3)
        self.assertEqual(self.events, [(75, 0), (75, 2)])

    def test_racing_focus_and_stale_or_physically_held_c_never_start_a_hold(self):
        layout = self.layout(groups()["Edit", "mf", "Buttons"], 0)
        self.window.playback_target.side_effect = [12, 14]
        for t in (1, 2, 3):
            if t == 3:
                self.window.key_state.side_effect = lambda vk: 0x8000 if vk == 67 else 0
            layout.input("mf", {"buttons": 1, "deltas": ()}, t, captured_at=1 if t == 2 else t)
            layout.input("mf", {"buttons": 0, "deltas": ()}, t + .1)
        self.assertEqual(self.events, [])
        self.assertFalse(self.keys.held)

    def test_failed_or_partial_down_releases_only_sent_keys_and_retries_failed_up(self):
        self.window.send_input.side_effect = [1, 0, 1]
        self.assertFalse(self.keys.press(("mf", 0), (17, 16), 67))
        self.assertEqual(self.keys.pending_up, [17])
        self.assertFalse(self.keys.press(("mf", 1), (), 68))
        self.keys.poll(None)
        self.assertEqual(self.keys.pending_up, [])
        self.assertEqual([c.args[0] for c in self.window.send_input.call_args_list], [3, 1, 1])


class CustomKeysTests(TestCase):
    def setUp(self):
        self.action = make_custom(5, ord("G"), "My Grade")
        self.layout = ElementLayout(Mock(), Mock(), mark_edit=Mock())
        self.layout.send_resolve_key = Mock(return_value=True)

    def test_edit_shortcuts_replace_all_bt_and_mf_marker_buttons(self):
        layout = self.layout
        layout.set_page("edit", 0)
        layout.set_active(True, 0)
        assignments = {}
        for panel, start in (("bt", 65), ("mf", 77)):
            for index in range(12):
                assignments[f"Edit/{panel}/Buttons/{index}"] = make_custom(
                    5, start + index, f"{panel.upper()} Key {index + 1}")
        profile = read_settings({"assignments": assignments})
        self.assertEqual(profile.assignments, assignments)
        layout.apply_preferences(profile)
        for panel, start in (("bt", 65), ("mf", 77)):
            for index in range(12):
                with self.subTest(panel=panel, index=index):
                    self.assertIn(f"{panel.upper()} Key {index + 1}", plain(layout.feedback(panel, 0, index // 3 + 1)))
                    layout.send_resolve_key.reset_mock()
                    for buttons in (1 << index, 1 << index, 0):
                        layout.input(panel, {"buttons": buttons, "deltas": ()}, 2, captured_at=2)
                    layout.send_resolve_key.assert_called_once_with((17, 16), start + index)
        layout.mark_edit.assert_not_called()

    def test_validation_and_import(self):
        self.assertEqual(resolve_key(self.action), ("My Grade", "Ctrl+Shift+G", (17, 16), 71))
        self.assertEqual(custom_key(self.action), (5, 71, "My Grade"))
        for args in [(2, 115), (3, 46), (2, 9), (8, 71), (0, 91), (0, 16), (0, 27)]:
            self.assertIsNone(chord(*args))
        for bad in ["custom:05:71:X", "custom:0:71:ABC\n", "custom:0:71:12345678901", "custom:0:71: ", "custom:::"]:
            self.assertIsNone(custom_key(bad))
        valid = {s: self.action for s in ("Color/mf/Shortcuts/1", "Color/bt/Keys/3", "Edit/tk/Buttons/2",
                                           "Edit/ripple/Buttons · hold A/4", "Edit/ripple/A/B taps/0")}
        invalid = {s: self.action for s in ("Color/kb/Primary A/0", "Global/mf/Warp shortcut/3",
                                             "Edit/mf/Ring/2", "Color/tk/Reset buttons/2", "Color/mf/Offset/2")}
        self.assertEqual(read_settings({"assignments": {**valid, **invalid}}).assignments, valid)

    def test_full_width_edit_labels_leave_neighbouring_buttons_intact(self):
        layout = self.layout
        layout.set_page("edit", 0)
        layout.set_active(True, 0)
        for panel in ("bt", "mf"):
            assignments = {f"Edit/{panel}/Buttons/{i}": make_custom(0, vk, label)
                           for i, (vk, label) in enumerate(((37, "Prev Frame"), (39, "Next Frame"), (32, "Play")))}
            layout.apply_preferences(read_settings({"assignments": assignments}))
            self.assertEqual(plain(layout.feedback(panel, 0, 1)).strip(), "Prev Frame Next Frame    Play")

    def test_color_press_only_once_and_never_queued(self):
        layout = self.layout
        layout.apply_preferences(Preferences(assignments={
            "Color/bt/Tools/0": self.action, "Color/mf/Shortcuts/0": self.action}))
        layout.set_active(True, 0)
        layout.pulses.clear()
        layout.grade = True
        for panel in ("bt", "mf"):
            self.assertIn("My Grade", plain(layout.feedback(panel, 0, 1)))
            for t, buttons in [(1, 1), (1.1, 1), (1.2, 0), (1.5, 1), (1.6, 0)]:
                layout.input(panel, {"buttons": buttons, "deltas": ()}, t, True, captured_at=min(t, 1.2))
        self.assertEqual(layout.send_resolve_key.call_args_list, [call((17, 16), 71)] * 2)
        self.assertFalse(layout.mf_pending)

    def test_edit_button_replaces_marker_including_ripple_shift(self):
        layout = self.layout
        layout.set_page("edit", 0)
        layout.set_active(True, 0)
        layout.apply_preferences(Preferences(assignments={
            "Edit/bt/Buttons/0": self.action, "Edit/tk/Buttons/1": self.action,
            "Edit/ripple/Buttons · hold A/1": self.action}))
        self.assertIn("My Grade", plain(layout.feedback("tk", 0, 2)))
        for panel, buttons in (("bt", 1), ("tk", 2), ("tk", 0)):
            layout.input(panel, {"buttons": buttons, "deltas": ()}, 1)
        layout.ripple = True
        for buttons in (1, 3, 0):
            layout.input("tk", {"buttons": buttons, "deltas": ()}, 2)
        layout.set_active(False, 3)
        layout.input("bt", {"buttons": 1, "deltas": ()}, 4)
        self.assertEqual(layout.send_resolve_key.call_count, 3)
        layout.mark_edit.assert_not_called()

    def test_refuse_focus_change_or_held_key_and_release_partial_send(self):
        window = object.__new__(ResolveProjectWindow)
        project = ProjectWindow(10, 3, "DaVinci Resolve Studio - Test")
        window.foreground = Mock(return_value=10)
        window.map_virtual_key = Mock(return_value=1)
        window.key_state = Mock(return_value=0)
        window.playback_target = Mock(side_effect=[12, 13])
        window.send_input = Mock(return_value=1)
        with patch.object(ResolveProjectWindow, "__call__", return_value=project):
            self.assertFalse(window.shortcut(project, (17,), 71))
            window.playback_target = Mock(return_value=12)
            window.key_state.side_effect = lambda vk: 0x8000 if vk == 71 else 0
            self.assertFalse(window.shortcut(project, (17,), 71))
            window.send_input.assert_not_called()
            window.key_state.side_effect = None
            self.assertFalse(window.shortcut(project, (17,), 71))
            self.assertEqual([c.args[0] for c in window.send_input.call_args_list], [4, 2])

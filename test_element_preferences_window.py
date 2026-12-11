"""Settings window checks: the redesign must leave saved and imported profiles exactly as they were."""

from dataclasses import asdict, replace
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from element_assignments import DEFAULT, OFF, groups
from element_settings import JogResponse, MotionResponse, Preferences, apply_changes, read_settings, save_preferences

TK_AVAILABLE = sys.platform == "win32" or os.environ.get("NUDGE_TEST_VIRTUAL_X11") == "1"


def customised():
    """A profile that moves every setting away from its default."""
    assignments = {}
    for group in groups().values():
        actions = [action for action in group.actions if action != group.defaults.get(0)]
        index = next(iter(group.slots))
        if actions:
            assignments[group.key(index)] = actions[-1]
    bt = groups()["Color", "bt", "Tools"]
    assignments[bt.key(5)] = OFF
    return replace(
        Preferences(), screensaver=False, screensaver_pattern="code_rain", mf_color_offset=True, offset_speed=1.25,
        offset_ball_speed=0.3, resolve_fine=0.2, wipe_speed=2.0,
        resolve_knobs=MotionResponse(0.55, 0.1, 0.8, 2, True), resolve_rgb=MotionResponse(0.7, 0.2, 0.3, 1, False),
        resolve_balls=MotionResponse(1.5, 0.4, 0.2, 3, True), resolve_rings=MotionResponse(1, 0.85, 0.35, 0, False),
        resolve_ripple_balls=MotionResponse(0.9, 0, 0, 0, True), resolve_ripple_rings=MotionResponse(2, 1, 1, 1, False),
        ripple_fine=0.3, resolve_offset=MotionResponse(0.6, 0.6, 0.6, 6, True),
        jog=JogResponse(22, 12, 1.5, 0.5, 0.3, 4.0, 48, True), navigation=JogResponse(40, 20, 0.5, 1.0, 0.1, 1.0, 32, False),
        navigation_spacing=12, ripple_navigation=JogResponse(10, 5, 2.0, 0.0, 0.5, 8.0, 90, True),
        ripple_navigation_spacing=3, ripple_reframe_speed=2.5, reframe_speed=0.5, legacy_clip_at_playhead=True,
        mf_playback_shortcuts=False, tk_layout="baselight", capture_mode="stock", capture_fine=0.5,
        capture_knobs=MotionResponse(0.3, 0, 0, 0, False), capture_balls=MotionResponse(2, 0, 0, 0, True),
        capture_rings=MotionResponse(1, 1, 0, 0, False), capture_ripple_balls=MotionResponse(1, 0, 1, 0, False),
        capture_ripple_rings=MotionResponse(1, 0, 0, 4, False), feedback_hold=0.0, startup_animation=False,
        idle_minutes=5.0, standby_minutes=0.0, animation_speed=1.5, animation_gap=7, assignments=assignments,
        desk_order="kb,tk,mf,bt", readout_wheels=False, readout_contrast=False, readout_saturation=False,
        readout_hue=False, readout_reframe=False, readout_ofx=False, readout_curves=False, readout_balance=False,
        readout_hue_names=False, readout_kb=False, readout_reach="one", readout_sides="right",
        readout_labels="marker", readout_meters="grey", screensaver_signature=False, ofx_curated=False, ofx_auto=True,
        ofx_blend_last=False)


@unittest.skipUnless(TK_AVAILABLE, "needs a display with Tk")
class WindowCase(unittest.TestCase):
    def setUp(self):
        from element_preferences_window import PreferencesWindow
        self.environment = patch.dict(os.environ, NUDGE_NATIVE_FRAME="1")
        self.environment.start()
        self.devices = {"bt", "mf", "tk", "kb"}
        self.submitted = []
        self.window = PreferencesWindow(
            self.profile(), lambda changes, done: self.submitted.append(changes), "Nudge", Path("Nudge.ico"), Event(),
            devices=lambda: frozenset(self.devices), warp_shortcuts=True)
        self.window.root.withdraw()

    def profile(self):
        return Preferences()

    def tearDown(self):
        self.window.close()
        self.environment.stop()

    def visit_everything(self):
        window = self.window
        for page in window.all_nav():
            window.show_page(page)
            window.root.update_idletasks()
        for page in ("Grading", "Capture One"):
            if page in window.nav:
                for name in window.motion_groups("resolve" if page == "Grading" else "capture"):
                    window.goto(page, name)
        for choice in groups():
            if choice[0] in window.assignment_pages():
                window.goto("Assignments", choice=choice)
                window.root.update_idletasks()


class PreferencesWindowTests(WindowCase):
    def test_import_then_export_is_byte_identical(self):
        profile = read_settings(asdict(customised()))
        with tempfile.TemporaryDirectory() as temp:
            original, exported = Path(temp, "original.json"), Path(temp, "exported.json")
            save_preferences(original, profile)
            self.window.load_profile(json.loads(original.read_text(encoding="utf-8")))
            self.visit_everything()
            self.assertEqual(self.window.draft(), profile)
            save_preferences(exported, self.window.draft())
            self.assertEqual(exported.read_bytes(), original.read_bytes())

    def test_import_matches_the_stored_reader_for_old_and_partial_profiles(self):
        legacy = {"resolve_knobs": asdict(MotionResponse(0.4, 0.2, 0.1, 1, True)), "screensaver": False,
                  "jog": {"nudge_counts": 50}, "unknown": 3, "offset_speed": 99}
        self.window.load_profile(legacy)
        self.assertEqual(self.window.draft(), read_settings(legacy))
        self.assertEqual(self.window.draft().resolve_rgb, MotionResponse(0.4, 0.2, 0.1, 1, True))

    def test_apply_sends_only_what_changed(self):
        self.visit_everything()
        self.assertEqual(self.window.changes(), {})
        self.window.set_value("resolve_knobs.sensitivity", 0.55)
        self.window.set_assignment("Color/bt/Tools/0", "circle-window")
        self.window.apply()
        self.assertEqual(self.submitted, [{"resolve_knobs.sensitivity": 0.55,
                                           "assignments": {"Color/bt/Tools/0": "circle-window"}}])
        self.assertEqual(apply_changes(Preferences(), self.submitted[0]).resolve_knobs.sensitivity, 0.55)

    def test_discard_restores_the_applied_profile(self):
        self.window.set_value("jog.nudge_counts", 40)
        self.window.set_assignment("Edit/mf/Buttons/0", OFF)
        self.window.discard()
        self.assertEqual(self.window.changes(), {})

    def test_home_presets_match_grading_presets(self):
        from element_preferences_window import PRESETS
        self.window.show_page("Home")
        self.window.home_preset("resolve_rings", "Rings", "Fast sweep")
        rings = self.window.draft().resolve_rings
        self.assertEqual(replace(rings, inverted=False), PRESETS["Fast sweep"])
        self.window.goto("Grading", "Rings")
        self.window.use_preset(PRESETS["Precision"])
        self.assertEqual(replace(self.window.draft().resolve_rings, inverted=False), PRESETS["Precision"])

    def test_bank_reset_and_reset_all(self):
        window = self.window
        window.goto("Assignments", choice=("Color", "kb", "Primary A"))
        window.set_assignment("Color/kb/Primary A/3", "b:0", refresh=True)
        window.set_assignment("Color/bt/Tools/0", "tracker")
        window.reset_page()
        self.assertEqual(window.assignments, {"Color/bt/Tools/0": "tracker"})
        window.set_value("tk_layout", "baselight")
        with patch("element_preferences_window.messagebox.askyesno", return_value=True):
            window.reset_all_assignments()
        self.assertEqual(window.assignments, {})
        self.assertEqual(window.parse("tk_layout"), "standard")

    def test_every_slot_offers_default_and_its_actions(self):
        window = self.window
        for group in groups().values():
            for index in group.slots:
                options = dict((action, label) for label, action in window.slot_options(group, index))
                self.assertIn(DEFAULT, options)
                self.assertTrue(set(group.actions) <= set(options))

    def test_search_reaches_every_entry(self):
        window = self.window
        for entry in window.search_index():
            target = entry[3]
            if target[0] in ("import", "export"):
                continue
            window.goto(*target)
            if target[2]:
                self.assertIn(target[2], window.row_widgets, target)
        self.assertEqual(window.changes(), {})

    def test_changed_list_covers_settings_and_assignments(self):
        self.window.load_profile(asdict(customised()))
        rows = self.window.changed_settings()
        self.assertGreaterEqual(len(rows), len(customised().assignments))
        for row in rows:
            self.window.goto(*row[4])

    def test_ripple_only_hides_displays_and_keeps_values(self):
        window = self.window
        window.set_value("resolve_balls.sensitivity", 2)
        self.devices.clear()
        self.devices.add("ripple")
        self.assertTrue(window.refresh_devices())
        self.assertFalse(window.nav["Displays"][0].master.winfo_manager())
        self.visit_everything()
        self.assertEqual(window.changes(), {"resolve_balls.sensitivity": 2.0})


class DeskAndReadoutTests(WindowCase):
    def find_desk(self, widget):
        import tkinter
        for child in widget.winfo_children():
            if isinstance(child, tkinter.Canvas) and child.bind("<B1-Motion>"):
                return child
            found = self.find_desk(child)
            if found is not None:
                return found
        return None

    def test_dragging_a_panel_on_home_sets_desk_order(self):
        window = self.window
        window.root.deiconify()
        window.show_page("Home")
        window.root.update()
        desk = self.find_desk(window.root)
        self.assertIsNotNone(desk)
        left, top, right, bottom = desk.bbox(desk.find_withtag("kb")[0])
        x, y = (left + right) // 2, (top + bottom) // 2
        desk.event_generate("<ButtonPress-1>", x=x, y=y)
        for step in range(x, 0, -20):
            desk.event_generate("<B1-Motion>", x=step, y=y)
        desk.event_generate("<ButtonRelease-1>", x=1, y=y)
        self.assertEqual(window.draft().desk_order, "kb,bt,mf,tk")

    def test_click_without_drag_opens_assignments(self):
        window = self.window
        window.root.deiconify()
        window.show_page("Home")
        window.root.update()
        desk = self.find_desk(window.root)
        left, top, right, bottom = desk.bbox(desk.find_withtag("tk")[0])
        desk.event_generate("<ButtonPress-1>", x=left + 5, y=top + 5)
        desk.event_generate("<ButtonRelease-1>", x=left + 5, y=top + 5)
        self.assertEqual(window.page, "Assignments")
        self.assertEqual(window.draft().desk_order, "bt,mf,tk,kb")

    def test_labels_only_hides_the_value_settings(self):
        window = self.window
        window.show_page("Displays")
        window.root.update()
        self.assertIn("feedback_hold", window.row_widgets)
        window.set_value("labels_only", True)
        window.show_page("Displays")
        window.root.update()
        self.assertIn("labels_only", window.row_widgets)
        self.assertNotIn("feedback_hold", window.row_widgets)
        self.assertNotIn("readout_layout", window.row_widgets)
        titles = {entry[0] for entry in window.search_index()}
        self.assertIn("Labels only", titles)
        self.assertNotIn("Reach", titles)
        self.assertEqual(window.changes(), {"labels_only": True})

    def test_readout_settings_are_searchable(self):
        titles = {entry[0] for entry in self.window.search_index()}
        for title in ("Wheels", "Tone curves", "Reach", "Sides", "Meter fill", "Name in corner"):
            self.assertIn(title, titles)


class CustomisedProfileWindowTests(WindowCase):
    def profile(self):
        return read_settings(asdict(customised()))

    def test_opening_a_customised_profile_changes_nothing(self):
        self.visit_everything()
        self.assertEqual(self.window.changes(), {})
        self.assertEqual(self.window.draft(), self.profile())
        for entry in self.window.search_index():
            if entry[3][0] not in ("import", "export"):
                self.window.goto(*entry[3])
        for row in self.window.changed_settings():
            self.window.goto(*row[4])
        self.assertEqual(self.window.changes(), {})

    def test_export_of_an_untouched_profile_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp:
            original, exported = Path(temp, "original.json"), Path(temp, "exported.json")
            save_preferences(original, self.profile())
            self.visit_everything()
            save_preferences(exported, self.window.draft())
            self.assertEqual(exported.read_bytes(), original.read_bytes())


@unittest.skipUnless(find_spec("tkinter"), "needs Tk")
class FramelessChoiceTests(unittest.TestCase):
    def test_native_frame_can_be_forced(self):
        from element_preferences_window import frameless_window
        with patch.dict(os.environ, NUDGE_NATIVE_FRAME="1"):
            self.assertFalse(frameless_window())
        with patch.dict(os.environ, {"NUDGE_NATIVE_FRAME": "", "NUDGE_FRAMELESS": "1"}):
            self.assertTrue(frameless_window())



class ScaledWindowTests(WindowCase):
    """Settings drawn for a display scaled to 150% (NUDGE_UI_SCALE stands in for Windows' DPI)."""

    def setUp(self):
        self.scale = patch.dict(os.environ, NUDGE_UI_SCALE="1.5")
        self.scale.start()
        super().setUp()

    def tearDown(self):
        super().tearDown()
        self.scale.stop()

    def test_layout_and_images_follow_the_display_scale(self):
        import element_preferences_window as window
        self.assertEqual(window.SCALE, 1.5)
        self.assertEqual(window.px(208), 312)
        self.assertEqual(window.px((14, 4)), (21, 6))
        self.assertEqual(int(self.window.rail["width"]), 312)
        self.assertEqual(self.window.img("home-ink").width(), 24)


@unittest.skipUnless(TK_AVAILABLE, "needs a display with Tk")
class WindowDragTests(WindowCase):
    def test_title_drag_moves_the_window_inside_tk(self):
        """1.3.0 handed the drag to Windows from inside a Tk callback, which crashed on some setups."""
        import element_preferences_window as window
        self.assertFalse(hasattr(window.WindowsChrome, "drag"))
        self.window.frameless = True
        self.window.root.geometry("+100+100")
        self.window.root.update()
        start_x, start_y = self.window.root.winfo_x(), self.window.root.winfo_y()

        class Event:
            def __init__(self, x, y):
                self.x_root, self.y_root = x, y

        self.window.start_move(Event(start_x + 50, start_y + 10))
        self.window.move(Event(start_x + 90, start_y + 40))
        self.assertIn(f"+{start_x + 40}+{start_y + 30}", self.window.root.geometry())

if __name__ == "__main__":
    unittest.main()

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
        offset_ball_speed=0.3, resolve_fine=0.2, wipe_speed=2.0, theatre_mode=True,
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
            devices=lambda: frozenset(self.devices), warp_shortcuts=True, live_calibration=True)
        self.window.root.withdraw()
        self.window.root.update_idletasks()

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


class SettingsMotionTests(WindowCase):
    def setUp(self):
        super().setUp()
        self.window.motion.enabled = True
        self.window.root.attributes("-alpha", 0.0)
        self.window.root.deiconify()
        self.window.show_page("Grading")
        self.window.root.update()

    def test_wheel_over_value_navigates_without_editing_and_fitted_pages_stay_put(self):
        from element_preferences_window import px
        w = self.window
        w.root.minsize(1, 1)
        w.root.geometry(f"{px(1180)}x{px(400)}+20000+20000")
        w.root.update()
        row = w.row_widgets["resolve_knobs.sensitivity"]
        entry, = row.grid_slaves(row=0, column=4)
        self.assertLess(w.scroll.yview()[1], 1)
        for control in (entry, row.slider):
            w.scroll.yview_moveto(0)
            for _ in range(4):
                control.event_generate("<MouseWheel>", delta=-30)
            self.assertAlmostEqual(w.scroll.canvasy(0), px(42), delta=1)
            control.event_generate("<MouseWheel>", delta=120)
            self.assertEqual(w.scroll.canvasy(0), 0)
        self.assertEqual(w.changes(), {})
        w.root.geometry(f"{px(1180)}x{w.body.winfo_reqheight() + px(500)}+20000+20000")
        w.root.update()
        self.assertEqual(w.scroll.yview(), (0, 1))
        for delta in (120, -120):
            w.body.event_generate("<MouseWheel>", delta=delta)
            self.assertEqual(w.scroll.canvasy(0), 0)

    def test_assignment_sections_scroll_only_the_choices(self):
        from element_preferences_window import px
        w = self.window
        w.root.geometry(f"{px(860)}x{px(660)}+20000+20000")
        w.goto("Assignments", choice=("Color", "bt", "Tools"))
        w.root.update()

        def choices(parent):
            for child in parent.winfo_children():
                if getattr(child, "assignment_choices", False):
                    yield child
                yield from choices(child)

        canvas, = choices(w.body)
        listing, = canvas.winfo_children()
        heading = next(child for child in listing.winfo_children() if not child["cursor"])
        self.assertLess(canvas.yview()[1], 1)
        page = w.scroll.yview()
        heading.event_generate("<MouseWheel>", delta=-120)
        self.assertGreater(canvas.yview()[0], 0)
        canvas.yview_moveto(1)
        listing.event_generate("<MouseWheel>", delta=-120)
        self.assertEqual(w.scroll.yview(), page)
        self.assertEqual(w.changes(), {})

    def test_preset_value_is_immediate_and_direct_input_takes_over(self):
        from element_preferences_window import PRESETS
        w = self.window
        slider = w.row_widgets["resolve_knobs.sensitivity"].slider
        start = slider.shown
        w.use_preset(PRESETS["Precision"])
        self.assertEqual(w.parse(slider.key), PRESETS["Precision"].sensitivity)
        self.assertEqual(slider.shown, start)
        self.assertIn((slider, "glide"), w.motion.active)
        slider.nudge(1)
        self.assertEqual(slider.shown, w.parse(slider.key))
        self.assertNotIn((slider, "glide"), w.motion.active)
        self.assertEqual(self.submitted, [])

    def test_switch_reversal_and_fast_page_changes_leave_no_late_jobs(self):
        import element_preferences_window as ui
        w = self.window
        key = "resolve_knobs.inverted"
        switch = w.row_widgets[key].grid_slaves(row=0, column=3)[0]
        w.set_value(key, True)
        self.assertTrue(w.parse(key))
        w.set_value(key, False)
        self.assertEqual(switch.position, 0)
        self.assertEqual(str(switch.cget("image")), str(w.img("toggle-off")))
        w.set_value(key, True)
        w.show_page("Displays")
        w.show_page("Edit")
        w.root.after(280, w.root.quit)
        w.root.mainloop()
        self.assertEqual(w.title["fg"], ui.INK)
        self.assertEqual(w.nav["Edit"][1]["bg"], ui.ACCENT)
        self.assertFalse(w.motion.active)
        self.assertIsNone(w.motion.job)
        w.show_page("Home")
        w.close()
        self.assertIsNone(w.motion.job)
        self.assertFalse(w.motion.active)

    def test_reduced_motion_settles_without_timers(self):
        w = self.window
        w.motion.stop()
        w.motion.enabled = False
        w.show_page("Edit")
        w.show_page("Grading")
        slider = w.row_widgets["resolve_knobs.sensitivity"].slider
        slider.glide_to(0.7)
        self.assertEqual(slider.shown, 0.7)
        w.set_value("resolve_knobs.inverted", True)
        self.assertFalse(w.motion.active)
        self.assertIsNone(w.motion.job)
        self.assertEqual(w.bar.winfo_manager(), "place")
        w.discard()
        self.assertFalse(w.bar.winfo_manager())


class SignatureWindowTests(WindowCase):
    def test_custom_layout_edits_physical_displays_and_keeps_shared_name(self):
        from element_brand import SCREEN_KEYS
        window = self.window
        previews = []
        window.preview = lambda options, replay: previews.append(options)
        window.show_page("Displays")
        window.set_value("brand_text", "Studio")
        window.set_value("brand_spread", "custom")
        for index, key in enumerate(SCREEN_KEYS.values()):
            window.set_value(key, str(index))
        window.set_value("brand_mf_left_tagline", "Left")
        window.set_value("desk_order", "kb,tk,mf,bt")
        window.test_brand()
        self.assertEqual(previews[-1]["brand_mf_right"], "2")
        self.assertEqual(previews[-1]["brand_mf_left_tagline"], "Left")
        self.assertEqual(previews[-1]["desk_order"], "kb,tk,mf,bt")
        window.set_value("brand_spread", "fill")
        self.assertEqual(window.parse("brand_text"), "Studio")
        window.set_value("brand_spread", "custom")
        self.assertEqual(read_settings(asdict(window.draft())).brand_mf_left, "1")
        window.reset_page()
        self.assertTrue(all(not window.parse(k) for k in SCREEN_KEYS.values()))
        self.assertEqual(window.parse("brand_spread"), "desk")

    def test_fast_choices_keep_buttons_and_show_only_latest_draft(self):
        window = self.window
        previews = []
        window.preview = lambda options, replay: previews.append((options, replay))
        window.show_page("Displays")
        window.set_value("brand_text", "STUDIO")
        window.test_brand()
        frame = window.row_widgets["brand_style"]
        holder = frame.grid_slaves(row=1, column=1)[0]
        buttons = holder.winfo_children()[0].winfo_children()
        for style in ("junk", "inverted", "solid", "on_static", "wide", "shimmer") * 8:
            window.set_value("brand_style", style)
        self.assertTrue(all(b.winfo_exists() for b in buttons))
        self.assertEqual([b["text"] for b in buttons if b.selected], ["Shimmer"])
        self.assertEqual(len(previews), 1)
        window.root.after(140, window.root.quit)
        window.root.mainloop()
        self.assertEqual([replay for _, replay in previews], [True, False])
        self.assertEqual(previews[-1][0]["brand_style"], "shimmer")
        self.assertEqual(self.submitted, [])

    def test_replay_navigation_and_close_cancel_stale_previews(self):
        window = self.window
        previews = []
        window.preview = lambda options, replay: previews.append((options, replay))
        window.show_page("Displays")
        window.set_value("brand_text", "TEST")
        window.test_brand()
        window.set_value("brand_style", "wide")
        self.assertIsNotNone(window.preview_job)
        window.test_brand()
        self.assertIsNone(window.preview_job)
        window.set_value("brand_style", "shimmer")
        window.show_page("Grading")
        self.assertIsNone(window.preview_job)
        window.show_page("Displays")
        window.set_value("brand_style", "solid")
        window.close()
        self.assertIsNone(window.preview_job)
        self.assertFalse(window.draft_traces)
        self.assertEqual([replay for _, replay in previews], [True, True])


class PersonalisationWindowTests(WindowCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows Mf cursor")
    def test_cursor_feel_is_a_home_choice_and_only_changes_mouse_response(self):
        w = self.window
        w.show_page("Home")
        self.assertIn("mf_cursor_feel", w.row_widgets)
        self.assertEqual(w.variables["mf_cursor_feel"].get(), "Precision")
        w.set_value("mf_cursor_feel", "classic")
        self.assertEqual(w.changes(), {"mf_cursor_feel": "classic"})
        self.assertTrue(any(row[-1] == ("Home", None, "mf_cursor_feel") for row in w.changed_settings()))
        self.assertTrue(any(row[3] == ("Home", None, "mf_cursor_feel") for row in w.search_index()))
        w.discard()
        self.assertEqual(w.parse("mf_cursor_feel"), "precision")

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_kb_ofx_chip_opens_editor_and_follows_until_a_knob_is_selected(self):
        import tkinter as tk
        from test_element_ofx import snapshot
        from element_ofx import LayoutHistory, parse_snapshot
        w = self.window
        history = LayoutHistory()
        w.fx_history = lambda: history

        def find(kind, text):
            stack = [w.body]
            while stack:
                widget = stack.pop()
                if isinstance(widget, kind) and widget.cget("text").strip().startswith(text):
                    return widget
                stack.extend(widget.winfo_children())
            self.fail(f"Missing {text}")

        origin = ("Color", "kb", "Primary B")
        w.goto("Assignments", choice=origin)
        chip = find(tk.Label, "OFX")
        chip.event_generate("<Button-1>")
        self.assertEqual(w.page, "Resolve OFX")
        self.assertEqual(w.fx_group.title, "Gaussian Blur")
        self.assertEqual(w.fx_group.preview[0], "Strength")
        self.assertGreater(len(w.fx_group.actions), 1)
        find(tk.Menubutton, "Gaussian Blur")
        find(tk.Button, "Missing effect?").invoke()
        find(tk.Label, "Select a node with an effect")
        find(tk.Menubutton, "Assign FX page button")
        history = history.observed(parse_snapshot(snapshot("Vignette")), None)
        w.refresh_fx_history()
        self.assertEqual(w.fx_group.title, "Vignette")
        history = history.observed(parse_snapshot(snapshot("Glow")), None)
        w.refresh_fx_history()
        self.assertEqual(w.fx_group.title, "Glow")
        self.assertGreater(w.fx_group.page_count, 1)
        w.select_slot("OFX/kb/Glow", 1)
        history = history.observed(parse_snapshot(snapshot("Gaussian Blur")), None)
        w.refresh_fx_history()
        self.assertEqual(w.fx_group.title, "Glow")
        picker = find(tk.Menubutton, "Glow")
        menu = picker.nametowidget(picker.cget("menu"))
        menu.tk.call(menu.cget("postcommand"))
        self.assertIn("Latest", menu.entrycget(0, "label"))
        self.assertIn("Vignette", menu.entrycget(2, "label"))
        menu.invoke(2)
        self.assertEqual(w.fx_group.title, "Vignette")
        w.refresh_fx_history()
        self.assertEqual(w.fx_group.title, "Vignette")
        w.goto("Assignments")
        self.assertEqual(w.assignment_choice, origin)
        w.goto("Resolve OFX")
        self.assertEqual(w.fx_group.title, "Gaussian Blur")
        self.assertFalse(w.changes())
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_compressor_ready_offline_and_page_button_assigns_here(self):
        import tkinter as tk
        w = self.window
        original = {"OFX/bt/Glow/0": "toggle|Secondary Glow/Add Secondary Glow",
                    "Color/bt/Tools/2": "custom:0:37:Prev Frame",
                    "Global/bt/Warp shortcut/1": "warp"}
        w.set_value("assignments", original)
        w.show_effect("Color Compressor")
        self.assertEqual([w.fx_group.preview[i] for i in range(3)], ["Hue", "Saturation", "Luminance"])
        stack = [w.body]
        while stack:
            widget = stack.pop()
            if isinstance(widget, tk.Menubutton) and widget.cget("text").startswith("Assign FX page button"):
                menu = widget.nametowidget(widget.cget("menu"))
                for i in (0, 1, 2):
                    self.assertEqual(str(menu.entrycget(i, "state")), "disabled")
                menu.invoke(4)
                break
            stack.extend(widget.winfo_children())
        else:
            self.fail("No direct Bt selector")
        self.assertEqual(w.page, "Resolve OFX")
        self.assertEqual(w.fx_group.title, "Color Compressor")
        self.assertEqual(w.draft().assignments, {**original, "Color/bt/Tools/4": "ofx-knobs"})
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_kb_ofx_search_preserves_existing_blur_and_bt_assignments(self):
        from test_element_ofx import snapshot
        from element_ofx import LayoutHistory, parse_snapshot
        w = self.window
        history = LayoutHistory()
        w.fx_history = lambda: history
        original = {"Color/kb/OFX/0": OFF, "Color/kb/OFX/5": "strength", "Color/bt/Keys/4": "ofx-knobs"}
        w.set_value("assignments", original)
        target = next(item[3] for item in w.search_index() if item[0] == "Kb OFX")
        w.goto(*target)
        self.assertEqual(w.page, "Resolve OFX")
        self.assertEqual(w.fx_group.preview[5], "Strength")
        self.assertGreater(len(w.fx_group.actions), 1)
        w.fx_pin(w.fx_group, "slider|Strength", 3)
        self.assertEqual(w.fx_group.preview[3], "Strength")
        offline = w.draft()
        history = history.observed(parse_snapshot(snapshot("Gaussian Blur")), None)
        w.goto("Resolve OFX")
        self.assertEqual(w.fx_group.preview[3], "Strength")
        self.assertEqual(w.draft(), offline)
        w.reset_page()
        self.assertEqual(w.fx_group.preview[5], "Strength")
        self.assertEqual(w.draft().assignments, original)
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_ofx_snapshot_pin_move_apply_and_scoped_reset(self):
        from test_element_ofx import snapshot
        from element_ofx import LayoutHistory, parse_snapshot
        history = LayoutHistory().observed(parse_snapshot(snapshot("Glow")), None)
        w = self.window
        w.fx_history = lambda: history
        w.goto("Resolve OFX")
        group = w.fx_group
        self.assertEqual(group.title, "Glow")
        action = list(group.actions)[-1]
        w.set_assignment(group.key(1), action, refresh=True)
        w.set_assignment(group.key(4), action, refresh=True)
        self.assertEqual(w.draft().assignments, {group.key(4): action})
        self.assertNotEqual(w.fx_group.preview[4], group.preview[4])
        history = history.observed(parse_snapshot(snapshot("Vignette")), None)
        w.show_effect()
        self.assertEqual(w.fx_group.title, "Vignette")
        w.set_assignment(w.fx_group.key(0), list(w.fx_group.actions)[-1], refresh=True)
        w.reset_page()
        self.assertEqual(w.draft().assignments, {group.key(4): action})
        history = LayoutHistory()
        w.goto("Home")
        w.goto(*w.changed_settings()[0][-1])
        self.assertEqual(w.fx_group.rows[4], action)
        self.assertTrue(w.slot_label(w.fx_group, 4)[1])
        w.reset_page()
        self.assertFalse(w.changes())
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_later_page_tune_pin_and_offline_reset_are_independent(self):
        import tkinter as tk
        from test_element_ofx import snapshot
        from element_ofx import LayoutHistory, parse_snapshot
        from element_assignments import fx_tune_key
        w = self.window
        history = LayoutHistory().observed(parse_snapshot(snapshot("Glow")), None)
        w.fx_history = lambda: history
        w.goto("Resolve OFX")
        row = "slider|Advanced Controls/Source Recovery"
        key = fx_tune_key("Glow", row)
        page, index = w.fx_group.locations[row]
        self.assertGreater(page, 0)

        def find(parent, kind, text):
            for widget in parent.winfo_children():
                if isinstance(widget, kind) and widget.cget("text").strip().startswith(text):
                    return widget
                if found := find(widget, kind, text):
                    return found

        def choose(text, entry):
            picker = find(w.body, tk.Menubutton, text)
            self.assertIsNotNone(picker, text)
            menu = picker.nametowidget(picker.cget("menu"))
            item = next(i for i in range(menu.index("end") + 1) if menu.entrycget(i, "label").startswith(entry))
            menu.invoke(item)

        for _ in range(page):
            find(w.body, tk.Button, "›").invoke()
        self.assertEqual(w.fx_group.rows[index], row)
        w.select_slot("OFX/kb/Glow", index)
        choose("1×", "0.5×")
        self.assertEqual(w.draft().assignments, {key: "0.5"})
        self.assertEqual(w.fx_group.page_index, page)
        w.goto(*w.changed_settings()[0][-1])
        self.assertEqual(w.fx_group.page_index, page)
        choose("Pin to page 1", "Knob 2 ")
        self.assertEqual(w.fx_group.page_index, 0)
        self.assertEqual(w.draft().assignments, {key: "0.5", "OFX/kb/Glow/1": row})
        self.assertIsNotNone(find(w.body, tk.Menubutton, "0.5×"))
        w.reset_page()
        self.assertEqual(w.draft().assignments, {key: "0.5"})
        history = LayoutHistory()
        w.show_effect()
        choose("Reset tuning", "Reset Advanced Controls/Source Recovery")
        self.assertFalse(w.changes())
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_bt_switch_picker_protects_reserved_buttons_and_survives_kb_reset(self):
        import tkinter as tk
        from test_element_ofx import snapshot
        from element_ofx import LayoutHistory, parse_snapshot
        w = self.window
        history = LayoutHistory().observed(parse_snapshot(snapshot("Glow")), None)
        w.fx_history = lambda: history
        original = {"Color/bt/Tools/0": "ofx-knobs", "Global/bt/Warp shortcut/1": "warp"}
        w.set_value("assignments", original)
        row = "toggle|Secondary Glow/Add Secondary Glow"
        w.show_effect("Glow", row)

        def menu(text):
            stack = [w.body]
            while stack:
                widget = stack.pop()
                if isinstance(widget, tk.Menubutton) and widget.cget("text").startswith(text):
                    return widget.nametowidget(widget.cget("menu"))
                stack.extend(widget.winfo_children())
            self.fail(f"Missing picker: {text}")

        initial = menu("Assign Bt button")
        for i in (0, 1):
            self.assertEqual(str(initial.entrycget(i, "state")), "disabled")
        initial.invoke(11)
        self.assertEqual(w.draft().assignments, {**original, "OFX/bt/Glow/11": row})
        menu("Bt button 12").invoke(3)  # first choice now removes the assignment
        w.set_assignment("OFX/kb/Glow/4", row, refresh=True)
        self.assertEqual(w.draft().assignments, {**original, "OFX/bt/Glow/2": row, "OFX/kb/Glow/4": row})
        w.reset_page()
        self.assertEqual(w.draft().assignments, {**original, "OFX/bt/Glow/2": row})
        history = LayoutHistory()
        w.show_effect()
        menu("Bt switches").invoke(0)
        self.assertEqual(w.draft().assignments, original)
        self.assertFalse(self.submitted)

    def test_recorded_key_and_assignment_review(self):
        from types import SimpleNamespace
        from element_preferences_window import recorded_key
        from element_keys import make_custom
        key = recorded_key(SimpleNamespace(state=0x20005, keycode=76))
        self.assertEqual(key, (7, 76))
        self.assertEqual(recorded_key(SimpleNamespace(state=0x102, keycode=76)), (0, 76))
        self.assertIsNone(recorded_key(SimpleNamespace(state=0x20000, keycode=115)))
        self.window.set_assignment("Edit/mf/Buttons/1", make_custom(*key, "Cut"))
        self.assertIn("Cut · Ctrl+Alt+Shift+L", [row[2] for row in self.window.changed_settings()])

    def widget(self, kind, text=None):
        search = [self.window.dialog]
        while search:
            item = search.pop()
            if item.winfo_class() == kind and (text is None or item.cget("text") == text):
                return item
            search.extend(item.winfo_children())
        self.fail(f"Missing {kind} {text}")

    def test_shortcut_label_staged_then_bank_reset(self):
        w = self.window
        group = groups()["Color", "bt", "Tools"]
        w.goto("Assignments", choice=("Color", "bt", "Tools"))
        w.set_assignment(group.key(1), "custom:1:71:Old")
        w.shortcut_dialog(group, 1)
        self.widget("Label", "Ctrl+G")
        entry = self.widget("Entry")
        entry.delete(0, "end")
        entry.insert(0, "My Grade")
        self.widget("Button", "Use shortcut").invoke()
        self.assertIsNone(w.dialog)
        self.assertEqual(w.draft().assignments[group.key(1)], "custom:1:71:My Grade")
        w.reset_page()
        self.assertEqual(w.changes(), {})
        self.assertEqual(self.submitted, [])

    def test_calibration_draft_retry_disconnect_and_cancel(self):
        w = self.window
        w.goto("Grading", "RGB LGG")
        w.calibration_dialog("resolve_rgb")
        first = w.calibration
        self.widget("Button", "Start again").invoke()
        self.assertIsNot(w.calibration, first)
        c = w.calibration
        for i in range(3):
            c.feed("kb", {"deltas": (6,)}, 1, c.start + i)
        c.snapshot(c.start + 3)
        self.widget("Radiobutton", "Normal").invoke()
        self.widget("Button", "Use setting").invoke()
        self.assertIsNone(w.calibration)
        self.assertEqual(w.changes(), {"resolve_rgb.sensitivity": 0.5})
        w.goto("Edit")
        w.calibration_dialog("jog")
        self.widget("Button", "Cancel").invoke()
        w.calibration_dialog("jog")
        self.devices.remove("mf")
        w.refresh_devices()
        self.assertIsNone(w.dialog)
        self.assertIsNone(w.calibration)
        self.assertEqual(w.changes(), {"resolve_rgb.sensitivity": 0.5})
        self.assertEqual(self.submitted, [])
        w.discard()
        self.assertEqual(w.changes(), {})


class PreferencesWindowTests(WindowCase):
    def test_close_cancels_pending_one_shot_callbacks(self):
        root = self.window.root
        job = root.after(10000, lambda: None)
        self.window.close()
        self.assertNotIn(job, root.tk.splitlist(root.tk.call("after", "info")))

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

    def test_shortcuts_survive_export_import_apply_and_startup(self):
        from element_settings import load_preferences
        w = self.window
        old = {"Edit/bt/Buttons/11": "custom:5:71:Old Grade", "Color/mf/Shortcuts/2": "custom:1:71:Go:Grade",
               "Color/kb/Primary A/0": "2", "OFX/kb/Gaussian Blur/1": "slider|Strength"}
        w.load_profile({"assignments": old})
        saved = {**old, "Edit/mf/Buttons/0": "custom:0:37:Prev Frame", "Edit/mf/Buttons/1": "custom:0:39:Next Frame"}
        for slot, action in saved.items():
            if slot not in old:
                w.set_assignment(slot, action)
        with tempfile.TemporaryDirectory() as temp:
            exported, startup = Path(temp, "profile.json"), Path(temp, "screens.json")
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(exported)):
                w.export_profile()
            self.assertEqual(load_preferences(exported).assignments, saved)
            w.set_value("assignments", {})
            with patch("tkinter.filedialog.askopenfilename", return_value=str(exported)):
                w.import_profile()
            self.assertEqual(w.draft().assignments, saved)
            self.assertFalse(self.submitted)
            w.apply()
            save_preferences(startup, apply_changes(self.profile(), self.submitted[0]))
            self.assertEqual(load_preferences(startup).assignments, saved)
            self.assertEqual(startup.read_bytes(), exported.read_bytes())

    def test_import_matches_the_stored_reader_for_old_and_partial_profiles(self):
        legacy = {"resolve_knobs": asdict(MotionResponse(0.4, 0.2, 0.1, 1, True)), "screensaver": False,
                  "jog": {"nudge_counts": 50}, "unknown": 3, "offset_speed": 99}
        self.window.load_profile(legacy)
        self.assertEqual(self.window.draft(), read_settings(dict(legacy, ofx_auto=False, palette_follow="off")))
        self.assertNotIn("palette_follow", legacy)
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

    @unittest.skipUnless(sys.platform == "win32", "Windows Resolve assignments")
    def test_mf_dot_selection_rgb_choices_and_theatre_toggle(self):
        w = self.window
        w.goto("Assignments", choice=("Edit", "mf", "Buttons"))
        w.panel_pressed("mf", 20)
        w.take_presses()
        self.assertEqual(w.assignment_choice, ("Edit", "mf", "Reset buttons"))
        self.assertEqual(w.assignment_slot["Edit/mf/Reset buttons"], 20)
        w.set_assignment("Edit/mf/Reset buttons/20", "mouse-left", refresh=True)
        w.goto("Assignments", choice=("Color", "kb", "RGB LGG"))
        w.set_assignment("Color/kb/RGB LGG/9", "a:2", refresh=True)
        w.set_assignment("Color/kb/RGB LGG/10", "hdr-black-offset", refresh=True)
        w.goto("Grading", "RGB LGG")
        w.set_value("resolve_rgb.sensitivity", .01)
        w.goto("Displays")
        self.assertIn("theatre_mode", w.row_widgets)
        w.set_value("theatre_mode", True)
        self.assertTrue(w.draft().theatre_mode)
        self.assertEqual(w.draft().resolve_rgb.sensitivity, .01)
        self.assertEqual(len(w.draft().assignments), 3)
        w.reset_page()
        self.assertFalse(w.draft().theatre_mode)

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
    def test_opening_height_fits_home_or_uses_the_available_height(self):
        w = self.window
        # WindowCase withdraws the window before Tk delivers the final canvas resize.
        w.root.attributes("-alpha", 0.0)
        w.root.deiconify()
        w.root.update()
        self.assertLessEqual(w.root.winfo_height(), w.height_limit)
        if w.root.winfo_height() < w.height_limit:
            self.assertLessEqual(w.body.winfo_reqheight(), w.scroll.winfo_height())
            self.assertEqual(w.scroll.yview(), (0.0, 1.0))

    def test_manual_resize_survives_navigation_and_footer_follows_apply(self):
        from element_preferences_window import px
        w = self.window
        w.root.geometry(f"{px(1180)}x{px(660)}+20000+20000")
        w.root.deiconify()
        w.root.update()
        height = w.root.winfo_height()
        w.show_page("Displays")
        w.root.update_idletasks()
        self.assertEqual(w.root.winfo_height(), height)
        self.assertLess(w.scroll.yview()[1], 1)
        hidden = int(w.scroll["scrollregion"].split()[-1])
        w.show_bar("Test", True)
        w.root.update_idletasks()
        self.assertGreater(int(w.scroll["scrollregion"].split()[-1]), hidden)
        w.bar.place_forget()
        w.root.update_idletasks()
        self.assertEqual(int(w.scroll["scrollregion"].split()[-1]), hidden)

    def test_narrow_desk_and_assignment_grid_fit_after_resize(self):
        from element_preferences_window import px
        w = self.window
        w.root.geometry(f"{px(860)}x{px(710)}+20000+20000")
        w.root.deiconify()
        w.show_page("Home")
        w.root.update()
        desk = self.find_desk(w.body)
        self.assertLessEqual(desk.bbox("ripple")[2], desk.winfo_width())
        w.goto("Assignments", choice=("Color", "kb", "Primary A"))
        for width in (860, 1190, 860):
            w.root.geometry(f"{px(width)}x{px(710)}+20000+20000")
            w.root.update()
            band = w.body.winfo_children()[1]
            grid, inspector = band.winfo_children()
            self.assertLessEqual(grid.winfo_reqwidth(), grid.winfo_width())
            self.assertEqual(inspector.winfo_y() > grid.winfo_y(), width == 860)
        self.assertEqual(w.changes(), {})

    @unittest.skipUnless(sys.platform == "win32", "Windows OFX Settings")
    def test_ofx_short_names_keep_ambiguous_paths_and_searchable_parents(self):
        import tkinter as tk
        from element_ofx import LayoutHistory, parse_snapshot
        from test_element_ofx import snapshot
        w = self.window
        history = LayoutHistory().observed(parse_snapshot(snapshot("Glow")), None)
        w.fx_history = lambda: history
        w.show_effect("Glow", 0)

        def find(parent, kind):
            for widget in parent.winfo_children():
                if isinstance(widget, kind):
                    yield widget
                yield from find(widget, kind)

        def labels():
            return {widget.cget("text").strip() for widget in find(w.body, tk.Label)}

        self.assertIn("Source Recovery", labels())
        self.assertIn("Secondary Glow/Gain", labels())
        self.assertIn("Color and Composite/Gain", labels())
        next(find(w.body, tk.Entry)).insert(0, "Advanced Controls")
        self.assertIn("Source Recovery", labels())
        self.assertNotIn("Secondary Glow/Gain", labels())
        self.assertFalse(w.changes())

    def test_preview_follows_desk_and_readout_rules_without_applying(self):
        w = self.window
        w.show_page("Displays")

        def tiles():
            return {tile.itemcget("panel", "text"): tile.itemcget("picture", "text")
                    for tile in w.preview_tiles if tile.find_withtag("picture")}

        self.assertEqual(tiles(), {"Bt": "Balance", "Mf": "Values", "Kb": "Curve"})
        w.sample_control = "Gain"
        w.show_page("Displays")
        self.assertEqual(tiles(), {"Bt": "Balance", "Mf": "Curve", "Kb": "Values"})
        self.assertEqual(w.changes(), {})
        w.set_value("readout_layout", "fixed")
        self.assertEqual(tiles(), {"Bt": "Values", "Mf": "Curve"})
        w.set_value("desk_order", "kb,tk,mf,bt")
        self.assertEqual([t.itemcget("panel", "text") for t in w.preview_tiles], ["Kb", "Tk", "Mf", "Bt"])
        w.set_value("readout_numbers", "tk")
        self.assertEqual(tiles(), {"Mf": "Curve"})
        w.set_value("display_style", "classic")
        self.assertEqual(tiles(), {})
        w.set_value("display_style", "current")
        w.set_value("readout_curves", False)
        self.assertEqual(tiles(), {"Mf": "Balance"})
        w.set_value("labels_only", True)
        self.assertEqual(tiles(), {})
        w.set_value("labels_only", False)
        w.sample_control = "Contrast"
        w.show_page("Displays")
        self.assertEqual(tiles(), {"Tk": "Values"})
        w.set_value("feedback_hold", 0)
        self.assertEqual(tiles(), {})
        w.set_value("feedback_hold", 4)
        w.set_value("panel_focus", False)
        self.assertEqual(tiles(), {})
        self.assertFalse(self.submitted)

    @unittest.skipUnless(sys.platform == "win32", "Windows Extras")
    def test_home_map_opens_custom_slot_without_reassigning(self):
        import tkinter as tk
        w = self.window
        original = {"Color/bt/Tools/4": "ofx-knobs"}
        w.set_value("assignments", original)
        w.root.deiconify()
        w.root.update()

        def locations(parent):
            for child in parent.winfo_children():
                if isinstance(child, tk.Canvas) and child.bind("<Return>"):
                    yield child
                yield from locations(child)

        maps = list(locations(w.body))
        self.assertEqual(len(maps), 3)
        maps[-1].event_generate("<Button-1>")
        self.assertEqual(w.assignment_choice, ("Color", "bt", "Tools"))
        self.assertEqual(w.assignment_slot["Color/bt/Tools"], 4)
        self.assertEqual(w.draft().assignments, original)
        self.assertFalse(self.submitted)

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

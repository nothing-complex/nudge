import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from element_motion import MotionControls, response_gain
from element_settings import (MotionResponse, Preferences, apply_changes, load_preferences, save_preferences,
                              value_hold)


class ElementSettingsTests(unittest.TestCase):
    def test_theatre_slow_knobs_mixed_bank_and_mf_dots_roundtrip(self):
        from element_keys import make_custom
        assignments = {"Color/kb/RGB LGG/9": "a:2", "Color/kb/RGB LGG/10": "hdr-black-offset",
                       "Color/kb/RGB LGG/11": "b:2", "Edit/mf/Reset buttons/19": make_custom(0, 67, "Pointer"),
                       "Color/mf/Reset buttons/20": "mouse-right"}
        p = apply_changes(Preferences(), {"resolve_rgb.sensitivity": .01, "resolve_knobs.sensitivity": .03,
                                          "theatre_mode": True, "assignments": assignments})
        self.assertEqual((p.resolve_rgb.sensitivity, p.resolve_knobs.sensitivity), (.01, .03))
        self.assertTrue(p.theatre_mode)
        self.assertEqual(p.assignments, assignments)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            save_preferences(path, p)
            self.assertEqual(load_preferences(path), p)

    def test_import_and_startup_preserve_explicit_and_missing_choices(self):
        from element_settings import read_profile
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            self.assertTrue(load_preferences(path).ofx_auto)
            self.assertEqual(load_preferences(path).palette_follow, "hdr")
            for data, expected in [({}, (False, "off")), ({"ofx_auto": True}, (True, "off")),
                                   ({"palette_follow": "all"}, (False, "all")),
                                   ({"ofx_auto": False, "palette_follow": "hdr"}, (False, "hdr"))]:
                path.write_text(json.dumps(data), encoding="utf-8")
                imported = read_profile(data)
                self.assertEqual(imported, load_preferences(path))
                self.assertEqual((imported.ofx_auto, imported.palette_follow), expected)
                self.assertEqual(data, json.loads(path.read_text(encoding="utf-8")))

    def test_disabled_setting_survives_reload_and_can_be_reenabled(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings" / "screens.json"
            self.assertTrue(load_preferences(path).screensaver)
            save_preferences(path, Preferences(screensaver=False))
            self.assertFalse(load_preferences(path).screensaver)
            save_preferences(path, Preferences())
            self.assertTrue(load_preferences(path).screensaver)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_labels_only_round_trips_and_zeroes_the_value_hold(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            path.write_text('{"feedback_hold": 6}', encoding="utf-8")
            older = load_preferences(path)
            self.assertFalse(older.labels_only)
            self.assertEqual(value_hold(older), 6)
            save_preferences(path, replace(older, labels_only=True))
            labels = load_preferences(path)
            self.assertTrue(labels.labels_only)
            self.assertEqual(labels.feedback_hold, 6)  # kept for when Labels only goes off again
            self.assertEqual(value_hold(labels), 0)
            self.assertEqual(apply_changes(labels, {"labels_only": "yes"}), labels)

    def test_invalid_setting_falls_back_to_default(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            path.write_text(json.dumps({"screensaver": "false"}), encoding="utf-8")
            self.assertTrue(load_preferences(path).screensaver)
            path.write_bytes(b"\xff")
            self.assertTrue(load_preferences(path).screensaver)

    def test_old_settings_keep_screen_choice_and_new_values_round_trip(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "screens.json"
            path.write_text('{"screensaver": false}', encoding="utf-8")
            # An older settings file keeps the older behaviour of options whose new-install default changed.
            self.assertEqual(load_preferences(path), Preferences(screensaver=False, ofx_auto=False, palette_follow="off"))
            from element_patterns import DEFAULT_PATTERN
            self.assertEqual(load_preferences(path).screensaver_pattern, DEFAULT_PATTERN)
            configured = Preferences(screensaver=False, screensaver_pattern="code_rain",
                                     mf_color_offset=True, offset_speed=0.25)
            save_preferences(path, configured)
            self.assertEqual(load_preferences(path), configured)
            self.assertEqual(apply_changes(configured, {"screensaver_pattern": "unknown"}), configured)

    def test_profile_updates_only_changed_settings_and_serializes_nested_values(self):
        configured = Preferences(screensaver=False)
        changed = apply_changes(configured, {
            "resolve_balls.acceleration": 1.5, "resolve_balls.inverted": True, "jog.nudge_counts": 42,
            "resolve_rings.rolloff": float("nan"), "navigation_spacing": 3.3, "capture_mode": "stock",
        })
        self.assertFalse(changed.screensaver)
        self.assertEqual(changed.resolve_balls, MotionResponse(acceleration=1.5, inverted=True))
        self.assertEqual(changed.resolve_rings, MotionResponse())
        self.assertEqual((changed.jog.nudge_counts, changed.navigation_spacing, changed.capture_mode), (42, 8, "stock"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_preferences(path, changed)
            self.assertEqual(load_preferences(path), changed)

    def test_rolloff_reduces_fast_motion_and_deadzone_is_per_axis_and_gesture(self):
        response = MotionResponse(acceleration=1, rolloff=1, deadzone=3, inverted=True)
        linear = replace(response, rolloff=0)
        self.assertEqual(response_gain(100, response), response_gain(100, linear))
        self.assertLess(response_gain(1600, response), response_gain(1600, linear))
        motion = MotionControls("resolve")
        motion.apply_preferences(Preferences(resolve_balls=response))
        self.assertEqual(motion.move("tk", 0, 2, 1), 0)
        self.assertEqual(motion.move("tk", 1, 2, 1.01), 0)
        self.assertLess(motion.move("tk", 0, 2, 1.02), 0)
        self.assertEqual(motion.move("tk", 2, 2, 1.02), 2)
        self.assertEqual(motion.move("tk", 0, 2, 1.3), 0)

    def test_rgb_curve_inherits_legacy_knobs_and_then_tunes_independently(self):
        from element_settings import read_settings

        old = read_settings({"resolve_knobs": {"sensitivity": 0.75, "rolloff": 0.5}})
        self.assertEqual(old.resolve_rgb, old.resolve_knobs)
        tuned = apply_changes(old, {"resolve_rgb.sensitivity": 0.25, "resolve_rgb.rolloff": 0})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "rgb-profile.json"
            save_preferences(path, tuned)
            motion = MotionControls("resolve")
            motion.apply_preferences(load_preferences(path))
        self.assertEqual(motion.move("kb", 0, 4, 1, "rgb"), 1)
        self.assertAlmostEqual(motion.move("kb", 0, 4, 1), 4 * response_gain(160, old.resolve_knobs))

    def test_edit_jog_rolloff_preserves_the_nudge(self):
        from element_edit_controls import JogGesture
        tuned = apply_changes(Preferences(), {"jog.nudge_counts": 43, "jog.rolloff": 2})
        slower = JogGesture(1, 1.0, response=tuned.jog)
        fast = JogGesture(1, 1.0, response=replace(tuned.jog, rolloff=0))
        self.assertEqual(slower.turn(43, 1.05), 1)
        self.assertEqual(fast.turn(43, 1.05), 1)
        self.assertLess(slower.turn(190, 1.2), fast.turn(190, 1.2))
class RipplePreferencesTests(unittest.TestCase):
    def test_ripple_uses_independent_grading_and_navigation_curves(self):
        from element_settings import apply_changes, read_settings, trackball_preferences

        original = read_settings({"resolve_balls": {"sensitivity": 2}})
        self.assertEqual(original.resolve_ripple_balls.sensitivity, 1)
        original = apply_changes(original, {"resolve_ripple_balls.sensitivity": 1.5,
                                           "ripple_navigation.nudge_counts": 45})
        self.assertIs(trackball_preferences(original, {"tk"}), original)
        projected = trackball_preferences(original, {"ripple", "kb"})
        self.assertEqual(projected.resolve_balls.sensitivity, 1.5)
        self.assertEqual(projected.navigation.nudge_counts, 45)
        self.assertEqual(original.resolve_balls.sensitivity, 2)
        self.assertEqual(original.navigation.nudge_counts, 29)


class PackagedModulesTests(unittest.TestCase):
    def test_every_imported_module_ships_in_the_windows_package(self):
        import re
        from pathlib import Path
        root = Path(__file__).resolve().parent
        listed = set(re.findall(r"'([\w]+\.py)'", (root / "Package.ps1").read_text(encoding="utf-8")))
        imported = set()
        for path in listed:
            if (root / path).exists():
                imported |= {name + ".py" for name in re.findall(r"^\s*(?:from|import) (element_\w+)",
                                                                 (root / path).read_text(encoding="utf-8"), re.M)}
        missing = {name for name in imported - listed if not name.startswith("element_linux")}
        self.assertEqual(missing, set())


class TkAActionSettingTests(unittest.TestCase):
    def test_mf_cursor_feel_preserves_activation_and_roundtrips_classic(self):
        from element_settings import read_profile, apply_changes
        for mode in ("off", "outside", "on", "scroll"):
            p = read_profile({"mf_cursor": mode})
            self.assertEqual((p.mf_cursor, p.mf_cursor_feel), (mode, "precision"))
            classic = apply_changes(p, {"mf_cursor_feel": "classic"})
            self.assertEqual((classic.mf_cursor, classic.mf_cursor_feel), (mode, "classic"))
        self.assertEqual(read_profile({"mf_cursor_feel": "bogus"}).mf_cursor_feel, "precision")

    def test_old_profiles_keep_resolve_and_unknown_values_fall_back(self):
        from element_settings import Preferences, read_settings
        self.assertEqual(read_settings({"tk_layout": "standard"}).tk_a_action, "resolve")
        self.assertEqual(read_settings({"tk_a_action": "teleport"}).tk_a_action, "resolve")
        self.assertEqual(read_settings({"tk_a_action": "cursor"}).tk_a_action, "cursor")
        self.assertEqual(Preferences().tk_a_action, "resolve")


class PatternPreviewTests(unittest.TestCase):
    def test_every_screensaver_has_a_settings_preview(self):
        from element_patterns import SCREENSAVER_PATTERNS
        from element_settings_assets import IMAGES
        self.assertEqual({name for name in SCREENSAVER_PATTERNS if f"pattern-{name}" not in IMAGES}, set())

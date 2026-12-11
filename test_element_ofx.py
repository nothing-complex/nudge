import unittest
from decimal import Decimal
from unittest.mock import Mock

from element_assignments import OFX_STRENGTH
from element_ofx import (AUTO_QUIET, AUTO_SETTLE, AutoLoad, BLEND_KNOB, EFFECT_MAPS, LIVE_EFFECTS, FxBinding, effect_map, OPTION_STEPS, FxSession, find_param, knob_pages, knob_slots,
                         leaves_bank, page_title, parse_snapshot, short_label, status_text)
from fixture_ofx_rows import LIVE_ROWS


def snapshot(effect, rows=None, enabled=True):
    """Build --probe-ofx-params JSON from the live rows. Colour pickers and buttons aren't reported."""
    rows = LIVE_ROWS[effect] if rows is None else rows
    return {"effect": effect, "enabled": enabled, "token": 77, "input_tick": 1234, "params": [
        {"key": f"{group}/{label}" if group else label, "group": group, "label": label, "kind": kind,
         "value": value, "text": text, "visible": not collapsed, "collapsed": collapsed, "keyed": False}
        for group, label, kind, value, text, collapsed in rows if kind in ("slider", "toggle", "option")]}


def labels(effect, configured=None, page=0):
    binding = parse_snapshot(snapshot(effect))
    return {index: (param.key, label) for index, (param, label) in knob_slots(binding, configured, page).items()}


def all_keys(effect, configured=None):
    binding = parse_snapshot(snapshot(effect))
    return [param.key for page in knob_pages(binding, configured) for index, (param, _) in sorted(page.items())
            if index != BLEND_KNOB]


class EffectMapTest(unittest.TestCase):
    def test_every_curated_entry_matches_a_live_row(self):
        for effect in LIVE_EFFECTS:
            entries = EFFECT_MAPS[effect]
            binding = parse_snapshot(snapshot(effect))
            for entry in entries:
                if entry is not None:
                    with self.subTest(effect=effect, key=entry[0]):
                        self.assertIsNotNone(find_param(binding.params, entry[0]))
                        self.assertLessEqual(len(entry[1]), 10)

    def test_every_drivable_row_is_reachable_exactly_once(self):
        for effect, rows in LIVE_ROWS.items():
            with self.subTest(effect=effect):
                expected = sorted(f"{g}/{l}" if g else l for g, l, kind, *_ in rows
                                  if kind in ("slider", "toggle", "option") and l != "Blend")
                self.assertEqual(sorted(all_keys(effect)), expected)

    def test_curated_maps_fit_and_match_headers_loosely(self):
        for effect, entries in EFFECT_MAPS.items():
            self.assertLessEqual(len(entries), BLEND_KNOB, effect)
            keys = [entry[0] for entry in entries if entry is not None]
            self.assertEqual(len(keys), len(set(keys)), effect)
            for entry in entries:
                if entry is not None:
                    self.assertLessEqual(len(entry[1]), 10, entry)
        self.assertIs(effect_map("Canopy Pivot"), EFFECT_MAPS["CanopyPivot"])
        self.assertIs(effect_map("petalhue"), EFFECT_MAPS["Petalhue"])

    def test_rows_hidden_in_simple_view_close_up(self):
        rows = [("Effect Setup", "Inspector View", "option", "0", "Simple", False),
                ("Contrast", "Muted Contrast (%)", "slider", "0", "", False),
                ("Contrast", "Vivid Contrast (%)", "slider", "0", "", False),
                ("Contrast", "Feather (%)", "slider", "35", "", False)]
        slots = knob_slots(parse_snapshot(snapshot("Canopy Chroma", rows)))
        self.assertEqual([slots[i][1] for i in sorted(slots)], ["Muted", "Vivid", "Feather", "View"])

    def test_blend_sits_on_knob_twelve_of_every_page(self):
        binding = parse_snapshot(snapshot("Glow"))
        pages = knob_pages(binding)
        self.assertEqual(len(pages), 3)
        for page in pages:
            self.assertEqual(page[BLEND_KNOB][0].key, "Global Blend/Blend")

    def test_vignette_puts_shape_on_the_top_row_and_blend_on_knob_twelve(self):
        self.assertEqual(labels("Vignette"), {0: ("Shape/Size", "Size"), 1: ("Appearance/Softness", "Softness"),
                                              2: ("Shape/Anamorphism", "Anamorph"), 3: ("Operating Mode", "Mode"),
                                              11: ("Global Blend/Blend", "Blend")})

    def test_film_grain_and_sharpen_use_curated_rows(self):
        grain = labels("Film Grain")
        self.assertEqual([grain[i][1] for i in range(11)],
                         ["Opacity", "Strength", "Size", "Texture", "Softness", "Sat", "Aspect", "Offset", "Symmetry",
                          "Preset", "Composite"])
        sharpen = labels("Sharpen")
        self.assertEqual([sharpen[i][1] for i in range(6)], ["Amount", "Fine Size", "Chroma", "Fine", "Medium", "Large"])

    def test_rows_a_map_leaves_out_follow_on_the_next_page(self):
        grain = labels("Film Grain", page=1)
        self.assertEqual(grain[0], ("Grain Only", "Grain Only"))
        self.assertEqual(grain[2][0], "Advanced Controls/Red")

    def test_unknown_effect_gets_every_row_in_inspector_order(self):
        rows = [("", "Amount", "slider", "0.5", "", False), ("Look", "Mode", "option", "0", "Soft", False),
                ("Look", "Invert", "toggle", "0", "", True), ("Look", "Amount", "slider", "1", "", True),
                ("Global Blend", "Blend", "slider", "1", "", True)]
        binding = parse_snapshot(snapshot("Mystery", rows))
        slots = knob_slots(binding)
        self.assertEqual([(slots[i][0].key, slots[i][1]) for i in range(4)],
                         [("Amount", "Amount"), ("Look/Mode", "Mode"), ("Look/Invert", "Invert"),
                          ("Look/Amount", "Loo Amount")])
        self.assertEqual(slots[BLEND_KNOB][1], "Blend")

    def test_repeated_labels_get_group_initials(self):
        glow = labels("Glow", page=1)
        names = {key: label for key, label in glow.values()}
        self.assertEqual(names["Secondary Glow/Spread"], "2nd Spread")
        self.assertEqual(names["Atmosphere/H vs V Ratio"], "Atm HvsV")
        self.assertEqual(names["Atmosphere/Add Atmosphere"], "Atmosphere")
        self.assertEqual(names["Advanced Controls/Glow Framing"], "Framing")  # the effect's name is dropped
        halation = {key: label for page in range(2) for key, label in labels("Halation", page=page).values()}
        self.assertEqual(halation["Basic Grain/Strength"], "BG Str")

    def test_long_labels_fit_a_knob(self):
        for rows in LIVE_ROWS.values():
            for _, label, *_ in rows:
                self.assertLessEqual(len(short_label(label)), 10, label)
        self.assertEqual(short_label("Use HDR 203 Nits Diffuse White"), "HDR 203")
        self.assertEqual(short_label("Apply Inverse OOTF"), "Inv OOTF")

    def test_gaussian_blur_keeps_the_saved_strength_knob(self):
        moved = labels("Gaussian Blur", lambda index: OFX_STRENGTH if index == 4 else "off")
        self.assertEqual(moved[4], ("Strength", "Strength"))
        self.assertEqual(moved[0], ("Split Horizontal and Vertical", "Split H/V"))
        self.assertEqual(sorted(all_keys("Gaussian Blur")), sorted(all_keys("Gaussian Blur", lambda i: "off")))

    def test_duplicate_keys_are_left_out(self):
        rows = [("", "Gain", "slider", "1", "", False), ("", "Gain", "slider", "2", "", False),
                ("", "Lift", "slider", "0", "", False)]
        binding = parse_snapshot(snapshot("Twins", rows))
        self.assertEqual([p.key for p, _ in knob_slots(binding).values()], ["Lift"])

    def test_snapshot_rejects_bad_tokens_and_skips_bad_values(self):
        self.assertIsNone(parse_snapshot({"effect": "Glow", "token": 0, "input_tick": 1}))
        self.assertIsNone(parse_snapshot({"effect": "", "token": 1, "input_tick": 1}))
        binding = parse_snapshot({"effect": "Glow", "token": 1, "input_tick": 1, "params": [
            {"key": "A", "label": "A", "value": "nan"}, {"key": "B", "label": "B", "value": "x"},
            {"key": "C", "label": "C", "value": "2"}, {"key": "D", "label": "D", "kind": "colour", "value": "0"},
            {"key": "E", "label": "E", "kind": "option", "text": "Square"}]})
        self.assertEqual([p.key for p in binding.params], ["C", "E"])
        self.assertEqual(binding.params[0].value, Decimal("2"))
        self.assertEqual(binding.params[1].display, "Square")

    def test_titles_show_the_page_and_off_state(self):
        binding = parse_snapshot(snapshot("Glow", enabled=False))
        self.assertEqual(page_title(binding, 1, 3), ("Glow Off", "2/3"))
        self.assertEqual(page_title(parse_snapshot(snapshot("Sharpen")), 0, 1), ("Sharpen", ""))
        long = FxBinding("Chromatic Aberration Removal Extra", True, 1, 1, ())
        self.assertLessEqual(len(page_title(long, 0, 4)[0]), 22)

    def test_status_words_and_bank_exit(self):
        self.assertEqual(status_text("fx_param_hidden"), "Open group")
        self.assertEqual(status_text("fx_param_keyed"), "Keyframed")
        self.assertEqual(status_text("fx_press_to_toggle"), "Press")
        self.assertTrue(leaves_bank("fx_inspector_closed"))
        self.assertFalse(leaves_bank("fx_target_changed"))


class FxSessionTest(unittest.TestCase):
    def setUp(self):
        self.session = FxSession()
        self.glow = parse_snapshot(snapshot("Glow"))

    def test_pressing_again_turns_pages_and_wraps(self):
        _, title = self.session.bind(self.glow)
        self.assertEqual(title, ("Glow", "1/3"))
        titles = []
        for _ in range(3):
            self.session.request(True)
            titles.append(self.session.bind(self.glow)[1])
        self.assertEqual([pager for _, pager in titles], ["2/3", "3/3", "1/3"])

    def test_a_plain_re_read_keeps_the_page_and_a_new_effect_starts_over(self):
        self.session.bind(self.glow)
        self.session.request(True)
        self.session.bind(self.glow)
        self.session.request(False)
        self.assertEqual(self.session.bind(self.glow)[1], ("Glow", "2/3"))
        self.assertEqual(self.session.bind(parse_snapshot(snapshot("Halation")))[1], ("Halation", "1/2"))

    def test_knob_kinds_send_the_right_change(self):
        slots, _ = self.session.bind(self.glow)
        kinds = {slots[i][1]: i for i in slots}
        threshold, second, = kinds["Threshold"], kinds["2nd Glow"]
        self.assertEqual(self.session.change(threshold, 4), ("0.005000000", None))
        self.assertEqual(self.session.change(threshold, None), ("reset", None))
        self.assertEqual(self.session.change(second, None), ("toggle", None))
        self.assertEqual(self.session.change(second, 3), (None, "fx_press_to_toggle"))
        self.assertTrue(self.session.rereads_after(second))
        self.assertFalse(self.session.rereads_after(threshold))
        self.assertEqual(FxSession().change(0, 1), (None, "fx_param_missing"))

    def test_dropdowns_step_once_per_few_detents(self):
        self.session.bind(parse_snapshot(snapshot("Vignette")))
        mode = 3
        steps = [self.session.change(mode, 2)[0] for _ in range(OPTION_STEPS)]
        self.assertEqual(steps.count("next"), 2)
        self.assertEqual(self.session.change(mode, -OPTION_STEPS)[0], "prev")
        self.assertEqual(self.session.change(mode, None), (None, None))

    def test_changes_describe_the_knob_for_nearby_panels(self):
        slots, _ = self.session.bind(self.glow)
        info = self.session.changed(0, "0.760", 10.0, 4.0)
        self.assertEqual((info["source"], info["effect"], info["page"], info["count"], info["short"], info["kind"]),
                         ("kb", "Glow", 1, 3, "Threshold", "slider"))
        self.assertEqual((info["start"], info["value"]), (Decimal("0.750"), Decimal("0.760")))
        self.assertEqual(info["others"][0], ("Spread", "0.500"))
        self.assertEqual(len(info["others"]), 11)
        self.assertEqual(self.session.changed(0, "0.770", 11.0, 4.0)["start"], Decimal("0.750"))  # same turn
        self.assertEqual(self.session.changed(0, "0.780", 20.0, 4.0)["start"], Decimal("0.770"))  # new turn
        toggle = self.session.changed(9, "On", 21.0, 4.0)
        self.assertEqual((toggle["kind"], toggle["start"], toggle["value"]), ("toggle", "Off", "On"))
        self.assertEqual(self.session.changed(1, "0.6", 20.0, 4.0)["others"][0], ("Threshold", "0.780"))
        self.assertIsNone(self.session.changed(10 if 10 not in slots else 99, "1", 20.0, 4.0))

    def test_a_changed_dropdown_is_shown_again_after_the_re_read(self):
        self.session.bind(parse_snapshot(snapshot("Vignette")))
        self.assertTrue(self.session.rereads_after(3))
        rows = [row if row[1] != "Operating Mode" else ("", "Operating Mode", "option", "0", "Advanced", False)
                for row in LIVE_ROWS["Vignette"]]
        self.session.bind(parse_snapshot(snapshot("Vignette", rows)))
        index, param = self.session.echo_index()
        self.assertEqual((index, param.display), (3, "Advanced"))
        self.assertIsNone(self.session.echo_index())


class AutoLoadTest(unittest.TestCase):
    def binding(self, effect="Glow", token=77, tick=1234):
        payload = snapshot(effect)
        payload.update(token=token, input_tick=tick)
        return parse_snapshot(payload)

    def test_looks_only_after_input_goes_quiet_or_a_press_settles(self):
        auto = AutoLoad()
        self.assertFalse(auto.due(1.0, 500, AUTO_QUIET / 2))  # still clicking
        self.assertTrue(auto.due(1.1, 500, AUTO_QUIET))
        self.assertFalse(auto.due(5.0, 500, 9.0))  # nothing new since
        auto.hint(5.0)
        self.assertFalse(auto.due(5.0 + AUTO_SETTLE / 2, 500, 9.0))
        self.assertTrue(auto.due(5.01 + AUTO_SETTLE, 500, 9.0))
        self.assertFalse(auto.due(9.0, None, None))  # not Windows and no press: never

    def test_rate_limited(self):
        auto = AutoLoad()
        self.assertTrue(auto.due(1.0, 500, 1.0))
        self.assertFalse(auto.due(1.1, 600, 1.0))
        self.assertTrue(auto.due(2.0, 600, 1.0))

    def test_new_effect_enters_once_and_leaving_keeps_it_closed(self):
        auto = AutoLoad()
        self.assertEqual(auto.result(self.binding(), None, False), "enter")
        self.assertEqual(auto.result(self.binding(), None, True), "rebind")
        # The user left the pages on the same node: don't pull them back.
        self.assertIsNone(auto.result(self.binding(), None, False))
        # Another node or effect: enter again.
        self.assertEqual(auto.result(self.binding("Vignette", 88), None, False), "enter")
        self.assertEqual(auto.result(None, "fx_unavailable", True), "leave")
        self.assertEqual(auto.result(self.binding("Vignette", 88), None, False), "enter")

    def test_busy_or_wrong_window_changes_nothing(self):
        auto = AutoLoad()
        auto.result(self.binding(), None, False)
        for reason in ("wrong_foreground_window", "busy", "hdr_expired"):
            self.assertIsNone(auto.result(None, reason, True))
        self.assertIsNone(auto.result(self.binding(), None, False))

    def test_no_effect_outside_the_pages_does_nothing(self):
        self.assertIsNone(AutoLoad().result(None, "fx_inspector_closed", False))

    def test_own_clicks_and_manual_arms_do_not_count(self):
        auto = AutoLoad()
        auto.own_input(700)
        self.assertFalse(auto.due(1.0, 700, 2.0))
        auto.seen(self.binding(tick=900))
        self.assertFalse(auto.due(2.0, 900, 2.0))
        self.assertIsNone(auto.result(self.binding(tick=900), None, False))

    def test_setting_is_on_for_new_installs_only(self):
        import json
        import tempfile
        from pathlib import Path
        from element_settings import Preferences, load_preferences, read_settings
        self.assertTrue(Preferences().ofx_auto)
        self.assertFalse(read_settings({"ofx_auto": False}).ofx_auto)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"screensaver": True}), encoding="utf-8")
            self.assertFalse(load_preferences(path).ofx_auto)  # an older install keeps it off
            self.assertTrue(load_preferences(Path(folder) / "missing.json").ofx_auto)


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
        self.layout.bind_ofx_slots("Vignette", "", {0: ("Shape/Size", "Size"), 11: ("Global Blend/Blend", "Blend")})
        self.assertIn("Vignette", plain(self.layout.feedback("kb", 0, 0)))
        self.assertIn("Blend", plain(self.layout.feedback("kb", 0, 4)))
        self.layout.move("kb", 0, 3, 1.2, captured_at=1.18)
        self.layout.move("kb", 5, 3, 1.3)
        self.layout.button("kb", 11, True, 1.4, True)
        calls = self.layout.set_ofx_param.call_args_list
        self.assertEqual([c.args[0] for c in calls], [0, 11])
        self.assertIsNone(calls[1].args[1])
        self.layout.set_ofx_strength.assert_not_called()
        self.assertEqual(self.host.events, [])

    def test_pages_look_like_the_grading_pages(self):
        from element_layout import plain
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.bind_ofx_slots("Glow", "2/3", {0: ("Shine Threshold", "Threshold")})
        title = plain(self.layout.feedback("kb", 0, 0))
        self.assertEqual(title, f"{'':<5}{'Glow':^22}{'2/3':>5}")
        self.layout.fine = True
        self.assertTrue(plain(self.layout.feedback("kb", 0, 0)).startswith("Fine "))
        self.assertEqual(plain(self.layout.feedback("bt", 0, 0)), f"A Prim A {'Glow':^13} B Keys".ljust(32))

    def test_the_ofx_key_on_bt_reads_next_page_when_there_is_one(self):
        from element_layout import plain
        from element_settings import Preferences
        self.layout.apply_preferences(Preferences(assignments={"Color/bt/Tools/5": "ofx-knobs"}))
        rows = lambda: " ".join(plain(self.layout.feedback("bt", 0, row)) for row in range(1, 5))
        self.assertIn("OFX Knobs", rows())
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.bind_ofx_slots("Glow", "1/3", {0: ("Shine Threshold", "Threshold")})
        self.assertIn("Next Page", rows())
        self.layout.bind_ofx_slots("Sharpen", "", {0: ("Sharpen Amount", "Amount")})
        self.assertIn("OFX Knobs", rows())

    def test_node_without_effect_drops_back_to_normal_grading(self):
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.leave_ofx("No FX on node", 1.1)
        self.assertIsNone(self.layout.extra_bank)
        self.assertEqual(self.layout.ofx_slots, {})

    def test_auto_entry_shows_empty_pages_and_presses_hint(self):
        hints = []
        self.layout.press_hint = hints.append
        self.layout.enter_ofx()
        self.assertEqual(self.layout.extra_bank, "ofx-knobs")
        self.layout.arm_ofx.assert_not_called()
        self.layout.button("mf", 0, True, 2.0, True)
        self.layout.button("kb", 0, True, 2.1, True)
        self.assertEqual(hints, [2.0])


if __name__ == "__main__":
    unittest.main()

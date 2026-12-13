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
        self.assertIsNone(parse_snapshot(dict(snapshot("Glow"), token=float("inf"))))
        self.assertIsNone(parse_snapshot(dict(snapshot("Glow"), params=12)))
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

    def test_same_effect_new_inspector_starts_fresh(self):
        self.session.bind(self.glow)
        self.session.request(True)
        self.session.bind(self.glow)
        self.session.changed(0, "0.91", 1.0, 4)
        self.session.request(True)
        other = parse_snapshot(dict(snapshot("Glow"), token=99))
        self.assertEqual(self.session.bind(other)[1], ("Glow", "1/3"))
        self.assertEqual(self.session.changed(0, "0.8", 1.1, 4)["start"], Decimal("0.750"))

    def test_paging_does_not_inherit_the_last_knobs_value(self):
        self.session.bind(self.glow)
        self.session.changed(0, "0.91", 1.0, 4)
        self.session.request(True)
        self.session.bind(self.glow)
        self.assertEqual(self.session.turns, {})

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

    def test_panel_node_dispatch_rechecks_even_when_resolve_reuses_the_inspector(self):
        auto = AutoLoad()
        auto.seen(self.binding())
        self.assertIsNone(auto.result(self.binding(), None, False))
        auto.navigated(1.0)
        self.assertFalse(auto.due(1.05, 999, 1.0))
        self.assertTrue(auto.due(1.01 + AUTO_SETTLE, 999, 1.0))
        self.assertEqual(auto.result(self.binding(), None, False), "enter")
        self.assertIsNone(auto.result(self.binding(), None, False))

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

    def test_busy_snapshot_retries_once_per_input_without_replaying_a_turn(self):
        auto = AutoLoad()
        self.assertTrue(auto.due(1, 200, 1))
        auto.retry_busy(1.1)
        self.assertFalse(auto.due(1.2, 200, 1))
        self.assertTrue(auto.due(2, 200, 2))
        auto.retry_busy(2.1)
        self.assertFalse(auto.due(4, 200, 4))
        auto.navigated(5)
        self.assertTrue(auto.due(6, 200, 6))
        auto.retry_busy(6.1)
        self.assertTrue(auto.due(7, 200, 7))
        self.assertFalse(leaves_bank("automation_unavailable"))
        self.assertEqual(status_text("automation_unavailable"), "FX busy")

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


class EffectPinsTest(unittest.TestCase):
    def test_offline_layouts_match_all_recorded_control_identities(self):
        from element_ofx import LayoutHistory, row_id
        offline = LayoutHistory().catalogue()
        self.assertEqual(set(offline), set(LIVE_ROWS) | {"Color Compressor"})
        for name in LIVE_ROWS:
            layout = offline[name]
            with self.subTest(name=name):
                binding = parse_snapshot(snapshot(name))
                self.assertEqual([row_id(p) for p in layout.params], [row_id(p) for p in binding.params])
                self.assertFalse(any(p.value or p.text for p in layout.params))
                self.assertFalse(hasattr(layout, "token"))

    def test_compressor_panel_labels_match_offline_and_preserve_full_row_names(self):
        from element_ofx import LayoutHistory, effect_group
        name = "Color Compressor"
        keys = ["Compress Hue", "Compress Saturation", "Compress Luminance"]
        rows = [("", key, "slider", 0, "", False) for key in keys] + [
            ("Global Blend", "Blend", "slider", 1, "", True)]
        for curated in (True, False):
            layout = LayoutHistory().catalogue()[name]
            preview = effect_group(name, layout, {}, curated, True).preview
            self.assertEqual(preview, {0: "Hue", 1: "Saturation", 2: "Luminance", 11: "Blend"})
            live, _ = FxSession().bind(parse_snapshot(snapshot(name, rows)), curated=curated)
            self.assertEqual({i: label for i, (_, label) in live.items()}, preview)
            self.assertEqual([live[i][0].key for i in range(3)], keys)
        generic, _ = FxSession().bind(parse_snapshot(snapshot("Other", rows)))
        self.assertEqual(len({generic[i][1] for i in range(3)}), 3)

    def test_learned_effect_survives_restart_without_a_target_or_values(self):
        from element_ofx import LayoutHistory, effect_group
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from element_settings import read_profile
        name = "Test / Print"
        binding = parse_snapshot(snapshot(name, [("Film", "Amount", "slider", "0.823", "", False),
                                                 ("Film", "Look", "option", 3, "Private look", False)]))
        history = LayoutHistory().observed(binding, None)
        history = history.observed(parse_snapshot(snapshot(name, [])), None)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "ofx-layouts.json"
            history.save(path)
            self.assertNotIn("Private look", path.read_text())
            self.assertNotIn("0.823", path.read_text())
            restored = LayoutHistory.load(path)
            self.assertEqual(restored.recent, ())
            layout = restored.catalogue()[name]
            group = effect_group(name, layout, {}, True, True)
            pins = {group.key(5): "slider|Film/Amount"}
            self.assertEqual(read_profile({"assignments": pins}).assignments, pins)
            live, _ = FxSession().bind(binding, assignments=pins)
            self.assertEqual(live[5][0].key, "Film/Amount")
            self.assertEqual(effect_group(name, layout, pins, True, True).preview[5], live[5][1])
            path.write_text('{"Bad": [["", "Broken", "button"]], "Empty": []}')
            self.assertEqual(LayoutHistory.load(path).learned, ())
            path.write_text("invalid")
            self.assertIn("Gaussian Blur", LayoutHistory.load(path).catalogue())

    def test_pins_preserve_every_other_control_and_match_the_settings_preview(self):
        from element_ofx import LayoutHistory, effect_group, row_id
        from element_assignments import groups, OFX_GROUP
        for effect in LIVE_ROWS:
            for curated in (True, False):
                for blend in (True, False):
                    with self.subTest(effect=effect, curated=curated, blend=blend):
                        binding = parse_snapshot(snapshot(effect))
                        history = LayoutHistory().observed(binding, None)
                        layout = history.recent[0]
                        base = effect_group(effect, layout, {}, curated, blend)
                        assignment = {base.key(i): action for i, action in
                                      enumerate(list(reversed(base.actions))[:11])}
                        legacy = groups()["Color", "kb", OFX_GROUP]
                        configured = lambda i: legacy.configured(assignment, i)
                        original = knob_pages(binding, configured, curated, blend)
                        pages = knob_pages(binding, configured, curated, blend, assignment)
                        def rows(pages):
                            return sorted(row_id(p) for page in pages for p, _ in page.values()
                                          if not (blend and p.label == "Blend"))
                        self.assertEqual(rows(original), rows(pages))
                        for i in range(len(assignment)):
                            self.assertEqual(row_id(pages[0][i][0]), assignment[base.key(i)])
                        preview = effect_group(effect, layout, assignment, curated, blend)
                        slots, _ = FxSession().bind(binding, configured, curated, blend, assignment)
                        self.assertEqual(preview.preview, {i: label for i, (_, label) in slots.items()})
                        self.assertEqual(preview.page_count, len(pages))

    def test_missing_ambiguous_and_different_kind_never_fall_back_to_a_neighbour(self):
        rows = [("Group", "Amount", "slider", "1", "", False),
                ("Other", "Gain", "slider", "2", "", False),
                ("First", "Rate", "slider", "3", "", False)]
        pins = {"OFX/kb/Probe/0": "slider|First/Gain", "OFX/kb/Probe/1": "slider|Group/Amount",
                "OFX/kb/Probe/2": "toggle|First/Rate"}
        for extra in ([], [("First", "Gain", "slider", "1", "", False)] * 2):
            probe = parse_snapshot(snapshot("Probe", rows + extra))
            pages = knob_pages(probe, assignments=pins)
            self.assertNotIn(0, pages[0])
            self.assertNotIn(2, pages[0])
            self.assertEqual(pages[0][1][0].key, "Group/Amount")
            self.assertEqual(sorted(p.key for page in pages for p, _ in page.values()),
                             ["First/Rate", "Group/Amount", "Other/Gain"])
        other = parse_snapshot(snapshot("Other", rows))
        self.assertEqual(knob_pages(other, assignments=pins), knob_pages(other))

    def test_old_blur_mapping_returns_when_pins_are_removed(self):
        from element_ofx import effect_group
        blur = parse_snapshot(snapshot("Gaussian Blur"))
        saved = {"Color/kb/OFX/0": "off", "Color/kb/OFX/5": "strength"}
        original = effect_group(blur.effect, blur, saved, True, True)
        self.assertEqual(original.preview[5], "Strength")
        moved = effect_group(blur.effect, blur, {**saved, original.key(3): "slider|Strength"}, True, True)
        self.assertEqual(moved.preview[3], "Strength")
        self.assertNotEqual(moved.preview.get(5), "Strength")
        self.assertEqual(original, effect_group(blur.effect, blur, saved, True, True))

    def test_saved_effect_names_are_exact_and_assignments_are_checked(self):
        from element_settings import read_profile
        valid = {"OFX/kb/Film / Print/0": "slider|A/Strength", "OFX/kb/Film/0": "slider|A/Strength"}
        bad = {"OFX/kb/Film/1": "slider|A/Strength", "OFX/kb/Film/11": "slider|Gain",
               "OFX/kb//0": "option|Menu", "OFX/kb/Film/2": "custom:0:71:No",
               "OFX/kb/Film/3": "slider|", "OFX/kb/Film/4": "toggle|X\n", "OFX/kb/Film/5": {}}
        self.assertEqual(read_profile({"assignments": {**valid, **bad}}).assignments, valid)

    def test_recent_effects_exclude_values_and_tokens_and_keep_last_success(self):
        from element_ofx import LayoutHistory
        history = LayoutHistory()
        for i in range(10):
            history = history.observed(parse_snapshot(snapshot(f"Test {i}", [
                ("Group", "Preset", "option", 3, "Private look", False)])), None)
        self.assertEqual(len(history.recent), 8)
        self.assertEqual(history.recent[0].effect, "Test 9")
        self.assertFalse(hasattr(history.recent[0], "token"))
        self.assertEqual(history.recent[0].params[0].value, 0)
        self.assertNotIn("Private look", repr(history))
        failed = history.observed(None, "fx_inspector_closed")
        self.assertEqual(failed.recent, history.recent)
        self.assertIn("Effects", failed.message)


class FxResponseTest(unittest.TestCase):
    def test_tuning_roundtrip_and_reject_malformed_or_ambiguous_names(self):
        from dataclasses import asdict
        from element_settings import read_profile
        from element_assignments import fx_tune_key, validate
        a = fx_tune_key("Film / Print", "slider|A/B")
        b = fx_tune_key("Film %2F Print", "slider|A/B")
        c = fx_tune_key("Film / Print", "option|A/B")
        good = {a: "0.1", b: "4", c: "24", "OFX/kb/Film / Print/0": "slider|A/B"}
        self.assertNotEqual(a, b)
        profile = read_profile({"assignments": good})
        self.assertEqual(profile.assignments, good)
        self.assertEqual(read_profile(asdict(profile)), profile)
        for bad in (None, {}, "NaN", "inf", "0", "1.0", "24", 1.5):
            self.assertEqual(validate({a: bad}), {})
        self.assertEqual(validate({c: "0.5", a.replace("slider|", "toggle|"): "2",
                                   b.replace("%25", "%XX"): "0.1", "OFX/tune//slider|A": "2"}), {})

    def test_settings_matches_every_page_and_tuning_follows_a_control_when_pinned(self):
        from element_assignments import fx_tune_key, groups, OFX_GROUP
        from element_ofx import effect_group, row_id
        legacy = groups()["Color", "kb", OFX_GROUP]
        for name in LIVE_EFFECTS:
            binding = parse_snapshot(snapshot(name))
            for curated in (False, True):
                for blend in (False, True):
                    pages = knob_pages(binding, lambda i: legacy.configured({}, i), curated, blend)
                    for number, page in enumerate(pages):
                        group = effect_group(name, binding, {}, curated, blend, number)
                        self.assertEqual(group.page, "OFX")
                        self.assertEqual(group.page_index, number)
                        self.assertEqual(group.rows, {i: row_id(p) for i, (p, _) in page.items()})
                        self.assertEqual(group.preview, {i: label for i, (_, label) in page.items()})
        row = "slider|Advanced Controls/Source Recovery"
        speed = fx_tune_key("Glow", row)
        session = FxSession()
        glow = parse_snapshot(snapshot("Glow"))
        session.bind(glow, assignments={speed: "0.25"})
        self.assertEqual(session.slider_gains, {})
        session.bind(glow, assignments={speed: "0.25", "OFX/kb/Glow/4": row})
        self.assertEqual(session.slider_gains, {4: 0.25})
        session.bind(parse_snapshot(dict(snapshot("Glow"), effect="Glow II")), assignments={speed: "0.25"})
        self.assertEqual(session.slider_gains, {})

    def test_list_spacing_starts_fresh_after_idle_reversal_press_or_bind(self):
        from element_assignments import fx_tune_key
        from element_ofx import row_id
        v = parse_snapshot(snapshot("Vignette"))
        session = FxSession()
        row = row_id(session.bind(v)[0][3][0])
        spacing = {fx_tune_key(v.effect, row): "4"}
        session.bind(v, assignments=spacing)
        def step(amount, when):
            return session.change(3, amount, when)[0]
        self.assertIsNone(step(3, 0))
        self.assertIsNone(step(2, 1))
        self.assertIsNone(step(-3, 1.1))
        self.assertEqual(step(-1, 1.2), "prev")
        self.assertIsNone(step(3, 2))
        self.assertIsNone(step(None, 2.1))
        self.assertIsNone(step(3, 2.2))
        session.bind(v)
        self.assertIsNone(step(4, 2.3))
        self.assertEqual(step(2, 2.4), "next")
        self.assertEqual(step(-90, 2.5), "prev")
        self.assertIsNone(step(-1, 2.6))


class EffectButtonTests(unittest.TestCase):
    row = "toggle|Secondary Glow/Add Secondary Glow"
    pins = {"OFX/bt/Glow/11": row}

    def test_exact_effect_toggle_can_be_on_kb_and_bt_but_not_duplicated_within_bt(self):
        from element_settings import read_profile
        good = {**self.pins, "OFX/kb/Glow/1": self.row, "OFX/bt/Glow / Film/0": self.row}
        bad = {"OFX/bt/Glow/3": self.row, "OFX/bt/Glow/1": "slider|Gain", "OFX/bt/Glow/2": "option|Mode",
               "OFX/bt/Glow/12": "toggle|Extra", "OFX/bt/Glow/01": "toggle|Other",
               "OFX/bt/Glow/7": "toggle|", "OFX/bt/Glow/4": None, "OFX/bt//5": self.row}
        self.assertEqual(read_profile({"assignments": {**good, **bad}}).assignments, good)

    def test_button_tracks_confirmed_checkbox_across_pages_only_on_its_effect(self):
        session = FxSession()
        glow = parse_snapshot(snapshot("Glow"))
        for i in range(3):
            session.request(i > 0)
            session.bind(glow, assignments=self.pins)
            self.assertEqual(session.page, i)
            switch = session.switches[11]
            self.assertEqual(switch.key, self.row.partition("|")[2])
            self.assertEqual(switch.display(False), "- 2nd Glow")
            self.assertEqual(switch.display(True), "2nd Glow")
        session.bind(parse_snapshot(dict(snapshot("Glow"), effect="Glow 2")), assignments=self.pins)
        self.assertEqual(session.switches, {})

    def test_recorded_switch_labels_fit_and_stay_distinct_on_all_recorded_effects(self):
        from element_ofx import row_id
        session = FxSession()
        for name in LIVE_EFFECTS:
            binding = parse_snapshot(snapshot(name))
            toggles = [p for p in binding.params if p.kind == "toggle"]
            pins = {f"OFX/bt/{name}/{i}": row_id(p) for i, p in enumerate(toggles)}
            for curated in (True, False):
                session.bind(binding, curated=curated, assignments=pins)
                labels = [switch.display(True) for switch in session.switches.values()]
                self.assertEqual(len(set(labels)), len(toggles), name)
                self.assertTrue(all(0 < len(label) <= 8 for label in labels), name)

    def test_unavailable_stays_reserved_and_conflicts_are_skipped(self):
        session = FxSession()
        for reason in ("Missing", "Duplicate", "Wrong kind", "Keyframed", "Disabled", "FX off"):
            data = snapshot("Glow", enabled=reason != "FX off")
            row = next(p for p in data["params"] if p["label"] == "Add Secondary Glow")
            if reason == "Missing":
                data["params"].remove(row)
            elif reason == "Duplicate":
                data["params"].append(row)
            elif reason == "Wrong kind":
                row["kind"] = "slider"
            elif reason == "Keyframed":
                row["keyed"] = True
            elif reason == "Disabled":
                row["enabled"] = False
            session.bind(parse_snapshot(data), assignments=self.pins)
            switch = session.switches[11]
            self.assertIsNone(switch.key, reason)
            self.assertEqual(switch.display(False), "Missing" if reason in ("Duplicate", "Wrong kind") else reason)
        for key, action in (("Global/bt/Warp shortcut/11", "warp"), ("Color/bt/Tools/11", "ofx-knobs")):
            session.bind(parse_snapshot(snapshot("Glow")), assignments={**self.pins, key: action})
            self.assertEqual(session.switches, {})


class PinRoutingTest(unittest.TestCase):
    def test_pinned_input_reaches_exact_helper_key_and_reassignment_cancels_pending_turn(self):
        row = "Advanced Controls/Source Recovery"
        pins = {"OFX/kb/Glow/0": f"slider|{row}", f"OFX/tune/Glow/slider|{row}": "0.5"}
        helper, tray, screens = self.run_turn("Glow", pins, (2,))
        from element_layout import plain
        self.assertEqual(tray.fx_history.recent[0].effect, "Glow")
        self.assertTrue(any(c.args[:3] == ("kb", 0, 1) and "Src Recov" in plain(c.args[3])
                            for c in screens.display.call_args_list))
        helper.fx_param.assert_called_once()
        self.assertEqual(helper.fx_param.call_args.args[2:6], (77, 1234, row, "0.001250000"))

    def test_mode_change_discards_simultaneous_turn_under_old_controls(self):
        pins = {"OFX/kb/Vignette/0": "option|Operating Mode",
                "OFX/tune/Vignette/option|Operating Mode": "2"}
        helper, _, _ = self.run_turn("Vignette", pins, (2, 8))
        helper.fx_param.assert_called_once()
        self.assertEqual(helper.fx_param.call_args.args[2:6], (77, 1234, "Operating Mode", "next"))

    def test_button_for_an_off_page_toggle_writes_once_and_reads_actual_state(self):
        from element_layout import plain
        row = "Atmosphere/Add Atmosphere"
        data = snapshot("Glow")
        next(p for p in data["params"] if p["key"] == row)["value"] = "1"
        helper, _, screens = self.run_turn("Glow", {"OFX/bt/Glow/11": "toggle|" + row}, (),
                                           bt=11, after=parse_snapshot(data))
        helper.fx_param.assert_called_once()
        self.assertEqual(helper.fx_param.call_args.args[2:6], (77, 1234, row, "toggle"))
        shown = [plain(c.args[3])[22:].strip() for c in screens.display.call_args_list
                 if c.args[:3] == ("bt", 0, 4)]
        self.assertIn("- Atmos", shown)
        self.assertIn("+ Atmos", shown)

    def test_failed_button_write_never_predicts_a_new_state_or_replays(self):
        from element_layout import plain
        helper, _, screens = self.run_turn("Glow", EffectButtonTests.pins, (), bt=11, fail=True)
        helper.fx_param.assert_called_once()
        shown = [plain(c.args[3])[22:].strip() for c in screens.display.call_args_list
                 if c.args[:3] == ("bt", 0, 4)]
        self.assertIn("Re-arm FX", shown)
        self.assertNotIn("+ 2nd Glow", shown)

    def test_compressor_three_turns_address_independent_sliders(self):
        helper, _, _ = self.run_turn("Color Compressor", {}, (10, 4, 8))
        self.assertEqual([call.args[4] for call in helper.fx_param.call_args_list],
                         ["Compress Hue", "Compress Saturation", "Compress Luminance"])

    def test_refused_drag_refreshes_without_replaying_and_needs_a_fresh_turn(self):
        from element_layout import plain
        after = parse_snapshot(dict(snapshot("Gaussian Blur"), token=99, input_tick=2200))
        for error in ("fx_target_changed", "automation_unavailable", "wrong_foreground_window"):
            helper, _, screens = self.run_turn("Color Compressor", {}, (100, 12), after=after,
                                               refused=error, extra={10: (12,), 11: (10,), 15: (3,)})
            calls = helper.fx_param.call_args_list
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0].args[4], "Compress Hue")
            self.assertEqual(calls[1].args[2:6], (99, 2200, "Strength", "0.003750000"))
            titles = [plain(c.args[3]).strip() for c in screens.display.call_args_list if c.args[:3] == ("kb", 0, 0)]
            self.assertIn("Checking effect", titles)
            self.assertTrue(any("Gaussian Blur" in title for title in titles))

    def test_queued_blur_reports_are_collected_after_a_slow_write(self):
        helper, _, _ = self.run_turn("Gaussian Blur", {}, (2,), extra={9: (4,), 10: (3,)},
                                     times={9: 1.02, 10: 1.021}, captured={9: 0.85, 10: 0.86})
        calls = helper.fx_param.call_args_list
        self.assertEqual([call.args[5] for call in calls], ["0.002500000", "0.008750000"])
        self.assertAlmostEqual(calls[1].args[1], 0.85 + 0.65)

    def test_busy_read_retries_without_a_write_and_recovers_on_a_new_gesture(self):
        from element_layout import plain
        helper, _, screens = self.run_turn("Gaussian Blur", {}, (4,), busy_reads=2, extra={14: (8,)})
        titles = [plain(c.args[3]).strip() for c in screens.display.call_args_list if c.args[:3] == ("kb", 0, 0)]
        self.assertIn("Turn knob to retry", titles)
        helper.fx_param.assert_called_once()
        self.assertEqual(helper.fx_param.call_args.args[4:], ("Strength", "0.010000000"))

    def run_turn(self, effect, pins, deltas, *, bt=None, after=None, fail=False,
                 refused=None, extra=None, times=None, captured=None, busy_reads=0):
        from concurrent.futures import Future
        from contextlib import nullcontext
        from queue import Empty
        from types import SimpleNamespace
        from unittest.mock import patch
        import element_resolve as bridge
        from element_focus import ProjectWindow
        from element_layout import ElementLayout
        from element_settings import Preferences
        from element_ofx import LayoutHistory

        class Inline:
            def submit(self, function, *args):
                result = Future()
                result.set_result(function(*args))
                return result

        project = ProjectWindow(12, 4, "DaVinci Resolve Studio - Fixture")
        if effect == "Color Compressor":
            binding = parse_snapshot(snapshot(effect, [
                ("", "Compress " + name, "slider", "0.000", "", False)
                for name in ("Hue", "Saturation", "Luminance")]))
        else:
            binding = parse_snapshot(snapshot(effect))
        pins = {"Color/bt/Tools/0": "ofx-knobs", **pins}
        prefs = Preferences(assignments=pins, ofx_auto=False, palette_follow="off", labels_only=bt is None)
        tray = SimpleNamespace(hub_handoff=None, fx_history=LayoutHistory())
        screens = SimpleNamespace(buttons={}, display=Mock(), connected=Mock(), focused=Mock(),
                                  advance=Mock(), report=Mock())
        reports = {4: ("bt", 1, ()), 5: ("bt", 0, ()), 8: ("kb", 0, deltas), 11: ("kb", 0, (4,))}
        if extra is not None:
            reports.pop(11)
            reports.update({i: ("kb", 0, value) for i, value in extra.items()})
        if bt is not None:
            reports.update({8: ("bt", 1 << bt, ()), 9: ("bt", 1 << bt, ()), 10: ("bt", 0, ())})
            reports.pop(11)
            if fail:
                reports[11] = ("bt", 1 << bt, ())
        tick = 0

        def stop():
            nonlocal tick
            tick += 1
            return tick > 16

        def read(timeout):
            if tick not in reports:
                raise Empty
            panel, buttons, deltas = reports.pop(tick)
            return (captured or {}).get(tick, tick / 10), panel, {"buttons": buttons, "deltas": deltas}

        def probe(*_):
            nonlocal busy_reads
            if busy_reads:
                busy_reads -= 1
                return None, "automation_unavailable"
            return after if after and tick > 8 else binding, None

        workers = SimpleNamespace(panel_names=("bt", "kb"), sessions=lambda: {"kb": 0, "bt": 0},
                                  devices=lambda: {"kb", "bt"}, input=SimpleNamespace(get=read),
                                  report_is_current=lambda *_: True, drain=Mock(), stop=Mock(is_set=lambda: False))
        helper = Mock(process=None)
        helper.fx_param.return_value = ({"fx_input_tick": 1235, "ofx_value": Decimal("0.35")}, None)
        if fail:
            helper.fx_param.return_value = ({}, "fx_target_changed")
        if refused:
            helper.fx_param.side_effect = [({}, refused), helper.fx_param.return_value]
        with (patch.object(bridge.sys, "platform", "win32"),
              patch.object(bridge, "NativeTangent", return_value=Mock(ready=True)),
              patch.object(bridge, "ResolveProjectWindow", return_value=lambda: project),
              patch.object(bridge, "RgbWorker", return_value=helper),
              patch.object(bridge, "fx_params_probe", side_effect=probe),
              patch.object(bridge, "last_input", return_value=(1234, 1)),
              patch.object(bridge, "ThreadPoolExecutor", return_value=nullcontext(Inline())),
              patch.object(bridge.time, "monotonic", lambda: (times or {}).get(tick, tick / 10)),
              patch.object(bridge, "log"),
              patch.object(ElementLayout, "resume_tool_selection")):
            bridge.serve(None, workers, screens, "fake", project.title, 1.0, False, False, stop,
                         follow_project=True, tray=tray, update_preferences=lambda _: prefs if extra or tick < 12 else
                         Preferences(ofx_auto=False, palette_follow="off", labels_only=True))
        return helper, tray, screens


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

    def test_bt_tool_is_reserved_during_a_stale_read_and_restored_on_exit(self):
        from element_layout import plain
        from element_settings import Preferences
        layout = self.layout
        layout.apply_preferences(Preferences(assignments=EffectButtonTests.pins))
        layout.set_ofx_switch = Mock()
        layout.open_bt_tool("ofx-knobs", 1)
        normal = plain(layout.feedback("bt", 0, 4))
        session = FxSession()
        session.bind(parse_snapshot(snapshot("Glow")), assignments=EffectButtonTests.pins)
        layout.bind_ofx_slots("Glow", "1/3", {}, switches=session.switches)
        self.assertIn("- 2nd Glow", plain(layout.feedback("bt", 0, 4)))
        from element_layout import BT_B
        layout.button("bt", BT_B, True, 1.05, True)
        self.assertNotIn("2nd Glow", plain(layout.feedback("bt", 0, 4)))
        layout.button("bt", BT_B, False, 1.06, True)
        layout.button("bt", BT_B, True, 1.1, True)
        self.assertIn("- 2nd Glow", plain(layout.feedback("bt", 0, 4)))
        layout.clear_readouts()
        self.assertIn("Re-arm FX", plain(layout.feedback("bt", 0, 4)))
        layout.button("bt", 11, True, 1.2, True)
        layout.set_ofx_switch.assert_not_called()
        self.assertFalse(self.host.events)
        layout.leave_ofx("No FX on node", 1.3)
        self.assertEqual(plain(layout.feedback("bt", 0, 4)), normal)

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

    def test_slow_slider_preserves_fractions_and_never_transfers_them(self):
        layout = self.layout
        layout.open_bt_tool("ofx-knobs", 1)
        layout.bind_ofx_slots("Glow", "", {0: ("Spread", "Spread")}, {0: 0.1})
        for i in range(9):
            layout.move("kb", 0, 1, 1.2 + i * 0.02)
        layout.set_ofx_param.assert_not_called()
        layout.move("kb", 0, 1, 1.4)
        self.assertEqual(layout.set_ofx_param.call_args.args[1], 1)
        layout.move("kb", 0, -9, 1.5)
        layout.bind_ofx_slots("Glow", "", {0: ("Gain", "Gain")}, {0: 0.25})
        layout.move("kb", 0, -1, 1.6)
        self.assertEqual(layout.set_ofx_param.call_count, 1)
        layout.button("kb", 0, True, 1.7, True)
        self.assertIsNone(layout.set_ofx_param.call_args.args[1])
        layout.bind_ofx_slots("Glow", "", {0: ("Spread", "Spread")})
        layout.move("kb", 0, -2, 1.8)
        self.assertEqual(layout.set_ofx_param.call_args.args[1], -2)

    def test_all_missing_pins_do_not_turn_blur_or_trap_user_on_empty_page(self):
        from element_layout import plain
        self.layout.open_bt_tool("ofx-knobs", 1)
        self.layout.bind_ofx_slots("Étalonnage", "1/2", {})
        self.layout.move("kb", 0, 3, 1.2)
        self.layout.set_ofx_strength.assert_not_called()
        self.layout.set_ofx_param.assert_not_called()
        self.layout.open_bt_tool("ofx-knobs", 1.3)
        self.layout.arm_ofx.assert_called_with(1.3, True)
        self.layout.bind_ofx_slots("Étalonnage", "2/2", {0: ("Opacité", "Opacité")})
        self.assertIn("Etalonnage", plain(self.layout.feedback("kb", 0, 0)))
        self.assertIn("Opacite", plain(self.layout.feedback("kb", 0, 1)))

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

    def test_node_hint_waits_for_the_actual_command_on_both_panels(self):
        from element_layout import line
        dispatched = []
        self.layout.node_dispatched = dispatched.append
        self.layout.button("mf", 3, True, 1.0, True)
        self.layout.advance(1.01)
        self.assertEqual(dispatched, [])
        self.layout.on_display("mf", 0, 0, line("Menu B"))
        self.layout.advance(1.12)
        self.assertEqual(dispatched, [])
        self.layout.on_display("mf", 0, 4, line("Next Node   Prev Node   Base Mem"))
        self.layout.advance(1.25)
        self.assertEqual(dispatched, [1.25])
        self.layout.open_bt_tool("next-node", 2)
        self.layout.advance(2.1)
        self.assertEqual(dispatched, [1.25, 2.1])
        self.host.button = Mock(return_value=False)
        self.layout.open_bt_tool("next-node", 3)
        self.layout.advance(3.1)
        self.assertEqual(dispatched, [1.25, 2.1])


if __name__ == "__main__":
    unittest.main()

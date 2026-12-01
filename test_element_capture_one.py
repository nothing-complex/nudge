from concurrent.futures import Future
from dataclasses import replace
from pathlib import PureWindowsPath
import unittest

from element_capture_one import CaptureOneSession
from element_focus import CAPTURE_ONE_16_4, CAPTURE_ONE_16_9, CaptureOneWindow
from element_idle import PanelScreens
from element_layout import line, plain


def reply(token="a", route="capture-one", value=0, applied=()):
    key = "exposure" if route == "capture-one" else "film.film-exposure"
    controls = {key: {"value": value, "canReset": True}}
    return {"version": 1, "context": token * 32, "route": route, "status": "ok",
            "controls": controls, "applied": list(applied), "actions": []}


class ManualExecutor:
    def __init__(self):
        self.requests = []

    def submit(self, callback, pid, request):
        future = Future()
        self.requests.append((pid, request, future))
        return future


class CaptureOneTests(unittest.TestCase):
    def setUp(self):
        self.focus = CaptureOneWindow(23, 17, PureWindowsPath(r"C:\Capture One\CaptureOne.exe"),
                                      CAPTURE_ONE_16_4)
        self.executor = ManualExecutor()
        self.session = CaptureOneSession(self.executor, foreground=lambda: self.focus, transport=lambda *args: None)
        self.sessions = {"kb": 1, "mf": 2, "bt": 3}

    def advance(self, now):
        return self.session.update(now, self.sessions)

    def complete(self, result):
        self.executor.requests[-1][2].set_result(result)

    def report(self, now, delta, *, name="kb", buttons=0):
        self.session.input(name, {"deltas": [delta], "buttons": buttons}, now, now)

    def test_focus_change_discards_pending_input_and_late_readback(self):
        self.assertTrue(self.advance(1))
        self.complete(reply())
        self.advance(1.04)
        self.report(1.05, 1)
        self.advance(1.06)
        _, sent, _ = self.executor.requests[-1]
        self.assertEqual(sent["operation"], "apply")
        self.assertEqual(sent["context"], "a" * 32)
        self.assertEqual(sent["changes"], [{"id": "exposure", "delta": 1, "reset": False}])
        self.report(1.07, 2)
        self.focus = None
        self.assertFalse(self.advance(1.08))
        self.complete(reply(value=1, applied=["exposure"]))
        self.advance(1.09)
        self.assertIsNone(self.session.snapshot)
        self.assertFalse(self.session.pending)
        self.assertFalse(self.session.feedback)

    def test_target_change_drops_queued_turns_and_keeps_bank(self):
        self.advance(1)
        self.complete(reply())
        self.advance(1.04)
        self.report(1.05, 0, name="bt")
        self.report(1.06, 0, name="bt", buttons=2)
        self.assertEqual(self.session.bank, "3-Way")
        self.advance(1.2)
        self.report(1.21, 7)
        self.complete(reply("b"))
        self.advance(1.22)
        self.assertEqual(self.session.snapshot.token, "b" * 32)
        self.assertFalse(self.session.pending)
        self.assertEqual(self.session.bank, "3-Way")

    def test_unverified_focus_discards_late_bridge_reply(self):
        self.advance(1)
        self.focus = replace(self.focus, process_id=24, version=(16, 9, 1, 0))
        self.complete(reply(route="film"))
        self.assertTrue(self.advance(1.1))
        self.assertIsNone(self.session.snapshot)
        self.assertEqual(self.session.status, "Unsupported Capture One build")
        self.assertEqual(len(self.executor.requests), 1)

    def test_trial_floating_focus_supersedes_old_reply_and_restores_regular_bank(self):
        self.advance(1)
        self.session.bank = "Geometry"
        self.focus = replace(self.focus, process_id=24, handle=18, version=CAPTURE_ONE_16_9)
        self.complete(reply(route="film"))
        self.advance(1.1)
        self.assertIsNone(self.session.snapshot)
        self.assertEqual(self.executor.requests[-1][:2], (24, {"version": 1, "operation": "snapshot"}))
        self.complete(reply("b", route="film"))
        self.advance(1.11)
        self.assertEqual(self.session.knobs()[0], "film.film-exposure")
        self.report(1.12, 7)
        self.focus = replace(self.focus, handle=19)
        self.advance(1.13)
        self.assertFalse(self.session.pending)
        self.assertEqual(self.executor.requests[-1][1]["operation"], "snapshot")
        self.complete(reply("c"))
        self.advance(1.14)
        self.assertEqual(self.session.bank, "Geometry")
        self.assertEqual(self.session.knobs()[0], "angle")

    def test_film_switch_uses_film_parameter_and_restores_capture_one_bank(self):
        self.advance(1)
        self.session.bank = "Geometry"
        self.complete(reply("f", "film"))
        self.advance(1.04)
        self.report(1.05, 3)
        self.advance(1.06)
        sent = self.executor.requests[-1][1]
        self.assertEqual(sent["changes"][0]["id"], "film.film-exposure")
        self.complete(reply("b"))
        self.advance(1.08)
        self.assertEqual(self.session.bank, "Geometry")
        self.assertEqual(self.session.knobs()[0], "angle")

    def test_only_accepted_readback_replaces_label(self):
        self.advance(1)
        self.complete(reply())
        self.advance(1.04)
        self.report(1.05, 2)
        self.advance(1.06)
        self.complete(reply(value=0.02, applied=["exposure"]))
        self.advance(1.08)
        self.assertIn("0.02", plain(self.session.rows(2)["kb", 0, 1]))
        self.assertIn("Exposure", plain(self.session.rows(5.1)["kb", 0, 1]))

    def test_picker_uses_only_aim_controls_until_sample(self):
        self.advance(1)
        initial = reply()
        initial["actions"] = ["skin.sample", "skin.cancel"]
        initial["controls"].update({key: {"value": 0, "canReset": False}
                                    for key in ("skin.reference_h", "skin.aim_x", "skin.aim_y")})
        self.complete(initial)
        self.advance(1.04)
        self.session.bank = "Skin Tone"
        self.report(1.05, 8, name="mf")
        self.report(1.06, 0, name="mf", buttons=1)
        self.advance(1.07)
        sent = self.executor.requests[-1][1]["changes"]
        self.assertEqual([change["id"] for change in sent], ["skin.aim_x", "skin.sample"])
        self.assertTrue(sent[1]["reset"])

    def test_conditional_film_sliders_keep_their_slots(self):
        self.advance(1)
        first = reply(route="film")
        first["controls"]["film.effect-a"] = {"value": 0, "canReset": True}
        first["controls"]["film.effect-b"] = {"value": 0, "canReset": True}
        self.complete(first)
        self.advance(1.04)
        self.session.film_page = 1
        self.assertEqual(self.session.knobs(), ["film.effect-a", "film.effect-b"])
        self.advance(1.2)
        del first["controls"]["film.effect-a"]
        self.complete(first)
        self.advance(1.24)
        self.assertEqual(self.session.knobs(), ["film.effect-a", "film.effect-b"])
        self.assertNotIn("film.effect-a", self.session.snapshot.values)

    def test_display_override_hides_resolve_updates_until_return(self):
        visible = {}
        screens = PanelScreens(lambda name, display, row, value: visible.update({(name, display, row): value}),
                               ("bt",), enabled=False)
        key = ("bt", 0, 0)
        screens.display(*key, line("Resolve"))
        screens.override({key: line("Capture One")}, 1)
        screens.display(*key, line("Resolve updated"))
        self.assertEqual(visible[key], line("Capture One"))
        screens.override(None, 2)
        self.assertEqual(visible[key], line("Resolve updated"))


if __name__ == "__main__":
    unittest.main()

from decimal import Decimal
import unittest
from unittest.mock import patch

import element_resolve
from element_focus import ProjectWindow
from element_pointer import Pointer
from element_resolve import HdrAdjustment, WritePreview, adjust_black_offset, hold_write
import test_element_readback


class WritePreviewTests(unittest.TestCase):
    def test_no_guess_before_the_helper_has_read_the_field(self):
        preview = WritePreview()
        self.assertIsNone(preview.guess("lift_r", 5, epoch=1))

    def test_guess_follows_the_knob_from_the_last_reading(self):
        preview = WritePreview()
        preview.sent("lift_r", 10)
        self.assertEqual(preview.confirmed("lift_r", 10, Decimal("0.010"), 1), Decimal("0.010"))
        self.assertEqual(preview.guess("lift_r", 5, 1), Decimal("0.015"))
        preview.sent("lift_r", 5)
        # Steps turned while the write runs are added on top of what is in flight.
        self.assertEqual(preview.guess("lift_r", 3, 1), Decimal("0.018"))

    def test_learns_how_far_one_step_moves_the_value(self):
        preview = WritePreview()
        preview.confirmed("hdr_black_offset", None, Decimal("0.000"), 1)
        for value in ("0.020", "0.040", "0.060", "0.080", "0.100", "0.120"):
            preview.sent("hdr_black_offset", 10)
            preview.confirmed("hdr_black_offset", 10, Decimal(value), 1)
        guess = preview.guess("hdr_black_offset", 10, 1)
        self.assertGreater(guess, Decimal("0.130"))
        self.assertLessEqual(guess, Decimal("0.140"))

    def test_reading_shows_steps_still_queued(self):
        preview = WritePreview()
        preview.confirmed("gain_b", None, Decimal("1.000"), 1)
        preview.sent("gain_b", 96, remaining=20)
        self.assertEqual(preview.confirmed("gain_b", 96, Decimal("1.096"), 1), Decimal("1.116"))

    def test_another_epoch_or_an_old_reading_is_not_guessed_from(self):
        preview = WritePreview()
        preview.confirmed("lift_r", None, Decimal("0.010"), 1)
        self.assertIsNone(preview.guess("lift_r", 2, 2))
        with patch.object(element_resolve.time, "monotonic", return_value=element_resolve.time.monotonic() + 5):
            self.assertIsNone(preview.guess("lift_r", 2, 1))


class BlackOffsetWorkerTests(unittest.TestCase):
    start = test_element_readback.ReadWorkerTests.start

    def test_black_offset_uses_the_running_helper(self):
        worker, helpers = self.start(lambda request: {"values": {"hdr_black_offset": 0.012}, "reason": None})
        project = ProjectWindow(42, 7, "Project - DaVinci Resolve")
        now = element_resolve.time.monotonic()
        with patch.object(element_resolve.subprocess, "run") as run:
            for _ in range(2):
                value, status = adjust_black_offset("helper.exe", HdrAdjustment(project, 0, 3, 12, now), worker)
                self.assertEqual((value, status), (Decimal("0.012"), ""))
            run.assert_not_called()
        self.assertEqual(len(helpers), 1)
        self.assertEqual(helpers[0].requests[0]["Field"], "hdr_black_offset")
        self.assertEqual(helpers[0].requests[0]["Change"], "0.012000000")

    def test_black_offset_reports_a_closed_hdr_palette(self):
        worker, _ = self.start(lambda request: {"values": None, "reason": "hdr_unavailable"})
        project = ProjectWindow(42, 7, "Project - DaVinci Resolve")
        value, status = adjust_black_offset("helper.exe", HdrAdjustment(
            project, 0, 3, 1, element_resolve.time.monotonic()), worker)
        self.assertEqual((value, status), (None, "Open HDR"))

    def test_ofx_probe_and_write_share_a_process_and_preserve_64_bit_target(self):
        from test_element_ofx import snapshot
        token = 8685150473203539306
        worker, helpers = self.start(lambda req: {"values": dict(snapshot("Gaussian Blur"), token=token)
                                                if req.get("Op") == "ofx-probe" else
                                                {"fx_input_tick": 1235, "ofx_value": 0.42}})
        project = ProjectWindow(42, 7, "Project - DaVinci Resolve")
        expiry = element_resolve.time.monotonic() + 0.5
        binding, reason = element_resolve.fx_params_probe("helper.exe", project, expiry, worker)
        self.assertIsNone(reason)
        self.assertEqual(binding.token, token)
        worker.fx_param(project, expiry, binding.token, binding.tick, "Strength", "0.025")
        self.assertEqual(len(helpers), 1)
        probe, write = helpers[0].requests
        self.assertEqual(probe, {"Op": "ofx-probe", "Title": project.title, "Handle": project.handle})
        self.assertEqual((write["Target"], write["Input"]), (token, 1234))

    def test_ofx_rows_change_through_the_running_helper(self):
        worker, helpers = self.start(lambda request: {"values": {"ofx_value": 0.5, "fx_input_tick": 99}})
        project = ProjectWindow(42, 7, "Project - DaVinci Resolve")
        values, reason = worker.fx_param(project, element_resolve.time.monotonic() + 0.5, 7, 98, "Blur/Strength",
                                         "0.001250000")
        self.assertIsNone(reason)
        self.assertEqual(values["ofx_value"], Decimal("0.5"))
        request = helpers[0].requests[0]
        self.assertEqual((request["Field"], request["Key"], request["Target"], request["Input"]),
                         ("ofx_param", "Blur/Strength", 7, 98))


class HeldDragTests(unittest.TestCase):
    start = test_element_readback.ReadWorkerTests.start

    def request(self, movement, field="hdr_black_offset"):
        project = ProjectWindow(42, 7, "Project - DaVinci Resolve")
        return HdrAdjustment(project, 0, 3, movement, element_resolve.time.monotonic(), field)

    def test_a_gesture_streams_pixels_then_lets_go(self):
        answers = {"hold": {"values": {"hdr_black_offset": 0.004}}, "release": {"values": {"hdr_black_offset": 0.009}}}
        worker, helpers = self.start(lambda request: answers[request["Op"]])
        for steps in (4, 5):
            self.assertEqual(hold_write(worker, self.request(steps)), (Decimal("0.004"), ""))
        self.assertTrue(worker.holding)
        values, reason = worker.release()
        self.assertEqual(values["hdr_black_offset"], Decimal("0.009"))
        self.assertFalse(worker.holding)
        self.assertEqual([(r["Op"], r.get("Change")) for r in helpers[0].requests],
                         [("hold", "4"), ("hold", "5"), ("release", None)])
        self.assertEqual(worker.release(), ({}, "not_held"))

    def test_a_field_that_cannot_be_held_falls_back_to_plain_writes(self):
        worker, _ = self.start(lambda request: {"values": None, "reason": "hdr_read_only"})
        self.assertEqual(hold_write(worker, self.request(3, "lift_r")), (None, "fallback"))
        self.assertFalse(worker.holding)

    def test_the_users_mouse_ends_the_grip(self):
        worker, _ = self.start(lambda request: {"values": None, "reason": "mouse_moved"})
        self.assertEqual(hold_write(worker, self.request(3)), (None, "Mouse moved"))
        self.assertFalse(worker.holding)

    def test_closing_mid_gesture_never_leaves_the_button_down(self):
        worker, _ = self.start(lambda request: {"values": {"lift_r": 0.1}} if request["Op"] == "hold" else None)
        hold_write(worker, self.request(2, "lift_r"))
        with patch.object(element_resolve, "release_left_button") as release, \
                patch.object(element_resolve, "READ_TIMEOUT", 0.01):
            worker.send = lambda command, timeout: ({}, "automation_unavailable")
            worker.close()
        release.assert_called_once()
        self.assertFalse(worker.holding)


class PointerTickTests(unittest.TestCase):
    def test_moves_and_clicks_are_timed_separately(self):
        pointer = Pointer()
        pointer.available = False
        ticks = iter((1000, 2000))
        pointer.tick = lambda: next(ticks)
        pointer.move(10, 0)
        self.assertEqual((pointer.moved_at, pointer.clicked_at), (1000, 0))
        pointer.click("left", False)
        self.assertEqual(pointer.clicked_at, 0)
        pointer.click("left", True)
        self.assertEqual(pointer.clicked_at, 2000)


if __name__ == "__main__":
    unittest.main()

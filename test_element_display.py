import ctypes as ct
from ctypes import wintypes as wt
import types
import unittest
from unittest.mock import Mock, call, patch

import element_display
import element_hid
from element_display import ElementDevices, ElementPanel, MfDisplay, element_cells_report, element_row_report, mf_line_report
from element_hid import ELEMENT_GEOMETRY, WindowsHid, decode_element, decode_mf


class MfDisplayPacketTests(unittest.TestCase):
    def test_full_line_report(self):
        report = mf_line_report(1, 4, "Lift +1")
        self.assertEqual(report, bytes.fromhex("00 01 01 04 00 20") + b"Lift +1" + b" " * 25 + bytes(27))

    def test_changed_characters_keep_their_column_and_native_glyph(self):
        report = element_cells_report("mf", 1, 4, 9, b"\xa0")
        self.assertEqual(report, bytes.fromhex("00 01 01 04 09 01 a0") + bytes(58))
        with self.assertRaises(ValueError):
            element_cells_report("mf", 1, 4, 32, b"A")

    def test_rejects_invalid_display_row_and_text(self):
        for display, row, text in ((2, 0, "A"), (0, 5, "A"), (0, 0, "A" * 33),
                                   (0, 0, "\n"), (0, 0, "caf\u00e9")):
            with self.subTest(display=display, row=row, text=text), self.assertRaises(ValueError):
                mf_line_report(display, row, text)

    def test_decode_signed_axes_and_mask(self):
        report = bytes.fromhex("00 01 08 f0 80 7f fe aa bb cc dd ee ff 04 05 06")
        self.assertEqual(decode_mf(report), {"deltas": (-128, 127, -2), "buttons": 0x100801})
        for invalid in (report[:-1], b"\x01" + report[1:]):
            with self.assertRaises(ValueError):
                decode_mf(invalid)


class MfDisplaySessionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(element_display.sys, "platform", "win32"))
        self.hub = self.enterContext(patch.object(element_display, "tangent_hub_running", return_value=False))
        self.enterContext(patch.object(element_display, "claim_mf_display"))
        self.hid_factory = self.enterContext(patch.object(element_display, "WindowsHid"))
        self.hid = self.hid_factory.return_value
        self.hid.devices.return_value = [(0xFA1C, "tk", ""), (0xFA1A, "mf", "")]
        self.hid.open_display.return_value = 123
        self.hid.capabilities.return_value = types.SimpleNamespace(input_bytes=16, output_bytes=65)

    def test_hub_prevents_open(self):
        self.hub.return_value = True
        with self.assertRaisesRegex(OSError, "Close Tangent Hub"), MfDisplay():
            pass
        self.hid_factory.assert_not_called()

    def test_hub_start_prevents_write(self):
        clock = [10.0]
        with patch.object(element_display.time, "monotonic", lambda: clock[0]), MfDisplay() as display:
            self.hub.return_value = True
            clock[0] += element_display.HUB_CHECK_INTERVAL
            with self.assertRaisesRegex(OSError, "Tangent Hub is running"):
                display.write_line(0, 0, "Lift")
        self.hid.write_report.assert_not_called()
        self.hid.close.assert_called_once_with(123)

    def test_panel_pace_writes_back_to_back_and_checks_hub_twice_a_second(self):
        clock = [10.0]
        with (patch.object(element_display.time, "monotonic", lambda: clock[0]),
              patch.object(element_display.time, "sleep") as sleep, MfDisplay() as display):
            self.hub.reset_mock()
            for row in range(5):
                clock[0] += 0.016
                self.assertTrue(display.write_line(0, row, f"Row {row}"))
            self.hub.assert_not_called()
            clock[0] += element_display.HUB_CHECK_INTERVAL
            self.assertTrue(display.write_line(1, 0, "Row 5"))
            self.hub.assert_called_once()
        sleep.assert_not_called()
        self.assertEqual(self.hid.write_report.call_count, 6)

    def test_fixed_pause_remains_available_for_comparison(self):
        with (patch.object(element_display.time, "monotonic", return_value=42),
              patch.object(element_display.time, "sleep") as sleep,
              ElementPanel("mf", write_interval_ms=75) as display):
            self.assertTrue(display.write_line(0, 0, "Lift"))
            self.assertTrue(display.write_line(0, 1, "Gamma"))
        sleep.assert_called_once()
        self.assertAlmostEqual(sleep.call_args.args[0], 0.075)

    def test_bad_report_size_closes_handle(self):
        self.hid.capabilities.return_value.output_bytes = 26
        with self.assertRaisesRegex(OSError, "Unexpected Element-Mf HID report size"), MfDisplay():
            pass
        self.hid.close.assert_called_once_with(123)

    def test_writes_different_rows_and_suppresses_repeated_rows(self):
        with (patch.object(element_display.time, "monotonic", return_value=42),
              patch.object(element_display.time, "sleep") as sleep, MfDisplay() as display):
            self.hid.open_display.assert_called_once_with("mf")
            self.assertTrue(display.write_line(0, 0, "Lift"))
            self.assertFalse(display.write_line(0, 0, "Lift"))
            self.assertTrue(display.write_line(0, 1, "Lift"))
        self.assertEqual(self.hid.write_report.call_count, 2)
        self.assertEqual(self.hid.write_report.call_args.args[:2], (123, mf_line_report(0, 1, "Lift")))
        sleep.assert_not_called()
        self.hid.close.assert_called_once_with(123)

    def test_partial_updates_start_from_a_complete_row(self):
        with (patch.object(element_display.time, "monotonic", return_value=42),
              patch.object(element_display.time, "sleep"),
              ElementPanel("mf", write_interval_ms=50, partial_rows=True) as display):
            self.assertTrue(display.write_line(1, 4, "KEEP A KEEP"))
            self.assertTrue(display.write_line(1, 4, "KEEP B KEEP"))
            self.assertFalse(display.write_line(1, 4, "KEEP B KEEP"))
            self.assertAlmostEqual(display.next_write, 42.05)
        reports = [event.args[1] for event in self.hid.write_report.call_args_list]
        self.assertEqual(reports, [
            mf_line_report(1, 4, "KEEP A KEEP"), element_cells_report("mf", 1, 4, 5, b"B")
        ])

    def test_animation_can_write_a_single_character_then_restore_a_full_live_row(self):
        prefix = b"123ABC".ljust(32)
        frame = b"123DBC".ljust(32)
        live = b"Master Offset".ljust(32)
        with patch.object(element_display.time, "sleep"), MfDisplay() as display:
            display.write_row(1, 4, prefix, partial=True)
            display.write_row(1, 4, frame, partial=True)
            display.write_row(1, 4, live)
        reports = [event.args[1] for event in self.hid.write_report.call_args_list]
        self.assertEqual(reports, [
            element_row_report("mf", 1, 4, prefix), element_cells_report("mf", 1, 4, 3, b"D"),
            element_row_report("mf", 1, 4, live),
        ])


class ElementReportsTests(unittest.TestCase):
    def test_native_layout_per_panel(self):
        report = bytes.fromhex("00 93 c7 b1 80 7f fe 00 30 d0 ff 20 e0 a0 60 01")
        cases = {
            "tk": (1, 0x93, (-128, 127, -2, 0, 48, -48, -1, 32, -32)),
            "mf": (2, 0x11c793, (-128, 127, -2)),
            "kb": (1, 0x0793, (-128, 127, -2, 0, 48, -48, -1, 32, -32, -96, 96, 1)),
            "bt": (1, 0x0793, ()),
        }
        for panel, (displays, buttons, deltas) in cases.items():
            with self.subTest(panel=panel):
                geometry = ELEMENT_GEOMETRY[panel]
                self.assertEqual((geometry.displays, geometry.rows, geometry.columns), (displays, 5, 32))
                self.assertEqual(decode_element(panel, report), {"deltas": deltas, "buttons": buttons})
                self.assertEqual(decode_element(panel, bytes(16))["buttons"], 0)

    def test_oled_glyphs_and_padding_per_panel(self):
        glyphs = bytes(range(0x80, 0xA0))
        for panel, geometry in ELEMENT_GEOMETRY.items():
            with self.subTest(panel=panel):
                display = geometry.displays - 1
                self.assertEqual(element_row_report(panel, display, 4, glyphs),
                                 bytes((0, 1, display, 4, 0, 32)) + glyphs + bytes(27))
                for args in ((display + 1, 4, glyphs), (display, 5, glyphs), (display, 0, glyphs[:-1])):
                    with self.assertRaises(ValueError):
                        element_row_report(panel, *args)


class ElementDevicesTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(element_display.sys, "platform", "win32"))
        self.enterContext(patch.object(element_display, "tangent_hub_running", return_value=False))
        self.release = {panel: Mock() for panel in ELEMENT_GEOMETRY}
        self.enterContext(patch.object(element_display, "claim_panel_display", self.release.__getitem__))
        self.hid_factory = self.enterContext(patch.object(element_display, "WindowsHid"))
        self.hid = self.hid_factory.return_value
        self.devices = [(geometry.pid, panel, "") for panel, geometry in ELEMENT_GEOMETRY.items()]
        self.hid.devices.return_value = self.devices
        self.handles = {panel: 100 + index for index, panel in enumerate(ELEMENT_GEOMETRY)}
        self.hid.open_display.side_effect = self.handles.__getitem__
        self.hid.capabilities.return_value = types.SimpleNamespace(input_bytes=16, output_bytes=65)

    def test_four_distinct_sessions_with_input_and_output(self):
        reports = {
            self.handles[name]: bytes((0, index, 0, 0, index)) + bytes(11)
            for index, name in enumerate(ELEMENT_GEOMETRY, start=1)
        }
        self.hid.read_report.side_effect = lambda handle, size, deadline: reports[handle]
        payload = b"\xC1" * 32
        with ElementDevices() as devices:
            self.assertEqual(set(devices), set(ELEMENT_GEOMETRY))
            for name, panel in devices.items():
                handle = self.handles[name]
                self.assertEqual(panel.read_input(), decode_element(name, reports[handle]))
                self.assertTrue(panel.write_row(0, 4, payload))
                self.assertEqual(self.hid.write_report.call_args.args[:2], (handle, element_row_report(name, 0, 4, payload)))
                self.assertFalse(panel.write_row(0, 4, payload))
        self.hid.devices.assert_called_once()
        self.assertEqual(self.hid.close.call_args_list, [call(handle) for handle in reversed(tuple(self.handles.values()))])
        self.assertEqual(len(devices), 0)
        for release in self.release.values():
            release.assert_called_once_with()

    def test_missing_or_duplicate_panel_rejects_entire_batch_before_opening(self):
        for interfaces in (self.devices[:-1], self.devices + [self.devices[-1]]):
            with self.subTest(interfaces=interfaces):
                self.hid.devices.return_value = interfaces
                devices = ElementDevices()
                with self.assertRaisesRegex(OSError, "Expected one Element-Bt HID interface"), devices:
                    pass
                self.assertEqual(len(devices), 0)
                self.hid.open_display.assert_not_called()

    def test_failure_closes_already_open_panels_and_releases_locks(self):
        good_caps = self.hid.capabilities.return_value
        bad_caps = types.SimpleNamespace(input_bytes=16, output_bytes=64)
        self.hid.capabilities.side_effect = [good_caps, bad_caps]
        devices = ElementDevices(("tk", "mf"))
        with self.assertRaisesRegex(OSError, "Unexpected Element-Mf HID report size"), devices:
            pass
        self.assertEqual(len(devices), 0)
        self.assertEqual(self.hid.close.call_args_list, [call(self.handles["mf"]), call(self.handles["tk"])])
        self.release["tk"].assert_called_once_with()
        self.release["mf"].assert_called_once_with()


class HidTransferTests(unittest.TestCase):
    def setUp(self):
        self.hid = WindowsHid.__new__(WindowsHid)
        self.hid.create_event = Mock(return_value=100)
        self.hid.cancel = Mock()
        self.hid.close = Mock()
        self.hid.result = Mock()
        self.operation = Mock(return_value=False)
        self.buffer = ct.create_string_buffer(16)
        self.enterContext(patch.object(element_hid.time, "monotonic", return_value=42))

    def test_read_completed_as_cancel_was_requested(self):
        def finish(handle, request, count, wait):
            ct.cast(count, ct.POINTER(wt.DWORD)).contents.value = 16
            return True

        self.hid.result.side_effect = finish
        with patch.object(element_hid.ct, "get_last_error", return_value=997, create=True):
            self.assertEqual(self.hid.transfer(self.operation, 1, self.buffer, 16, 42), 16)
        self.hid.cancel.assert_called_once()
        self.hid.close.assert_called_once_with(100)

    def test_cancelled_read_returns_timeout(self):
        self.hid.result.return_value = False
        with patch.object(element_hid.ct, "get_last_error", side_effect=[997, 995], create=True):
            self.assertIsNone(self.hid.transfer(self.operation, 1, self.buffer, 16, 42))
        self.hid.cancel.assert_called_once()
        self.hid.close.assert_called_once_with(100)


if __name__ == "__main__":
    unittest.main()
class RippleSessionTests(unittest.TestCase):
    def test_windows_detects_ripple_read_only_and_hands_off_to_tk(self):
        from types import SimpleNamespace
        from element_display import ElementPanel
        from element_hid import RIPPLE_PID

        hid = Mock()
        ripple = (RIPPLE_PID, "ripple-path", "")
        tk = (ELEMENT_GEOMETRY["tk"].pid, "tk-path", "")
        hid.devices.return_value = [ripple]
        hid.capabilities.return_value = SimpleNamespace(input_bytes=12, output_bytes=65)
        hid.read_report.return_value = b"\0\x04" + bytes(10)
        with (patch("element_display.sys.platform", "win32"),
              patch("element_display.tangent_hub_running", return_value=False),
              patch("element_display.claim_panel_display") as claim):
            with ElementPanel("tk", hid=hid, auto_ripple=True) as panel:
                self.assertEqual(panel.device, "ripple")
                self.assertEqual(panel.read_input()["buttons"], 2)
                self.assertFalse(panel.write_row(0, 0, bytes(32)))
                hid.open.assert_called_once_with("ripple-path", capture=True)
                hid.open_display.assert_not_called()
                hid.write_report.assert_not_called()
                hid.devices.return_value = [tk, ripple]
                panel.next_device_check = 0
                with self.assertRaisesRegex(OSError, "Switching"):
                    panel.read_input()
            claim.return_value.assert_called_once()
            hid.capabilities.return_value.input_bytes = 16
            with ElementPanel("tk", hid=hid, auto_ripple=True) as panel:
                self.assertEqual(panel.device, "tk")
                hid.open_display.assert_called_once_with("tk-path")

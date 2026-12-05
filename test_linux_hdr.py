from decimal import Decimal
import time
import unittest
from unittest.mock import Mock

from element_focus import ProjectWindow
from element_linux_hdr import ACCESSIBLE, ACTION, CHECKED_OR_SELECTED, COMPONENT, LinuxBlackOffset, SHOWING_VISIBLE, VALUE
from element_resolve import HdrAdjustment, HdrOpen


class BlackOffsetTest(unittest.TestCase):
    def test_palette_action_checks_focus_confirms_state_and_is_idempotent(self):
        reader, project = self.fixture(True)
        hdr = (":1.2", "/HDR")
        window = (":1.2", "/window")
        reader.project_window = Mock(return_value=window)
        reader.children = Mock(side_effect=lambda ref: (hdr,) if ref == window else ())
        reader.property = Mock(side_effect=lambda ref, iface, name: "HDR" if name == "Name" else "")
        checked = False

        def action(ref, interface, method, signature="", body=(), **kwargs):
            nonlocal checked
            if method == "GetRoleName":
                return ("toggle button",)
            if method == "GetState":
                return ([SHOWING_VISIBLE | (CHECKED_OR_SELECTED if checked else 0)],)
            if method == "GetActions":
                return ([("click", "", "")],)
            if method == "DoAction":
                self.assertEqual((ref, interface, signature, body), (hdr, ACTION, "i", (0,)))
                checked = True
                return (True,)
            return ()

        reader.call = Mock(side_effect=action)
        reader.pointer.owns_focus.return_value = False
        self.assertEqual(reader.open_palette(HdrOpen(project, 0, time.monotonic()), lambda: True),
                         "HDR unavailable")
        self.assertFalse(checked)
        reader.pointer.owns_focus.return_value = True
        for _ in range(2):
            self.assertEqual(reader.open_palette(HdrOpen(project, 0, time.monotonic()), lambda: True),
                             "HDR Wheels open")
        writes = [call for call in reader.call.call_args_list if call.args[2] == "DoAction"]
        self.assertEqual(len(writes), 1)

    def test_palette_pointer_requires_the_identified_atspi_button_at_the_click_point(self):
        reader, project = self.fixture(True)
        window, button = (":1.2", "/window"), (":1.2", "/hdr")
        focus = lambda: True
        reader.call.side_effect = lambda ref, iface, method, *args: (
            ((10, 10, 20, 10),) if method == "GetExtents" else ((":1.2", "/other"),))
        self.assertFalse(reader.click_palette_button(project, window, button, focus))
        reader.pointer.click_at.assert_not_called()
        reader.call.side_effect = lambda ref, iface, method, *args: (
            ((10, 10, 20, 10),) if method == "GetExtents" else (button,))
        reader.pointer.click_at.return_value = True
        self.assertTrue(reader.click_palette_button(project, window, button, focus))
        reader.pointer.click_at.assert_called_once_with(project, (10, 10, 20, 10), focus)

    def fixture(self, writable):
        reader = LinuxBlackOffset()
        project = ProjectWindow(1, 2, "DaVinci Resolve Studio - QA")
        label = (":1.2", "/label")
        field = (":1.2", "/field")
        reader.cached_project, reader.cached_field = project, (label, field, writable)
        reader.bus = Mock()
        reader.pointer = Mock()
        reader.visible = Mock(return_value=True)
        value = Decimal("0.013")

        def property(ref, interface, name):
            if ref == label:
                return "Blk/Offset"
            if interface == ACCESSIBLE or name == "CurrentValue":
                return str(value)
            return -1 if name == "MinimumValue" else 1

        def call(ref, interface, method, signature="", body=()):
            nonlocal value
            if interface == COMPONENT:
                return ((10, 10, 20, 10),)
            if method == "Set":
                value = Decimal(str(body[2][1]))
            return ()

        def pointer(project, bounds, pixels, valid):
            nonlocal value
            if not valid():
                return False
            value = Decimal(0) if pixels is None else value + Decimal(pixels) / 1000
            return True

        reader.property = Mock(side_effect=property)
        reader.call = Mock(side_effect=call)
        reader.pointer.adjust_at.side_effect = pointer
        return reader, project

    def test_writes_fractional_value_and_confirms_reset(self):
        reader, project = self.fixture(True)
        valid = lambda: True
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, -2.5, time.monotonic()), valid),
                         (Decimal("0.0105"), ""))
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, None, time.monotonic()), valid),
                         (Decimal(0), ""))
        self.assertEqual(reader.call.call_args.args[4], (VALUE, "CurrentValue", ("d", 0.0)))

    def test_read_only_field_uses_current_bounds_and_refuses_hidden_field(self):
        reader, project = self.fixture(False)
        valid = lambda: True
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, 4, time.monotonic()), valid),
                         (Decimal("0.017"), ""))
        reader.visible.return_value = False
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, None, time.monotonic()), valid),
                         (None, "Open HDR"))
        reader.pointer.adjust_at.assert_called_once()

    def test_expired_input_cannot_write_after_target_change(self):
        reader, project = self.fixture(True)
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, None, time.monotonic() - 1), lambda: True),
                         (None, "Turn again"))
        self.assertEqual(reader.adjust(HdrAdjustment(project, 0, 0, None, time.monotonic()), lambda: False),
                         (None, "Turn again"))
        reader.call.assert_not_called()

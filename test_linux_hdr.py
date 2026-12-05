from decimal import Decimal
import time
import unittest
from unittest.mock import Mock

from element_focus import ProjectWindow
from element_linux_hdr import ACCESSIBLE, COMPONENT, LinuxBlackOffset, VALUE
from element_resolve import HdrAdjustment


class BlackOffsetTest(unittest.TestCase):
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

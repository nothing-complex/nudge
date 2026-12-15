"""Cross-platform route checks. No Resolve desktop or panel is touched."""
from decimal import Decimal
import sys
import unittest
from unittest.mock import Mock, patch

from element_edit import ResolveView
from element_layout import ElementLayout, plain
from element_linux_effects import inspect, number
from element_linux_input import recorded_shortcut
from element_linux_palette import View
from element_linux_remote import LinuxRemoteColor, RGB_GROUP, WHEEL_COLORS, state_values
from element_ofx import FxBinding, FxParam


class ParityTests(unittest.TestCase):
    def setUp(self):
        self.layout = ElementLayout(None, Mock())
        self.layout.active = True
        self.layout.resolve_color_action = Mock()
        self.layout.set_rgb_channel = Mock()
        self.panel = Mock()
        self.panel.take_values.return_value = {4: 0., 8: 0., 12: 1.}
        self.color = LinuxRemoteColor(self.layout, self.panel, None)
        self.view = ResolveView("color", "lab", "timeline", clip_id="clip")
        self.color.update("Lab", self.view, 1.)

    def turn(self, i, amount=20, button=0, now=1.1):
        self.color.input("kb", button, button, (0,)*i + (amount,) + (0,)*(11-i), now, True, now)

    def test_saturated_primary_and_extra_sizing_fields_never_send_address_zero(self):
        for i, field in ((2, "saturation"), (3, "hue"), (4, "luma_mix")):
            self.turn(i)
            self.assertEqual(self.layout.set_rgb_channel.call_args.args[:2], (field, i))
        self.color.enqueue("Sizing", None, 1.12)
        self.turn(7, now=1.14)
        self.assertEqual(self.layout.set_rgb_channel.call_args.args[:2], ("sizing:7", 7))
        self.panel.turn.assert_not_called()

    def test_clip_banks_match_windows_positions(self):
        for bank, base in (("High Clip", 6), ("Low Clip", 4)):
            self.color.enqueue(bank, None, 1.04)
            for i, index in ((0, base), (9, base+1)):
                for offset, channel in enumerate("RGB"):
                    self.turn(i+offset)
                    self.assertEqual(self.layout.set_rgb_channel.call_args.args[:2],
                                     (f"curves:{index}:{channel}", i+offset))
                    self.turn(i+offset, 0, 1 << (i+offset))
                    self.assertIsNone(self.layout.set_rgb_channel.call_args.args[2])
            for i, index in ((3, base), (8, base+1)):
                self.assertEqual(self.color.knob(i).visual, f"curves:{index}")
            for i in (4, 5, 6, 7):
                self.assertIsNone(self.color.knob(i))

    def test_unconfirmed_soft_channel_cannot_drag(self):
        from element_linux_palette import LinuxPalette
        from element_resolve import HdrAdjustment
        import time
        palette = LinuxPalette()
        frame = Mock()
        frame.soft_channel.return_value = (10, 123, "master")
        palette.capture = Mock(return_value=(75, 4, frame))
        palette.gesture = Mock(return_value=True)
        request = HdrAdjustment(1, 1, 1, 5, time.monotonic(), "curves:6:G")
        with patch("element_linux_palette.time.sleep"):
            result = palette.adjust(request, lambda: True)
        self.assertIsNone(result[0])
        self.assertEqual(palette.gesture.call_count, 1)
        self.assertEqual(palette.gesture.call_args.args[-2:], (160, 136))
        frame.control.assert_not_called()

    def test_rgb_all_nine_and_reset(self):
        self.color.enqueue(RGB_GROUP, None, 1.04)
        for i, field in enumerate(sum(WHEEL_COLORS, ())):
            self.turn(i)
            self.assertEqual(self.panel.turn.call_args.args[0], 0x01DB+field)
            self.turn(i, 0, 1 << i)
            self.panel.press.assert_called_with(0x02DB+field)

    def test_known_fx_pins_and_reject_preselection_reports(self):
        from dataclasses import replace
        p = replace(self.layout.preferences, ofx_auto=True, assignments={"Color/kb/OFX/4":"strength",
                                                                       "Color/kb/OFX/0":"off"})
        self.layout.apply_preferences(p)
        self.color.update("Lab", self.view, 1.02)
        b = FxBinding("Gaussian Blur", True, 350, 0, (FxParam("Strength", "", "Strength", Decimal(".4")),))
        self.color.observe_fx(b, 1.08)
        self.assertIn("Strength", plain(self.color.feedback("kb", 0, 2)))
        self.turn(4, now=1.06)
        self.layout.set_rgb_channel.assert_not_called()
        self.turn(4)
        self.assertEqual(self.layout.set_rgb_channel.call_args.args[:2], ("linuxfx:350:Strength", 4))
        self.color.enqueue("b", None, 1.15)
        self.color.observe_fx(b, 1.2)
        self.assertEqual(self.color.knob_title(), "Primary B")
        self.color.observe_fx(replace(b,token=351), 1.6)
        self.assertIn("351:", self.color.knob(4).visual)
        self.color.update(None, None, 1.7)
        self.assertIsNone(self.color.fx_bank)
        self.assertFalse(self.color.ready)

    def test_studio_x11_window_type_rejects_dialogs_and_transients(self):
        from element_linux_focus import project_type
        atoms = {"_NET_WM_WINDOW_TYPE_NORMAL": 266, "_KDE_NET_WM_WINDOW_TYPE_OVERRIDE": 267}
        for kind in ([266], [267, 266]):
            self.assertTrue(project_type(atoms, kind, ()))
            self.assertFalse(project_type(atoms, kind, [33]))
        for kind in ([], [267], [268, 266], [267, 268, 266], [266, 268]):
            self.assertFalse(project_type(atoms, kind, ()))

    def test_expansion_needs_an_explicit_single_page_press(self):
        from dataclasses import replace
        p = replace(self.layout.preferences, ofx_auto=True, assignments={"Color/bt/Tools/0": "ofx-knobs"})
        self.layout.apply_preferences(p)
        self.color.update("Lab", self.view, 1.02)
        self.color.observe_fx(FxBinding("QA", True, 44, 0,
                                       (FxParam("Mode", "", "Mode", Decimal(1)),)), 1.05)
        self.layout.resolve_color_action.assert_not_called()
        self.color.input("bt", 1, 1, (), 1.16, True, 1.16)
        self.layout.resolve_color_action.assert_called_once_with("linux-expand:44", 1.16)
        self.assertIsNone(self.color.fx.binding)

    def test_expansion_refuses_target_changes(self):
        from element_linux_effects import Effects
        from types import SimpleNamespace
        def found(view, *, collapsed):
            collapsed.append(142)
            return SimpleNamespace(token=44), {}
        visual = Mock()
        frame = (3, 0, View(bytes(840*300), 840))
        visual.capture.return_value = frame
        request = SimpleNamespace(action="linux-expand:33", project=object(), deadline=float("inf"))
        with patch("element_linux_effects.scan", side_effect=found), \
                patch("element_linux_effects.selected_node", side_effect=[11, 12]), \
                patch("element_linux_effects.fingerprint", return_value="ab53c745b9e03346"):
            self.assertEqual(Effects(visual).expand(request, lambda: True), "Re-arm FX")
            request.action = "linux-expand:44"
            self.assertEqual(Effects(visual).expand(request, lambda: True), "Re-arm FX")
        visual.gesture.assert_not_called()
        with patch("element_linux_effects.scan", side_effect=found), \
                patch("element_linux_effects.selected_node", return_value=11), \
                patch("element_linux_effects.fingerprint", return_value="ab53c745b9e03346"), \
                patch("element_linux_effects.time.sleep"):
            def repaint(y):
                pixels = bytearray(frame[2].data)
                pixels[840*y+640] = 220
                return (3, 0, View(bytes(pixels), 840))
            for y in (95, 142):
                visual.capture.side_effect = [frame, repaint(y)]
                Effects(visual).expand(request, lambda: True)
                visual.gesture.assert_not_called()
            visual.capture.side_effect = [frame, repaint(120)]
            Effects(visual).expand(request, lambda: True)
        self.assertEqual(visual.gesture.call_args.args[3:], (443, 142))

    def test_inspector_control_types_and_bank_navigation(self):
        from dataclasses import replace
        p = replace(self.layout.preferences, ofx_auto=True, assignments={
            "Color/bt/Tools/0": "ofx-knobs", "OFX/bt/QA/2": "toggle|Switch"})
        self.layout.apply_preferences(p)
        self.color.update("Lab", self.view, 1.02)
        entries = [FxParam("Switch", "", "Switch", Decimal(0), kind="toggle"),
                   FxParam("Mode", "", "Mode", Decimal(0), kind="option", text="First")]
        entries.extend(FxParam(str(i), "", str(i), Decimal(1)) for i in range(15))
        self.color.observe_fx(FxBinding("QA", True, 44, 0, tuple(entries)), 1.05)
        self.assertIn("1/2", self.color.knob_title())
        self.turn(0, 20)
        self.layout.set_rgb_channel.assert_not_called()
        self.turn(0, 0, 1)
        self.layout.set_rgb_channel.assert_called_with("linuxfx:44:Switch", 0, None, 1.1)
        self.turn(1, 15)
        self.layout.set_rgb_channel.assert_called_with("linuxfx:44:Mode", 1, 1, 1.1)
        self.assertIn("Switch", self.color.tool(2))
        self.color.input("bt",4,4,(),1.14,True,1.14)
        self.layout.set_rgb_channel.assert_called_with("linuxfx:44:Switch", 14, None, 1.14)
        self.color.input("bt",1,1,(),1.16,True,1.16)
        self.assertIn("2/2",self.color.knob_title())
        self.assertNotEqual(self.color.knob(0).visual, "linuxfx:44:Switch")
        self.turn(0, now=1.15)
        self.layout.set_rgb_channel.assert_called_with("linuxfx:44:Switch", 14, None, 1.14)

    def test_inspector_requires_legible_numbers_and_stable_labels(self):
        from element_linux_ocr import label, decimal
        with patch("element_linux_ocr.text", side_effect=[("Hue",92),("Hue",90)]):
            self.assertEqual(label(b"", 30),"Hue")
        with patch("element_linux_ocr.text", side_effect=[("Gain",91),("Grain",92)]):
            self.assertIsNone(label(b"", 30))
        with patch("element_linux_ocr.text",return_value=("1.23",40)):
            self.assertIsNone(decimal(b"",30))
        with patch("element_linux_ocr.text",return_value=("NaN",95)):
            self.assertIsNone(decimal(b"",30))
        with patch("element_linux_ocr.text",return_value=("-2.350",90)):
            self.assertEqual(decimal(b"",30),Decimal("-2.350"))

    def test_small_motion_accumulates_and_clears(self):
        self.assertEqual([self.color.steps("sample", .1, 1+i/100) for i in range(10)].count(1), 1)
        self.color.enqueue("b", None, 1.1)
        self.assertFalse(self.color.fractions)

    def test_invalid_visual_target_and_unreadable_value(self):
        v = View(bytes(800*720), 800)
        self.assertIsNone(v.control("primaries", 3))
        self.assertIsNone(number(v, 350, 190))
        self.assertIsNone(inspect(v))

    def test_hdr_follows_then_returns_to_previous_bank(self):
        self.color.enqueue("b", None, 1.01)
        self.color.follow({"Primary A"})
        self.color.follow({"HDR Wheels"})
        self.assertEqual(self.color.knob(0).visual, "hdr_black_offset")
        self.assertEqual(self.color.knob(1).visual, "hdr:sliderTemperature")
        self.color.follow({"Primary A"})
        self.assertEqual(self.color.knob_title(), "Primary B")

    def test_submenu_and_key_release_path(self):
        self.color.input("bt", 1 << 6, 1 << 6, (), 1.01, True, 1.01)
        self.assertEqual(self.color.tool(0), "Prev Node")
        from element_layout import BT_B
        self.color.tool_modifier(BT_B, 1.05)
        self.assertEqual(self.color.tool(6), "Nodes")

    def test_native_mf_mapping_has_bounded_jog_and_stop_drops_queued_turn(self):
        self.color.editor = Mock()
        self.color.executor = Mock()
        self.color.scrub(80, 1.02)
        self.assertGreater(self.color.pending_jog[0], 0)
        self.color.scrub(-80, 1.04)
        self.assertLess(self.color.pending_jog[0], 0)
        self.color.cancel_timeline()
        self.color.update("Lab", self.view, 1.05)
        self.color.executor.submit.assert_not_called()
        self.color.scrub(-80, 1.06)
        self.color.update("Lab", self.view, 1.07)
        self.assertLess(self.color.executor.submit.call_args.args[-2], 0)

    def test_custom_key_capture(self):
        self.assertEqual(recorded_shortcut("c", 0), (0, 67))
        self.assertEqual(recorded_shortcut("F2", 5), (5, 113))
        self.assertIsNone(recorded_shortcut("c", 64))
        self.assertIsNone(recorded_shortcut("Alt_L", 0))

    def test_modes_and_truncated_packets(self):
        import struct
        for mode in (0x22, 0x24):
            data = struct.pack("<IBIIBfI", 1, mode, 9, 25, 3, 0.125, 0)
            self.assertEqual(state_values(data), {25: .125})
            self.assertFalse(state_values(data[:15]))

    @unittest.skipUnless(sys.platform == "linux", "Linux-only session socket")
    def test_only_same_user_can_request_settings(self):
        import socket
        from element_linux_session import same_user
        a, b = socket.socketpair()
        with a, b:
            self.assertTrue(same_user(a))
            with patch("element_linux_session.os.getuid", return_value=-1):
                self.assertFalse(same_user(a))

@unittest.skipUnless(sys.platform == "linux", "SO_PEERCRED is a Linux interface")
class ProtectedResolveTests(unittest.TestCase):
    def test_only_accept_fresh_matching_process_and_socket_from_privileged_peer(self):
        import json
        import os
        import struct
        from pathlib import Path
        import element_linux_focus as focus
        pid, uid = os.getpid(), os.getuid()
        exe = Path("/opt/resolve/bin/resolve")
        start = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]
        with patch.object(focus.socket, "socket") as sock:
            channel = sock.return_value.__enter__.return_value
            channel.recv.return_value = json.dumps([pid, uid, str(exe), start, True, ["42"]]).encode()
            channel.getsockopt.return_value = struct.pack("3i", 1, 1000, 1000)
            self.assertIsNone(focus._protected_owner(exe))
            channel.recv.assert_not_called()
            channel.getsockopt.return_value = struct.pack("3i", 1, 0, 0)
            self.assertEqual(focus._protected_owner(exe, pid, inode="42", single=True), pid)
            self.assertIsNone(focus._protected_owner(exe, pid, inode="43"))
            self.assertIsNone(focus._protected_owner(exe, pid + 1))
            self.assertIsNone(focus._protected_owner(Path("/wrong/resolve")))
            for changed in ([pid, uid, str(exe), "old", True, []], [pid, uid, str(exe), start, False, []],
                            [pid, uid+1, str(exe), start, True, []], []):
                channel.recv.return_value = json.dumps(changed).encode()
                self.assertIsNone(focus._protected_owner(exe, pid, single=True))

    def test_only_include_approved_loopback_and_owned_panel_socket(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import nudge_verify
        with TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "net").mkdir()
            (target / "fd").mkdir()
            (target / "fd" / "1").symlink_to("socket:[123]")
            row = "1: 0100007F:0001 0100007F:4F63 01 0 0 0 1000 0 123\n"
            (target / "net" / "tcp").write_text("header\n" + row + row.replace("123", "124")
                + row.replace("0100007F", "0200007F") + row.replace("4F63", "4F62")
                + row.replace("1000 ", "1001 "))
            self.assertEqual(nudge_verify.panel_inodes(target, 1000), ["123"])

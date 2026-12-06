import socket
import struct
import unittest
from unittest.mock import Mock, call, patch

from element_edit import ResolveView
from element_layout import BT_B, TK_A, ElementLayout, plain
from element_linux_remote import HEADER, MAX_BODY, LinuxRemoteColor, RemotePanel, state_values
from element_settings import Preferences
from element_workflow import MENU_A


LIVE_LIFT = bytes.fromhex(
    "01000000002400000001000000036f12033c02000000036f12033c"
    "03000000036f12033c04000000036f12033c00000000"
)


class RemotePanelTest(unittest.TestCase):
    def test_fragmented_large_state_keeps_connection_and_parses_following_frame(self):
        connection = Mock()
        panel = RemotePanel(connection)
        full = LIVE_LIFT[:4] + b"\x22" + LIVE_LIFT[5:]
        full = full.ljust(73_050, b"\0")
        full = HEADER.pack(4, 0x0400, 0x4FFF, 0, len(full)) + full
        incremental = bytes.fromhex("010000000009000000") + struct.pack("<IBf", 4, 3, 0.125)
        incremental = HEADER.pack(4, 0x0400, 0x4FFF, 0, len(incremental)) + incremental
        chunks = [full[start:start + 8192] for start in range(0, len(full), 8192)]
        chunks[-1] += incremental
        connection.recv.side_effect = chunks
        with patch("element_linux_remote.select.select") as selectable:
            selectable.side_effect = [([connection], [], []), ([], [], [])]
            self.assertTrue(panel.poll())
            self.assertEqual(panel.take_values(), {})
            remaining = len(chunks) - 1
            selectable.side_effect = [([connection], [], [])] * remaining + [([], [], [])]
            self.assertTrue(panel.poll())
        values = panel.take_values()
        self.assertAlmostEqual(values[1], 0.008)
        self.assertEqual(values[4], 0.125)
        self.assertEqual(panel.buffer, b"")

    def test_remote_panel_rejects_unreasonable_frame_advertisements(self):
        connection = Mock()
        connection.recv.return_value = HEADER.pack(4, 0x0400, 0x4FFF, 0, MAX_BODY + 1)
        with patch("element_linux_remote.select.select", return_value=([connection], [], [])):
            with self.assertRaisesRegex(ValueError, "Invalid Remote Panel frame size"):
                RemotePanel(connection).poll()

    def test_assigned_hdr_button_uses_desktop_route_on_the_remote_color_page(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        layout.open_hdr_wheels = Mock()
        layout.apply_preferences(Preferences(assignments={"Color/bt/Tools/0": "hdr-wheels"}))
        panel = Mock()
        panel.take_values.return_value = {0x70: 1.0}
        color = layout.remote_color = LinuxRemoteColor(layout, panel, None)
        color.update("QA", ResolveView("color", "project", "timeline", clip_id="clip"), 1)
        color.ready = True
        self.assertIn("HDR Wheels", plain(color.feedback("bt", 0, 1)))
        color.input("bt", 1, 1, (), 1.1, True, 1.08)
        color.input("bt", 1, 1, (), 1.5, True, 1.08)
        layout.open_hdr_wheels.assert_called_once_with(1.08)
        panel.select_mode.assert_not_called()

    def test_hdr_knob_uses_accessibility_only_for_fresh_input_on_the_color_target(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        layout.set_hdr_black_offset = Mock()
        layout.apply_preferences(Preferences(assignments={"Color/kb/HDR shortcut/0": "hdr-black-offset"}))
        panel = Mock()
        panel.take_values.return_value = {}
        color = layout.remote_color = LinuxRemoteColor(layout, panel, None)
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        color.update("QA", view, 1)
        self.assertIn("Black Ofs", plain(color.feedback("kb", 0, 1)))
        color.input("kb", 0, 0, (16,), 1.1, True, 0.9)
        color.input("kb", 0, 0, (16,), 1.1, True, 1.09)
        color.input("kb", 1, 1, (0,), 1.15, True, 1.14)
        color.update(None, None, 1.16)
        color.input("kb", 0, 0, (16,), 1.17, True, 1.17)
        self.assertEqual(layout.set_hdr_black_offset.call_args_list, [call(0, 16, 1.09), call(0, None, 1.14)])
        panel.turn.assert_not_called()
        panel.reset.assert_not_called()

    def test_script_transport_cancels_jog_and_color_seek_without_forwarding_other_motion(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        layout.cancel_jog = Mock()
        layout.remote_color = Mock()
        layout.script_playback_key = Mock(return_value=True)
        for page, index, key in (("edit", 13, "J"), ("color", 14, "K"), ("edit", 15, "L")):
            layout.page = page
            layout.buttons["mf"] = 0
            layout.input("mf", {"buttons": 1 << index, "deltas": (0, 0, 30)}, 1.1, captured_at=1.09)
            layout.script_playback_key.assert_called_with(ord(key), 1.09)
        self.assertEqual(layout.cancel_jog.call_count, 3)
        self.assertEqual(layout.remote_color.cancel_timeline.call_count, 3)
        layout.remote_color.input.assert_not_called()

    def test_native_value_tables(self):
        self.assertAlmostEqual(state_values(LIVE_LIFT)[4], 0.008)
        self.assertAlmostEqual(state_values(LIVE_LIFT[:5] + struct.pack("<I", 9) + LIVE_LIFT[9:18])[1], 0.008)
        self.assertEqual(state_values(LIVE_LIFT[:16]), {})
        neutral = LIVE_LIFT[:13] + bytes(5) + LIVE_LIFT[18:]
        self.assertEqual(state_values(neutral)[1], 0.0)
        populated = bytes.fromhex("01000000220900000001000000016f1283bb") + b"appended state"
        self.assertAlmostEqual(state_values(populated)[1], -0.004)
        invalid = LIVE_LIFT[:14] + struct.pack("<f", float("nan")) + LIVE_LIFT[18:]
        self.assertNotIn(1, state_values(invalid))

    def test_fragmented_state_and_legacy_lift_encoder(self):
        server, resolve = socket.socketpair()
        with server, resolve:
            resolve.settimeout(1)
            panel = RemotePanel(server)
            self.assertEqual(resolve.recv(20), bytes.fromhex("0000000400000000080000000100000001000000"))
            packet = HEADER.pack(4, 0x0400, 0x4FFF, 0, len(LIVE_LIFT)) + LIVE_LIFT
            resolve.sendall(packet[:17])
            self.assertTrue(panel.poll())
            self.assertEqual(panel.take_values(), {})
            resolve.sendall(packet[17:])
            self.assertTrue(panel.poll())
            self.assertAlmostEqual(panel.take_values()[4], 0.008)
            panel.turn(0x1310, -12)
            self.assertEqual(resolve.recv(14), bytes.fromhex("000004001013000002000000f4ff"))
            panel.ball(1, 12, -8)
            self.assertEqual(resolve.recv(16), bytes.fromhex("0000050001130000040000000c00f8ff"))
            panel.reset(0x5155)
            self.assertEqual(resolve.recv(14), bytes.fromhex("0000060055510000020000000100"))
            panel.select_mode("Log")
            self.assertEqual(resolve.recv(48), bytes.fromhex(
                "00000300a502000002000000010000000300d8020000020000000100"
                "0000000400000000080000000100000001000000"))

    def test_input_and_feedback_require_fresh_color_context(self):
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        layout = ElementLayout(None, Mock())
        layout.active = True
        panel = Mock()
        panel.take_values.return_value = {}
        color = LinuxRemoteColor(layout, panel, None)

        def move(captured, buttons=0):
            color.input("tk", buttons, 0, (0, 0, 24), 1.1, True, captured)

        color.update("QA", view, 1.0)
        move(1.09)
        panel.turn.assert_not_called()
        panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
        color.update("QA", view, 1.05)
        move(0.99)
        panel.turn.assert_not_called()
        move(1.09, buttons=1)
        panel.turn.assert_called_once_with(0x1310, 2)
        panel.take_values.return_value = {4: 0.008}
        color.update("QA", view, 1.15)
        self.assertIn("0.008", plain(color.feedback("tk", 0, 1)))
        panel.take_values.return_value = {4: -0.004}
        color.update("QA", view, 1.2)
        self.assertIn("-0.004", plain(color.feedback("tk", 0, 1)))
        panel.take_values.return_value = {}
        color.update("QA", view, 5.3)
        self.assertIn("Lift", plain(color.feedback("tk", 0, 1)))
        color.update(None, None, 5.4)
        move(1.09)
        panel.turn.assert_called_once()

    def test_remote_color_inverts_only_the_three_ripple_horizontal_axes(self):
        for ripple, direction in ((False, 1), (True, -1)):
            with self.subTest(ripple=ripple):
                layout = ElementLayout(None, Mock())
                layout.active = True
                layout.ripple = ripple
                panel = Mock()
                panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
                color = LinuxRemoteColor(layout, panel, None)
                color.update("QA", ResolveView("color", "project", "timeline", clip_id="clip"), 1)

                color.input("tk", 0, 0, (4, -5, 6, -7, 8, 9, 10, 11, 12), 1.1, True, 1.09)

                self.assertEqual(panel.ball.call_args_list, [
                    call(0, direction * 4, -5),
                    call(1, direction * -7, 8),
                    call(2, direction * 10, 11),
                ])
                self.assertEqual([entry.args[1] for entry in panel.turn.call_args_list], [6, 9, 12])

    def test_sizing_bank_follows_bt_and_keeps_mf_offset(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        panel = Mock()
        panel.take_values.return_value = {}
        color = LinuxRemoteColor(layout, panel, None)
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        color.update("QA", view, 1.0)
        panel.take_values.return_value = {140: 0.0}
        color.update("QA", view, 1.05)
        self.assertIn("Sizing", plain(color.feedback("bt", 0, 2)))
        color.input("bt", 1 << 3, 1 << 3, (), 1.1, True, 1.09)
        self.assertIn("Sizing", plain(color.feedback("kb", 0, 0)))
        color.input("kb", 0, 0, (8,) + (0,) * 11, 1.12, True, 1.11)
        self.assertEqual(panel.turn.call_args.args[0], 0x710B)
        color.input("kb", 1, 1, (0,) * 12, 1.13, True, 1.12)
        panel.reset.assert_called_once_with(0x710B)
        color.input("mf", 0, 0, (0, 0, 16), 1.14, True, 1.13)
        self.assertEqual(panel.turn.call_args.args[0], 0x5155)

    def test_confirmed_connection_mode_survives_focus_loss_without_reusing_values(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        panel = Mock()
        color = LinuxRemoteColor(layout, panel, None)
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        panel.take_values.return_value = {4: 0.008, 8: 0.0, 12: 1.0}
        color.update(None, None, 1.0)
        panel.take_values.return_value = {}
        color.update("QA", view, 1.2)
        self.assertIn("Lift", plain(color.feedback("tk", 0, 1)))
        self.assertEqual(color.readouts, {})
        color.input("tk", 0, 0, (0, 0, 12), 1.3, True, 1.1)
        panel.turn.assert_not_called()
        color.input("tk", 0, 0, (0, 0, 12), 1.3, True, 1.29)
        self.assertEqual(panel.turn.call_args.args[0], 0x1310)
        panel.take_values.return_value = {4: 0.012}
        color.update("QA", view, 1.31)
        self.assertIn("0.012", plain(color.feedback("tk", 0, 1)))
        panel.take_values.return_value = {}
        color.update(None, None, 1.4)
        color.update("QA", view, 1.5)
        self.assertIn("Lift", plain(color.feedback("tk", 0, 1)))
        self.assertEqual(color.readouts, {})

    def test_log_wheels_wait_for_confirmed_mode_and_last_tool_recalls_log(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        panel = Mock()
        panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
        color = LinuxRemoteColor(layout, panel, None)
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        color.update("QA", view, 1.0)
        color.input("bt", 1 << 8, 1 << 8, (), 1.1, True, 1.09)
        panel.select_mode.assert_called_once_with("Log")
        color.input("tk", 0, 0, (0, 0, 12), 1.12, True, 1.11)
        panel.turn.assert_not_called()
        panel.take_values.return_value = {25: 0.0, 28: 0.0, 31: 0.0}
        color.update("QA", view, 1.14)
        color.input("tk", 0, 0, (0, 0, 12), 1.16, True, 1.15)
        self.assertEqual(color.visible, {25, 26, 27})
        panel.take_values.return_value = {25: 0.01, 26: 0.01, 27: 0.01}
        color.update("QA", view, 1.18)
        self.assertIn("0.010", plain(color.feedback("tk", 0, 1)))
        color.enqueue("a", None, 1.19)
        color.input("bt", 1 << 5, 1 << 5, (), 1.2, True, 1.19)
        self.assertEqual(color.bank, "Log")

    def test_remote_baselight_tk_uses_verified_primary_controls_and_can_toggle_back(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        layout.apply_preferences(Preferences(tk_layout="baselight"))
        panel = Mock()
        panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
        color = LinuxRemoteColor(layout, panel, None)
        color.update("QA", ResolveView("color", "project", "timeline", clip_id="clip"), 1.0)
        self.assertIn("Baselight-style", plain(color.feedback("tk", 0, 0)))

        color.input("tk", 1 << 2, 1 << 2, (0, 0, 12, 0, 0, 12, 12, 0, 12), 1.1, True, 1.09)
        self.assertEqual([call.args[0] for call in panel.turn.call_args_list], [0x1151, 0x1161, 0x5155])
        panel.reset.assert_called_once_with(0x1151)
        panel.ball.assert_not_called()
        panel.turn_many.assert_called_once()
        color.input("tk", 0, 0, (0, 0, 0, 0, 0, 0, 0, 12, 0), 1.11, True, 1.11)
        self.assertEqual(panel.turn_many.call_args.args[0], [(0x01E8, 2), (0x01E9, -1), (0x01EA, -1)])

        color.input("tk", 1 << TK_A, 1 << TK_A, (0,) * 9, 1.12, True, 1.12)
        self.assertIn("Native Wheels", plain(color.feedback("tk", 0, 0)))
        color.input("tk", 0, 1 << TK_A, (0, 0, 12), 1.14, True, 1.14)
        self.assertEqual(panel.turn.call_args.args[0], 0x1310)

    def test_remote_bt_keys_and_mf_banks_use_saved_supported_assignments(self):
        layout = ElementLayout(None, Mock(), toggle_screensaver=Mock())
        layout.active = True
        layout.apply_preferences(Preferences(assignments={
            "Color/bt/Keys/0": "3", "Color/mf/Timeline/5": "menu:18:6",
        }))
        panel, editor, executor = Mock(), Mock(), Mock()
        panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
        color = layout.remote_color = LinuxRemoteColor(layout, panel, None, editor=editor, executor=executor)
        color.update("QA", ResolveView("color", "project", "timeline", clip_id="clip"), 1.0)
        layout.input("bt", {"buttons": 1 << BT_B, "deltas": ()}, 1.1)
        layout.input("bt", {"buttons": 0, "deltas": ()}, 1.11)
        self.assertIn("Keys", plain(color.feedback("bt", 0, 0)))
        self.assertEqual(color.tool(0), "Sizing")
        layout.input("bt", {"buttons": 1, "deltas": ()}, 1.12)
        self.assertEqual(color.bank, "Sizing")
        color.input("mf", 1 << MENU_A, 1 << MENU_A, (0, 0, 0), 1.15, True, 1.14)
        self.assertIn("Timeline", plain(color.feedback("mf", 0, 0)))
        self.assertEqual(color.shortcut(5), "Grab Still")
        color.input("mf", 1 << 5, 1 << 5, (0, 0, 0), 1.16, True, 1.15)
        self.assertEqual(executor.submit.call_args.args[4], "still")

    def test_mf_shortcut_rechecks_focus_and_expires_before_sdk_write(self):
        layout = ElementLayout(None, Mock())
        layout.active = True
        panel, editor, executor = Mock(), Mock(), Mock()
        panel.take_values.return_value = {4: 0.0, 8: 0.0, 12: 1.0}
        editor.clock.return_value = 1.1
        color = LinuxRemoteColor(layout, panel, None, editor=editor, executor=executor)
        view = ResolveView("color", "project", "timeline", clip_id="clip")
        color.update("QA", view, 1.0)
        color.input("mf", 2, 2, (0, 0, 0), 1.1, True, 1.09)
        _, _, title, target, action, allowed = executor.submit.call_args.args
        self.assertEqual((title, target, action), ("QA", view, "next"))
        self.assertTrue(allowed())
        editor.clock.return_value = 1.25
        self.assertFalse(allowed())
        editor.clock.return_value = 1.1
        color.update(None, None, 1.12)
        self.assertFalse(allowed())

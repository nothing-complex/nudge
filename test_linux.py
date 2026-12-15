"""Linux-specific framing, discovery, ownership and desktop boundaries."""
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "linux", "Linux adapters")
class LinuxTests(unittest.TestCase):
    def tearDown(self):
        # Tk releases Tcl variables on their owning thread. Don't leave cyclic
        # widget references for a later routing worker's first GC pass.
        import gc
        gc.collect()

    def test_release_launcher_uses_the_workaround_by_default(self):
        from nudge_linux import main

        with (patch("nudge_linux.settings_owner") as owner,
              patch("element_linux_focus.project_window") as window,
              patch("element_linux_focus.desktop_backend", return_value="kwin"),
              patch("element_resolve.run_bridge", return_value=0) as bridge,
              patch("builtins.print")):
            for flags, port, script_edit in (
                ((), 20323, False),
                (("--remote-panel",), 20323, False),
                (("--remote-port", "53373"), 53373, False),
                (("--script-edit",), None, True),
                (("--native-tangent",), None, False),
            ):
                with self.subTest(flags=flags):
                    self.assertEqual(main(["run", *flags]), 0)
                    self.assertEqual(bridge.call_args.kwargs["remote_port"], port)
                    self.assertEqual(bridge.call_args.kwargs["script_edit"], script_edit)
            self.assertEqual(window.call_count, 5)
            self.assertEqual(owner.call_count, 5)

    @unittest.skipUnless(os.environ.get("NUDGE_TEST_VIRTUAL_X11") == "1", "needs private X display with Tk")
    def test_settings_window_applies_and_persists_edit_curve(self):
        from element_preferences_window import PreferencesWindow
        from element_settings import load_preferences, settings_path
        from nudge_linux import settings
        import tkinter
        captured = []
        def build(*args, **kwargs):
            window = PreferencesWindow(*args, **kwargs)
            captured.append(window)
            return window
        def exercise(root):
            window, = captured
            self.assertEqual(list(window.nav), ["Grading", "Edit", "Assignments", "Displays"])
            for page in window.nav:
                window.show_page(page)
                root.update_idletasks()
            window.assignment_choice = "Edit", "ripple", "Buttons"
            window.show_page("Assignments")
            window.set_assignment("Edit/ripple/Buttons/1", "timeline:Rose")
            window.set_assignment("Color/bt/Tools/0", "1")
            window.reset_page()
            self.assertEqual(window.assignments, {"Color/bt/Tools/0": "1"})
            with patch("element_preferences_window.messagebox.askyesno", return_value=True):
                window.reset_all_assignments()
            self.assertEqual(window.assignments, {})
            window.set_assignment("Edit/ripple/Buttons/1", "timeline:Mint")
            window.show_page("Edit")
            window.set_value("jog.nudge_counts", 37)
            window.apply()
            window.close()
        with (tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=temp),
              patch("element_preferences_window.PreferencesWindow", side_effect=build),
              patch.object(tkinter.Tk, "mainloop", exercise)):
            self.assertEqual(settings(), 0)
            self.assertEqual(load_preferences(settings_path()).jog.nudge_counts, 37)
            self.assertEqual(load_preferences(settings_path()).assignments,
                             {"Edit/ripple/Buttons/1": "timeline:Mint"})

    def test_settings_cannot_race_running_owner(self):
        from nudge_linux import settings_owner
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_CONFIG_HOME=temp):
            with settings_owner(), self.assertRaises(OSError), settings_owner():
                self.fail("Concurrent owner acquired the lock")
            with settings_owner():
                pass

    @unittest.skipUnless(os.environ.get("NUDGE_TEST_VIRTUAL_X11") == "1", "needs private X display with Tk")
    def test_settings_follow_ripple_and_keep_element_values_independent(self):
        from threading import Event
        from element_preferences_window import PreferencesWindow
        from element_settings import Preferences

        devices = {"tk", "mf", "bt", "kb"}
        window = PreferencesWindow(Preferences(), None, "Nudge", Path("docs/nudge-logo.png"),
                                   Event(), devices=lambda: frozenset(devices))
        try:
            window.set_value("resolve_balls.sensitivity", 2)
            self.assertIn("Mf Offset", window.motion_groups("resolve"))
            devices.clear()
            devices.add("ripple")
            self.assertTrue(window.refresh_devices())
            self.assertEqual(list(window.motion_groups("resolve")), ["Trackballs", "Dials"])
            self.assertEqual(window.motion_group, "resolve_ripple_balls")
            self.assertFalse(window.nav["Displays"][0].master.winfo_manager())
            window.set_value("resolve_ripple_balls.sensitivity", 1.5)
            window.show_page("Grading")
            window.reset_page()
            self.assertEqual(window.parse("resolve_balls.sensitivity"), 2)
            self.assertEqual(window.parse("resolve_ripple_balls.sensitivity"), 1)
            devices.update(("mf", "kb"))
            self.assertTrue(window.refresh_devices())
            self.assertIn("Mf Offset", window.motion_groups("resolve"))
            self.assertIn("Knobs", window.motion_groups("resolve"))
            self.assertTrue(window.nav["Displays"][0].master.winfo_manager())
            devices.remove("ripple")
            devices.add("tk")
            self.assertTrue(window.refresh_devices())
            self.assertIn("Rings", window.motion_groups("resolve"))
        finally:
            window.root.update_idletasks()
            window.close()

    def test_inventory_matches_supported_usb_models_only(self):
        from element_linux_hid import interfaces
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i, hid in enumerate(("0003:000004D8:0000FA1E", "0005:000004D8:0000FA1F",
                                     "0003:000004D8:00001234", "bad", "0003:000004D8:0000FA0F")):
                device = root / f"hidraw{i}" / "device"
                device.mkdir(parents=True)
                (device / "uevent").write_text("HID_ID=" + hid)
            self.assertEqual(interfaces(root, root), [("kb", root / "hidraw0"), ("ripple", root / "hidraw4")])

    def test_descriptor_sizes_and_rejections(self):
        from element_linux_hid import report_lengths
        descriptor = bytes.fromhex("75 08 95 0f 81 02 a4 95 40 91 02 b4")
        self.assertEqual(report_lengths(descriptor), (15, 64))
        ripple = bytes.fromhex("05 01 09 08 a1 01 05 f0 09 01 75 08 95 0b 81 02 05 f0 09 02 75 08 95 40 91 02 c0")
        self.assertEqual(report_lengths(ripple), (11, 64))
        for invalid in ("85 01", "b4", "a4", "75", "fe 00"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                report_lengths(bytes.fromhex(invalid))

    def test_real_linux_fd_framing_deadline_and_disconnect(self):
        from element_hid import decode_element
        from element_display import element_line_report
        from element_linux_hid import LinuxHid
        left, right = socket.socketpair(type=socket.SOCK_SEQPACKET)
        with left, right:
            fd = left.fileno()
            self.assertIsNone(LinuxHid.read_report(fd, 16, time.monotonic()))
            right.send(bytes.fromhex("01000000ff") + bytes(10))
            report = LinuxHid.read_report(fd, 16, time.monotonic() + 1)
            self.assertEqual(decode_element("kb", report)["deltas"][:2], (0, -1))
            self.assertEqual(decode_element("kb", report)["buttons"], 1)
            payload = element_line_report("mf", 1, 0, "Test")
            LinuxHid.write_report(fd, payload, time.monotonic() + 1)
            self.assertEqual(right.recv(100), payload)
            right.send(b"short")
            with self.assertRaises(OSError):
                LinuxHid.read_report(fd, 16, time.monotonic() + 1)
            right.shutdown(socket.SHUT_WR)
            with self.assertRaises(OSError):
                LinuxHid.read_report(fd, 16, time.monotonic() + 1)

    def test_ripple_reports_map_to_tk_without_usb_output(self):
        from element_linux_hid import LinuxPanel
        left, right = socket.socketpair(type=socket.SOCK_SEQPACKET)
        with left, right, patch("element_linux_hid.open_panel", return_value=os.dup(left.fileno())) as opened:
            with LinuxPanel("tk", ripple=True) as panel:
                opened.assert_called_once_with("ripple", writable=False)
                self.assertEqual(panel.name, "tk")
                # Captured reset bits move to the corresponding Tk symbol.
                for raw, tk in ((0x01, 0x01), (0x04, 0x02), (0x02, 0x04), (0x10, 0x08),
                                (0x08, 0x10), (0x40, 0x20), (0x20, 0x40), (0x80, 0x80),
                                (0x41, 0x21), (0, 0)):
                    right.send(bytes([raw]) + bytes(10))
                    self.assertEqual(panel.read_input()["buttons"], tk)
                right.send(bytes.fromhex("00 ff 03 fe 04 fb 06 f9 08 f7 00"))
                self.assertEqual(panel.read_input()["deltas"], (-1, 3, -2, 4, -5, 6, -7, 8, -9))
                self.assertFalse(panel.write_row(0, 0, b" " * 32))
                right.setblocking(False)
                with self.assertRaises(BlockingIOError):
                    right.recv(100)
                right.send(bytes(10))
                with self.assertRaises(OSError):
                    panel.read_input()
        self.assertEqual(LinuxPanel("tk").device, "tk")
        self.assertEqual(LinuxPanel("kb", ripple=True).device, "kb")

    def test_linux_selects_native_tk_when_it_arrives(self):
        from element_linux_hid import LinuxPanel
        present = [("ripple", Path("/dev/hidraw7"))]
        left, right = socket.socketpair(type=socket.SOCK_SEQPACKET)
        with (left, right, patch("element_linux_hid.interfaces", return_value=present) as scan,
              patch("element_linux_hid.open_panel", side_effect=lambda *a, **k: os.dup(left.fileno())) as opened):
            with LinuxPanel("tk") as panel:
                opened.assert_called_with("ripple", writable=False, inventory=present)
                scan.assert_called_once_with()
                present.insert(0, ("tk", Path("/dev/hidraw8")))
                with self.assertRaisesRegex(OSError, "Switching"):
                    panel.read_input()
            with LinuxPanel("tk") as panel:
                self.assertEqual(panel.device, "tk")
                opened.assert_called_with("tk", writable=True, inventory=present)

    def test_session_type_never_uses_xwayland_as_desktop_focus(self):
        from element_linux_focus import desktop_backend
        self.assertEqual(desktop_backend({"XDG_SESSION_TYPE":"x11", "DISPLAY":":0"}), "x11")
        env = {"WAYLAND_DISPLAY":"wayland-0", "DISPLAY":":1", "XDG_CURRENT_DESKTOP":"KDE"}
        self.assertEqual(desktop_backend(env), "kwin")
        self.assertIsNone(desktop_backend(dict(env, XDG_CURRENT_DESKTOP="GNOME")))

    def test_loopback_owner_must_match_resolve_executable(self):
        from element_linux_focus import resolve_peer
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            clients = [(socket.AF_INET, "127.0.0.1")]
            if socket.has_ipv6:
                clients.append((socket.AF_INET6, "::ffff:127.0.0.1"))
            for family, address in clients:
                with self.subTest(address=address), socket.socket(family) as client:
                    client.connect((address, listener.getsockname()[1]))
                    accepted, _ = listener.accept()
                    with accepted:
                        with patch("element_linux_focus.resolve_executable", return_value=Path(sys.executable).resolve()):
                            self.assertEqual(resolve_peer(accepted), os.getpid())
                        self.assertIsNone(resolve_peer(accepted))

    def test_rejects_unverified_project_or_caption(self):
        from element_linux_focus import verified_project
        executable = Path("/opt/resolve/bin/resolve")
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp)
            (proc / "10").mkdir()
            (proc / "10/exe").symlink_to(executable)
            title = "DaVinci Resolve Studio - Demo"
            self.assertEqual(verified_project(9, 10, title, executable, proc).title, title)
            for pid, candidate in ((15, title), (10, "DaVinci Resolve - Project Manager"), (10, "Preferences")):
                self.assertIsNone(verified_project(9, pid, candidate, executable, proc))

    def test_local_scripting_rejects_a_second_resolve_with_a_renamed_process(self):
        from element_focus import ProjectWindow
        from element_linux_focus import only_resolve_process

        executable = Path("/opt/resolve/bin/resolve")
        with (tempfile.TemporaryDirectory() as temp,
              patch("element_linux_focus.resolve_executable", return_value=executable)):
            proc = Path(temp)
            (proc / "10").mkdir()
            (proc / "10/exe").symlink_to(executable)
            primary = ProjectWindow(9, 10, "DaVinci Resolve Studio - Demo")
            self.assertTrue(only_resolve_process(primary, proc))

            other = proc / "20"
            other.mkdir()
            (other / "comm").write_text("GUI Thread\n")
            (other / "exe").symlink_to(Path("/other/resolve/bin/resolve"))
            self.assertFalse(only_resolve_process(primary, proc))

            (other / "exe").unlink()
            (other / "comm").write_text("resolve\n")
            self.assertFalse(only_resolve_process(primary, proc))

            (other / "exe").symlink_to(executable)
            (other / "comm").write_text("resolve monitor\n")
            (other / "status").write_text("PPid:\t10\n")
            self.assertTrue(only_resolve_process(primary, proc))
            (other / "status").write_text("PPid:\t15\n")
            self.assertFalse(only_resolve_process(primary, proc))

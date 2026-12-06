"""Exercise the Linux bridge with a loopback Resolve peer and an in-memory Element."""
import os
from pathlib import Path
from queue import Empty, Queue
import socket
import struct
import sys
import tempfile
from threading import Event, Thread
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == "linux", "Linux runtime")
class LinuxRoutingTest(unittest.TestCase):
    def test_motion_requires_foreground_owner_and_confirmed_page(self):
        self.check_routing()

    def test_ripple_reports_use_the_same_foreground_gate_and_tk_targets(self):
        self.check_routing(ripple=True)

    def test_remote_preview_routes_raw_ripple_input_only_for_the_verified_color_project(self):
        self.check_routing(ripple=True, remote=True)

    def test_script_edit_routes_raw_ripple_input_without_a_tangent_connection(self):
        from element_edit import ResolveEditor
        from element_focus import ProjectWindow
        from element_linux_hid import read_panel_input
        from element_resolve import run_bridge
        from element_settings import Preferences
        from element_workers import PanelWorkers
        from test_element_edit import marker_store, mock_clip

        incoming = {name: Queue() for name in ("bt", "mf", "tk")}
        rows = {}
        failures = []
        packet = struct.Struct("<B9bx")

        class Panel:
            def __init__(self, module):
                self.name = module
                self.device = "ripple" if module == "tk" else module

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            def read_input(self, timeout):
                try:
                    report = incoming[self.name].get(timeout=timeout)
                except Empty:
                    return None
                if self.device == "ripple":
                    with patch("element_linux_hid.LinuxHid.read_report", return_value=b"\0" + report):
                        return read_panel_input(None, "ripple", time.monotonic() + timeout)
                return report

            def write_row(self, display, row, payload, **kwargs):
                rows[self.name, display, row] = payload

        def wait_until(check):
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                if failures:
                    raise failures[0]
                if check():
                    return
                time.sleep(0.01)
            self.fail(f"Timed out waiting for the Edit bridge. Recent display rows: {rows!r}")

        def ripple(buttons=0, left_x=0):
            incoming["tk"].put(packet.pack(buttons, left_x, *(0,) * 8))

        resolve = Mock()
        resolve.GetCurrentPage.return_value = "edit"
        project = resolve.GetProjectManager.return_value.GetCurrentProject.return_value
        project.GetName.return_value = "Fixture"
        project.GetUniqueId.return_value = "project-1"
        timeline = project.GetCurrentTimeline.return_value
        timeline.GetUniqueId.return_value = "timeline-1"
        timeline.GetStartFrame.return_value = 86400
        timeline.GetEndFrame.return_value = 86700
        timeline.GetStartTimecode.return_value = "01:00:00:00"
        timeline.GetCurrentTimecode.return_value = "01:00:02:02"
        timeline.GetSetting.return_value = "24"
        timeline.GetIsTrackLocked.return_value = False
        clip = mock_clip("video")
        timeline.GetSelectedClips.return_value = [clip]
        markers = marker_store(timeline)
        clip_markers = clip.GetMarkers()
        bound = ProjectWindow(1, os.getpid(), "DaVinci Resolve Studio - Fixture")
        focus = bound

        def seek(timecode):
            timeline.GetCurrentTimecode.return_value = timecode
            return True

        timeline.SetCurrentTimecode.side_effect = seek

        with tempfile.TemporaryDirectory() as temp:
            end = Path(temp) / "stop"
            args = SimpleNamespace(seconds=None, offset_speed=None, stock_layout=False, mf_color_offset=None,
                                   trace=False, stop_file=end, window_title=None, follow_project=True)

            def bridge():
                try:
                    run_bridge(args, None, workers_factory=worker_factory, script_edit=True,
                               linux_windows=(lambda: focus, lambda: focus))
                except Exception as error:
                    failures.append(error)

            def worker_factory(**kwargs):
                def open_module(name):
                    if name in incoming:
                        return Panel(name)
                    raise OSError("disconnected test module")

                return PanelWorkers(open_panel=open_module, **kwargs)

            with (patch("element_resolve.open_listener", side_effect=AssertionError("Tangent listener opened")),
                  patch("element_resolve.load_preferences", return_value=Preferences(screensaver=False)),
                  patch("element_resolve.ResolveEditor",
                        side_effect=lambda focus, **options: ResolveEditor(focus, lambda: resolve, **options)),
                  patch("element_edit.RETRY_POLL", 0.05),
                  patch("element_linux_focus.only_resolve_process", return_value=True) as one_process,
                  patch("element_resolve.log")):
                thread = Thread(target=bridge, daemon=True)
                thread.start()
                try:
                    incoming["mf"].put({"buttons": 0, "deltas": (0, 0, 0)})
                    ripple()
                    wait_until(lambda: b"Timeline Jog" in rows.get(("mf", 1, 0), b""))
                    incoming["mf"].put({"buttons": 0, "deltas": (0, 0, 29)})
                    wait_until(lambda: b"01:00:02:03" in rows.get(("mf", 1, 1), b""))
                    ripple(left_x=29)
                    wait_until(lambda: b"01:00:02:04" in rows.get(("mf", 1, 1), b""))
                    ripple(buttons=4)  # Raw filled-dot button becomes logical Blue.
                    wait_until(lambda: 52 in markers)
                    self.assertEqual(markers[52]["color"], "Blue")
                    ripple()
                    ripple(buttons=1)
                    ripple(buttons=5)
                    wait_until(lambda: 34 in clip_markers)
                    self.assertEqual(clip_markers[34]["color"], "Blue")
                    ripple()

                    one_process.return_value = False
                    ripple(left_x=29)
                    wait_until(lambda: b"Waiting for Resolve page" in rows.get(("bt", 0, 0), b""))
                    self.assertEqual(timeline.SetCurrentTimecode.call_count, 2)
                    one_process.return_value = True
                    resolve.GetCurrentPage.return_value = "color"
                    wait_until(lambda: b"Open the Edit page" in rows.get(("mf", 0, 0), b""))
                    ripple(left_x=29)
                    time.sleep(0.06)
                    focus = None
                    wait_until(lambda: b"Paused: focus Resolve" in rows.get(("bt", 0, 0), b""))
                    self.assertEqual(timeline.SetCurrentTimecode.call_count, 2)
                    self.assertEqual(timeline.AddMarker.call_count, 1)
                    self.assertEqual(clip.AddMarker.call_count, 1)
                finally:
                    end.touch()
                    thread.join(3)
                self.assertFalse(thread.is_alive())
                if failures:
                    raise failures[0]

    def check_routing(self, *, ripple=False, remote=False):
        from element_edit import ResolveView
        from element_focus import ProjectWindow
        from element_linux_hid import read_panel_input
        from element_linux_remote import BALL, DATA, HEADER, PRESS
        from element_resolve import run_bridge
        from element_workers import PanelWorkers
        from tangent_native import Frames, PANELS, frame, words

        incoming, outgoing = Queue(), Queue()
        reports = struct.Struct("<B9bx")

        class TestPanel:
            name = "tk"
            device = "ripple" if ripple else "tk"

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                pass

            def read_input(self, timeout):
                try:
                    report = incoming.get(timeout=timeout)
                except Empty:
                    return None
                if ripple:
                    with patch("element_linux_hid.LinuxHid.read_report", return_value=b"\0" + report):
                        return read_panel_input(None, "ripple", time.monotonic() + timeout)
                return report

            def write_row(self, display, row, payload):
                outgoing.put((display, row, payload))

        def worker_factory(**kwargs):
            def open_module(name):
                if name == "tk":
                    return TestPanel()
                raise OSError("disconnected test module")
            return PanelWorkers(open_panel=open_module, **kwargs)

        def turn(amount=0, buttons=0):
            deltas = (amount,) + (0,) * 8
            incoming.put(reports.pack(buttons, *deltas) if ripple else {"buttons": buttons, "deltas": deltas})

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        address = listener.getsockname()
        focus = ProjectWindow(1, os.getpid(), "DaVinci Resolve Studio - Fixture")
        page = None
        page_checked = Event()
        def read_page(*args):
            page_checked.set()
            return page

        with tempfile.TemporaryDirectory() as temp:
            end = Path(temp) / "stop"
            args = SimpleNamespace(seconds=None, offset_speed=None, stock_layout=False, mf_color_offset=None,
                                   trace=False, stop_file=end, window_title=None, follow_project=True)
            with (patch("element_resolve.open_listener", return_value=listener),
                  patch("element_resolve.settings_path", return_value=Path(temp) / "settings.json"),
                  patch("element_linux_focus.resolve_executable", return_value=Path(sys.executable).resolve()),
                  patch("element_edit.ResolveEditor.page", side_effect=read_page),
                  patch("element_edit.RETRY_POLL", 0.05),
                  patch("element_resolve.log") as logger):
                failures = []
                def bridge():
                    try:
                        run_bridge(args, None, workers_factory=worker_factory,
                                   linux_windows=(lambda: focus, lambda: focus),
                                   remote_port=address[1] if remote else None,
                                   listener_factory=lambda: listener)
                    except Exception as error:
                        failures.append(error)
                thread = Thread(target=bridge, daemon=True)
                thread.start()
                try:
                    if remote:
                        page = ResolveView("edit", "project", "timeline")
                        edit_logged = ("Edit panel layout ready.",)
                        deadline = time.monotonic() + 2
                        while edit_logged not in [call.args for call in logger.call_args_list]:
                            self.assertLess(time.monotonic(), deadline, failures)
                            time.sleep(0.01)
                        page = None
                    with socket.create_connection(address, timeout=1) as client:
                        client.settimeout(0.05)
                        decoder = Frames()
                        remote_buffer = bytearray()

                        def read_messages(chunk):
                            if not remote:
                                return list(decoder.feed(chunk))
                            remote_buffer.extend(chunk)
                            result = []
                            while len(remote_buffer) >= HEADER.size:
                                _, command, target, _, size = HEADER.unpack_from(remote_buffer)
                                end = HEADER.size + size
                                if len(remote_buffer) < end:
                                    break
                                result.append((command, target, bytes(remote_buffer[HEADER.size:end])))
                                del remote_buffer[:end]
                            return result

                        def messages(seconds):
                            seen = []
                            until = time.monotonic() + seconds
                            while time.monotonic() < until:
                                try:
                                    chunk = client.recv(4096)
                                except TimeoutError:
                                    continue
                                if not chunk:
                                    thread.join(0.3)
                                    self.fail(f"Bridge disconnected: {failures!r}, {logger.call_args_list[-4:]}")
                                seen.extend(read_messages(chunk))
                            return seen

                        if remote:
                            turn(0)  # Establish the USB button baseline.
                            self.assertTrue(page_checked.wait(2))
                            ball = BALL, 0x1300, struct.pack("<hh", -4 if ripple else 4, 0)
                            turn(4)
                            self.assertFalse(any(command == BALL for command, _, _ in messages(0.2)))
                            page = ResolveView("color", "project", "timeline", clip_id="clip")
                            messages(0.25)
                            fields = b"".join(struct.pack("<IBf", field, 3, 0.0) for field in (4, 8, 12))
                            payload = struct.pack("<IBI", 1, 0, len(fields)) + fields
                            client.sendall(HEADER.pack(4, DATA, 0x4FFF, 0, len(payload)) + payload)
                            messages(0.15)
                            turn(4)
                            self.assertIn(ball, messages(0.25))
                            turn(buttons=4)
                            turn()
                            reset = PRESS, 0x1210, b"\x01\x00"
                            self.assertIn(reset, messages(0.2))
                            focus = ProjectWindow(1, os.getpid() + 1, focus.title)
                            turn(4)
                            self.assertFalse(any(command == BALL for command, _, _ in messages(0.25)))
                        else:
                            client.sendall(frame(words(0x81, 15) + b"DaVinci Resolve" + words(0, 0)))
                            turn(0)  # First report establishes the held-button baseline.
                            self.assertTrue(page_checked.wait(2))
                            encoder = words(0x33, PANELS["tk"].panel_id, 0) + struct.pack(">f", 4)
                            turn(4)
                            self.assertNotIn(encoder, messages(0.2))  # No SDK page yet.
                            page = ResolveView("color")
                            messages(0.25)
                            turn(4)
                            self.assertIn(encoder, messages(0.25))
                            if ripple:
                                turn(buttons=4)  # Filled-dot reset beside the left ball.
                                turn()
                                reset = PANELS["tk"].panel_id, 1
                                events = messages(0.2)
                                self.assertIn(words(0x31, *reset), events)
                                self.assertIn(words(0x32, *reset), events)
                            focus = ProjectWindow(1, os.getpid() + 1, focus.title)
                            turn(4)
                            self.assertNotIn(encoder, messages(0.25))
                            self.assertFalse(outgoing.empty())
                    if remote:
                        focus = ProjectWindow(1, os.getpid(), focus.title)
                        page = ResolveView("edit", "project", "timeline")
                        deadline = time.monotonic() + 2
                        while [call.args for call in logger.call_args_list].count(edit_logged) < 2:
                            self.assertLess(time.monotonic(), deadline, failures)
                            time.sleep(0.01)
                finally:
                    end.touch()
                    thread.join(2)
                    listener.close()
                self.assertFalse(thread.is_alive())
                if failures:
                    raise failures[0]

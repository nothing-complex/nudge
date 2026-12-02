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
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "linux", "Linux runtime")
class LinuxRoutingTest(unittest.TestCase):
    def test_motion_requires_foreground_owner_and_confirmed_page(self):
        self.check_routing()

    def test_ripple_reports_use_the_same_foreground_gate_and_tk_targets(self):
        self.check_routing(ripple=True)

    def check_routing(self, *, ripple=False):
        from element_edit import ResolveView
        from element_focus import ProjectWindow
        from element_linux_hid import read_panel_input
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
                                   linux_windows=(lambda: focus, lambda: focus))
                    except Exception as error:
                        failures.append(error)
                thread = Thread(target=bridge, daemon=True)
                thread.start()
                try:
                    with socket.create_connection(address, timeout=1) as client:
                        client.settimeout(0.05)
                        decoder = Frames()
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
                                seen.extend(decoder.feed(chunk))
                            return seen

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
                finally:
                    end.touch()
                    thread.join(2)
                    listener.close()
                self.assertFalse(thread.is_alive())
                if failures:
                    raise failures[0]

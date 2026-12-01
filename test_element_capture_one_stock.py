from contextlib import ExitStack
from dataclasses import replace
import os
from pathlib import PureWindowsPath
import socket
import struct
import sys
import unittest

from element_capture_one_stock import CaptureOneStock, PARAMETERS
from element_focus import CAPTURE_ONE_16_4, CaptureOneWindow
from element_layout import plain
from tangent_managed import CAPTURE_ONE_APP, PARAMETER_VALUE, CaptureOneHub, ManagedCaptureOne
from tangent_native import NativeTangent, WORD, announcement, frame, words


def registration(app):
    return frame(words(0x81, len(app)) + app + words(0, 0))


def value(parameter, number, at_default):
    return words(0x82) + PARAMETER_VALUE.pack(parameter, number, at_default)


def read_exact(connection, size):
    data = bytearray()
    while len(data) < size:
        chunk = connection.recv(size - len(data))
        if not chunk:
            raise EOFError("Tangent peer closed while reading")
        data.extend(chunk)
    return bytes(data)


def read_frame(connection):
    size, = WORD.unpack(read_exact(connection, WORD.size))
    return read_exact(connection, size)


@unittest.skipUnless(sys.platform == "win32", "The stock hub verifies Windows loopback client ownership")
class StockWireTest(unittest.TestCase):
    def test_dual_registration_and_managed_value_reply(self):
        with ExitStack() as close:
            listener = close.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            hub = close.enter_context(CaptureOneHub(listener))
            capture = close.enter_context(socket.create_connection(listener.getsockname(), 1))
            resolve = close.enter_context(socket.create_connection(listener.getsockname(), 1))
            hub.poll(1.0, {"kb"})
            self.assertEqual(read_frame(capture), announcement())
            self.assertEqual(read_frame(resolve), announcement())
            hello = registration(CAPTURE_ONE_APP)
            capture.sendall(hello[:7])
            resolve.sendall(registration(b"DaVinci Resolve"))
            hub.poll(1.01, {"kb"})
            self.assertFalse(hub.capture_one_clients)
            connection = hub.take_resolve()
            self.assertIsNotNone(connection)
            resolve_peer = NativeTangent(close.enter_context(connection), connected={"kb"}, announce=False)
            self.assertTrue(resolve_peer.poll())
            self.assertEqual(read_frame(resolve)[:4], words(0x35))
            self.assertTrue(resolve_peer.ready)
            capture.sendall(hello[7:])
            hub.poll(1.02, {"kb"})
            peer = hub.capture_one_clients[os.getpid()]
            self.assertEqual(peer.pid, os.getpid())
            for _ in range(4):
                self.assertEqual(read_frame(capture)[:4], words(0x35))
            peer.read_values([0x26])
            self.assertEqual(read_frame(capture), words(0x04, 0x26))
            capture.sendall(frame(value(0x26, 0.5, 0)))
            hub.poll(1.03, {"kb"})
            self.assertEqual(peer.values, {0x26: (0.5, 1)})
            self.assertTrue(resolve_peer.ready)
            peer.apply([("change", 0x26, -0.125), ("reset", 0x26, 0), ("action", 0x168, 0)])
            self.assertEqual(read_frame(capture), words(0x02, 0x26) + struct.pack(">f", -0.125))
            self.assertEqual(read_frame(capture), words(0x03, 0x26))
            self.assertEqual(read_frame(capture), words(0x08, 0x168))
            self.assertEqual(read_frame(capture), words(0x0B, 0x168))

    def test_two_capture_one_registrations_stay_independent(self):
        with ExitStack() as close:
            listener = close.enter_context(socket.socket())
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            owners = {}
            hub = close.enter_context(CaptureOneHub(listener, owner=lambda peer: owners[peer.getpeername()]))
            clients = {}
            for pid in (7, 8):
                client = close.enter_context(socket.create_connection(listener.getsockname(), 1))
                owners[client.getsockname()] = pid
                clients[pid] = client
            hub.poll(1, {"kb"})
            for client in clients.values():
                self.assertEqual(read_frame(client), announcement())
                client.sendall(registration(CAPTURE_ONE_APP))
            hub.poll(1.01, {"kb"})
            self.assertEqual(set(hub.capture_one_clients), {7, 8})
            hub.drop_capture_one(7)
            self.assertEqual(set(hub.capture_one_clients), {8})

    def test_bulk_change_discards_the_old_subscription(self):
        with socket.socket() as connection:
            peer = ManagedCaptureOne(connection, 27)
            peer.registration = (CAPTURE_ONE_APP, b"", b"")
            peer.requested.add(0x26)
            peer.handle(value(0x26, 0.0, 1))
            self.assertEqual(peer.values, {0x26: (0.0, 1)})
            peer.handle(words(0x84) + value(0x26, 0.5, 0))
            self.assertEqual(peer.values, {})
            self.assertEqual(peer.generation, 1)


class MockPeer:
    def __init__(self, pid=7):
        self.pid = pid
        self.ready = True
        self.generation = 1
        self.sequence = 0
        self.values = {}
        self.commands = []
        self.reads = []

    def forget_values(self):
        self.values.clear()

    def read_values(self, ids):
        self.reads.append(tuple(ids))

    def sample(self, identifier, number):
        self.sequence += 1
        self.values[identifier] = number, self.sequence

    def apply(self, changes):
        self.commands.extend(changes)


class MockHub:
    def __init__(self, peer):
        self.capture_one_clients = {peer.pid: peer}

    def poll(self, now, modules):
        pass


class StockRouteTest(unittest.TestCase):
    def setUp(self):
        self.focus = CaptureOneWindow(7, 61, PureWindowsPath(r"C:\Capture One\CaptureOne.exe"),
                                      CAPTURE_ONE_16_4)
        self.peer = MockPeer()
        self.session = CaptureOneStock(MockHub(self.peer), foreground=lambda: self.focus,
                                       window_allowed=lambda target: target.handle == 61)
        self.modules = {"kb": 1, "bt": 1, "tk": 1, "mf": 1}
        self.session.update(1, self.modules)
        self.session.update(1.13, self.modules)
        self.peer.sample(PARAMETERS["exposure"].identifier, 0)
        self.session.update(1.14, self.modules)

    def input(self, panel, now, buttons=0, deltas=()):
        self.session.input(panel, {"buttons": buttons, "deltas": deltas}, now, now)

    def test_hold_fine_and_confirm_feedback_after_host_reply(self):
        self.input("kb", 1.15, 1 << 12, [16])
        self.session.update(1.16, self.modules)
        self.assertEqual(self.peer.commands, [("change", 0x26, 0.01)])
        self.assertNotIn("exposure", self.session.feedback)
        self.peer.sample(0x26, 0.01)
        self.session.update(1.17, self.modules)
        self.assertIn("0.01", plain(self.session.rows(2)["kb", 0, 1]))
        self.assertIn("Exposure", plain(self.session.rows(5.2)["kb", 0, 1]))

    def test_reject_unavailable_picker_axes_and_send_native_pick_action(self):
        self.session.bank = "Skin Tone"
        self.input("mf", 1.15, deltas=[20, 20, 0])
        self.input("bt", 1.16)
        self.input("bt", 1.17, buttons=1 << 6)
        self.session.update(1.18, self.modules)
        self.assertEqual(self.peer.commands, [("action", 0x168, 0)])
        self.assertIsNone(self.session.snapshot)

    def test_clear_queued_input_on_target_change_or_modal(self):
        self.input("kb", 1.15, deltas=[5])
        self.peer.generation += 1
        self.session.update(1.16, self.modules)
        self.assertFalse(self.peer.commands)
        self.assertIsNone(self.session.snapshot)
        self.assertFalse(self.session.pending)
        self.focus = replace(self.focus, handle=99)
        self.session.update(1.17, self.modules)
        self.assertIsNone(self.session.target)
        self.assertFalse(self.peer.commands)

    def test_same_application_with_a_different_pid_cannot_take_over_a_connection(self):
        self.input("kb", 1.15, deltas=[16])
        self.focus = replace(self.focus, process_id=8)
        self.session.update(1.17, self.modules)
        self.session.update(1.35, self.modules)
        self.assertIsNone(self.session.snapshot)
        self.assertEqual(len(self.peer.reads), 1)
        self.assertFalse(self.peer.commands)

    def test_switching_to_the_trial_clears_old_turns_and_targets_only_the_trial(self):
        trial = MockPeer(8)
        self.session.hub.capture_one_clients[8] = trial
        self.input("kb", 1.15, deltas=[16])
        self.focus = replace(self.focus, process_id=8, version=(16, 9, 1, 3943))
        self.session.update(1.17, self.modules)
        self.assertIsNone(self.session.snapshot)
        self.assertFalse(self.peer.values)
        self.session.update(1.30, self.modules)
        trial.sample(0x26, 0.5)
        self.session.update(1.31, self.modules)
        self.input("kb", 1.32, deltas=[16])
        self.session.update(1.33, self.modules)
        self.assertFalse(self.peer.commands)
        self.assertEqual(trial.commands, [("change", 0x26, 0.04)])

    def test_unverified_file_version_does_not_send_requests(self):
        self.focus = replace(self.focus, version=(16, 9, 1, 0))
        self.assertTrue(self.session.update(1.17, self.modules))
        self.session.update(1.35, self.modules)
        self.assertEqual(self.session.status, "Unsupported Capture One build")
        self.assertIsNone(self.session.snapshot)
        self.assertEqual(len(self.peer.reads), 1)
        self.assertFalse(self.peer.commands)


if __name__ == "__main__":
    unittest.main()

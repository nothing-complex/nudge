from collections import deque
import struct
import unittest
from unittest.mock import patch

import tangent_native
from tangent_native import Frames, NativeTangent, frame, words


RESOLVE_NAME = b"DaVinci Resolve"
REGISTRATION = words(0x81, len(RESOLVE_NAME)) + RESOLVE_NAME + words(0, 0)
TK = 0x000C0001
MF = 0x000D0001
KB = 0x000E0001
BT = 0x000F0001


class FakeSocket:
    def __init__(self):
        self.incoming = deque()
        self.sent = []

    def settimeout(self, timeout):
        pass

    def sendall(self, packet):
        self.sent.extend(Frames().feed(packet))

    def recv(self, size):
        return self.incoming.popleft()

    def readable(self, reads, writes, errors, timeout):
        return ([self] if self.incoming else []), [], []

    def feed(self, peer, *data):
        self.incoming.extend(data)
        with patch.object(tangent_native.select, "select", side_effect=self.readable):
            return peer.poll()


class TangentNativeTest(unittest.TestCase):
    def test_registration_capabilities_and_connections(self):
        connection = FakeSocket()
        peer = NativeTangent(connection, connected=("kb", "bt"))
        self.assertEqual(connection.sent, [words(1, 14, 4, 0xC, TK, 0xD, MF, 0xE, KB, 0xF, BT)])
        self.assertFalse(peer.ready)
        self.assertFalse(peer.move_encoder("kb", 8, 1))
        self.assertFalse(peer.button("bt", 1, True))

        handshake = frame(REGISTRATION + words(0xA0, KB))
        connection.feed(peer, handshake[:2], handshake[2:9])
        self.assertFalse(peer.ready)
        connection.feed(peer, handshake[9:])
        self.assertTrue(peer.ready)
        self.assertEqual(connection.sent[1:], [
            words(0x35, TK, 0), words(0x35, MF, 0), words(0x35, KB, 1), words(0x35, BT, 1),
            words(0x34, KB), words(0x34, BT),
            words(0x30, KB, 14, 12, 1, 5, 32),
        ])
        connection.feed(peer, frame(words(0xA5)))
        self.assertEqual(connection.sent[-4:], [
            words(0x35, TK, 0), words(0x35, MF, 0), words(0x35, KB, 1), words(0x35, BT, 1),
        ])

    def test_display_partial_lines_and_inverse_bytes(self):
        rows = []
        connection = FakeSocket()
        peer = NativeTangent(connection, on_display=lambda *args: rows.append(args))
        message = words(0xA1, KB, 0, 2, 5, 6) + b"Master"
        second = words(0xA1, KB, 0, 2, 12, 6) + b"O\xfffset"
        connection.feed(peer, frame(message))
        self.assertEqual(rows, [])
        connection.feed(peer, frame(REGISTRATION), frame(message + second), frame(second))
        first_row = b"     Master".ljust(32)
        actual_row = b"     Master O\xfffset".ljust(32)
        self.assertEqual(rows, [("kb", 0, 2, first_row), ("kb", 0, 2, actual_row)])
        self.assertEqual(peer.display_line("kb", 0, 2), actual_row)
        self.assertEqual(peer.display_line("kb", 0, 3), b" " * 32)
        blank = frame(words(0xA1, KB, 0, 3, 0, 32) + b" " * 32)
        connection.feed(peer, blank, blank)
        self.assertEqual(rows[-1], ("kb", 0, 3, b" " * 32))
        self.assertEqual(len(rows), 3)

    def test_signed_input_and_disconnect_gating(self):
        connection = FakeSocket()
        peer = NativeTangent(connection, connected=("kb", "bt"))
        connection.feed(peer, frame(REGISTRATION))
        self.assertTrue(peer.move_encoder("kb", 8, -12.5))
        self.assertTrue(peer.button("bt", 1, True))
        self.assertTrue(peer.button("bt", 1, False))
        self.assertEqual(connection.sent[-3:], [
            words(0x33, KB, 8) + struct.pack(">f", -12.5), words(0x31, BT, 1), words(0x32, BT, 1),
        ])
        with self.assertRaises(ValueError):
            peer.move_encoder("kb", 8, float("nan"))
        peer.set_connected("kb", False)
        self.assertEqual(connection.sent[-1], words(0x35, KB, 0))
        self.assertFalse(peer.move_encoder("kb", 8, 1))
        peer.set_connected("kb", True)
        self.assertEqual(connection.sent[-2:], [words(0x35, KB, 1), words(0x34, KB)])
        self.assertFalse(connection.feed(peer, b""))
        self.assertFalse(peer.ready)
        self.assertFalse(peer.move_encoder("kb", 8, 1))

    def test_rejects_unknown_registration_and_invalid_frame_length(self):
        connection = FakeSocket()
        peer = NativeTangent(connection)
        with self.assertRaisesRegex(ValueError, "registration"):
            connection.feed(peer, frame(words(0x81, 3) + b"bad" + words(0, 0)))
        self.assertFalse(peer.ready)
        with self.assertRaisesRegex(ValueError, "frame length"):
            connection.feed(peer, words(65537))

    def test_reconnect_delivers_same_display_text_as_before_disconnect(self):
        rows = []
        connection = FakeSocket()
        peer = NativeTangent(connection, on_display=lambda *args: rows.append(args))
        label = b"Primary".center(32)
        display = frame(words(0xA1, KB, 0, 0, 0, len(label)) + label)
        connection.feed(peer, frame(REGISTRATION), display)
        peer.set_connected("kb", False)
        connection.feed(peer, display)
        self.assertEqual(rows, [("kb", 0, 0, label)])
        peer.set_connected("kb", True)
        connection.feed(peer, display)
        self.assertEqual(rows, [("kb", 0, 0, label)] * 2)


if __name__ == "__main__":
    unittest.main()

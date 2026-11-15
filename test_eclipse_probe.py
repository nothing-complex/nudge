import unittest

from eclipse_probe import (
    Decoder, ID_REQUEST, ID_RESPONSE, OFFSET_PAGE_DOWN, OFFSET_PAGE_LED, OFFSET_PAGE_LED_OFF, OFFSET_PAGE_UP,
    SET_MODE, STARTUP_STATUS_PREFIX, OffsetSession, encode, encoder_step,
)


class EclipseProbeTest(unittest.TestCase):
    def test_fragmented_and_coalesced_packets(self):
        decoder = Decoder()
        self.assertEqual(list(decoder.feed(b"\x00\xF0\x15")), [])
        self.assertEqual(
            list(decoder.feed(b"\x25\x03\xF7" + encode(SET_MODE))),
            [ID_REQUEST, SET_MODE],
        )

    def test_recover_from_bad_or_overlong_frame(self):
        decoder = Decoder()
        bad_frames = b"\xF0\x15\x20\x03\xF7" + b"\xF0\x15\x25" + bytes(1024)
        self.assertEqual(list(decoder.feed(bad_frames + encode(ID_REQUEST))), [ID_REQUEST])

    def test_recognizes_high_bytes_in_daemon_output(self):
        decoder = Decoder()
        self.assertEqual(list(decoder.feed(bytes.fromhex("F0 15 25 BF 6B 00 F7"))), [b"\xBF\x6B\x00"])

    def test_encoder_delta(self):
        self.assertEqual(encode(encoder_step(1)), bytes.fromhex("F0 15 25 55 20 01 F7"))
        self.assertEqual(encode(encoder_step(-1)), bytes.fromhex("F0 15 25 55 20 7F F7"))
        with self.assertRaises(ValueError):
            encoder_step(2)

    def test_offset_page_requires_confirmed_startup_order(self):
        session = OffsetSession()
        with self.assertRaises(RuntimeError):
            session.relative_payload(1)
        self.assertEqual(session.receive(ID_REQUEST), ())
        self.assertEqual(session.receive(SET_MODE), ())
        self.assertEqual(session.receive(ID_REQUEST), (ID_RESPONSE,))
        self.assertEqual(session.receive(STARTUP_STATUS_PREFIX + b"sample"), (OFFSET_PAGE_DOWN, OFFSET_PAGE_UP))
        self.assertFalse(session.ready)
        self.assertEqual(session.receive(OFFSET_PAGE_LED), ())
        self.assertEqual(encode(session.relative_payload(1)), bytes.fromhex("F0 15 25 55 23 01 F7"))
        self.assertEqual(encode(session.relative_payload(-1)), bytes.fromhex("F0 15 25 55 23 7F F7"))
        with self.assertRaises(ValueError):
            session.relative_payload(64)
        session.receive(OFFSET_PAGE_LED_OFF)
        self.assertFalse(session.ready)


if __name__ == "__main__":
    unittest.main()

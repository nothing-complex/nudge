from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass
from decimal import Decimal
import unittest
from unittest.mock import patch

import mf_offset
from eclipse_probe import (
    ID_REQUEST, ID_RESPONSE, OFFSET_PAGE_DOWN, OFFSET_PAGE_LED, OFFSET_PAGE_LED_OFF,
    OFFSET_PAGE_UP, SET_MODE, STARTUP_STATUS_PREFIX, encode,
)


TITLE = "Disposable Resolve project"
INITIAL = (12.0, 10.5, 9.25)
EDITED = (11.75, 11.25, 13.5)
STARTUP = (SET_MODE, ID_REQUEST, STARTUP_STATUS_PREFIX + b"Status text")


class MotionScalingTests(unittest.TestCase):
    def test_slow_turn_accumulates_in_both_directions(self):
        for direction in (-1, 1):
            with self.subTest(direction=direction):
                remainder = Decimal(0)
                steps = []
                for _ in range(10):
                    whole, remainder = mf_offset.scale_turn(direction, Decimal("0.1"), remainder)
                    steps.append(whole)
                self.assertEqual(steps, [0] * 9 + [direction])
                self.assertEqual(remainder, 0)

    def test_opposite_slow_motion_cancels(self):
        self.assertEqual(mf_offset.scale_turn(-3, Decimal("0.1"), Decimal("0.3")), (0, Decimal(0)))


@dataclass(frozen=True)
class Iteration:
    incoming: tuple = ()
    deltas: tuple = (0, 0, 0)
    readback: tuple | None = INITIAL
    during_input: tuple = ()
    foreground: bool = True


class ImmediateExecutor:
    """Finish each fake read immediately and let the real loop consume it."""

    def __init__(self, max_workers):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def submit(self, function, *args):
        result = Future()
        result.set_result(function(*args))
        return result


class SimulatedRun:
    """Script the two endpoints and clock while running the real relay loop."""

    def __init__(self, iterations):
        self.iterations = iterations
        self.tick = -1
        self.incoming = deque()
        self.sent = []
        self.display = []
        self.logs = []

    @property
    def iteration(self):
        return self.iterations[self.tick]

    def run(self):
        with (
            patch.object(mf_offset, "MfDisplay", return_value=self),
            patch.object(mf_offset, "ThreadPoolExecutor", ImmediateExecutor),
            patch.object(mf_offset, "read_offset", side_effect=lambda *_: self.iteration.readback),
            patch.object(mf_offset, "foreground_title", side_effect=self.foreground_title),
            patch.object(mf_offset, "log", side_effect=self.logs.append),
            patch.object(mf_offset.time, "monotonic", side_effect=lambda: self.tick * 0.25),
            patch.object(mf_offset.select, "select", side_effect=self.select),
        ):
            mf_offset.ring_test(self, 60, TITLE, "fake-reader.exe", self)
        return self

    def settimeout(self, seconds):
        pass

    def exists(self):
        self.tick += 1
        if self.tick == len(self.iterations):
            return True
        self.queue(self.iteration.incoming)
        return False

    def queue(self, payloads):
        if payloads:
            self.incoming.append(b"".join(map(encode, payloads)))

    def select(self, readable, writable, exceptional, timeout):
        return ([self] if self.incoming else []), [], []

    def recv(self, limit):
        return self.incoming.popleft()

    def sendall(self, packet):
        self.sent.append((self.tick, packet))

    def foreground_title(self):
        return TITLE if self.iteration.foreground else "Another application"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def write_line(self, screen, row, text):
        self.display.append((self.tick, screen, row, text))

    def read_input(self, timeout):
        self.queue(self.iteration.during_input)
        return {"deltas": self.iteration.deltas}

    def ring_packets(self):
        return [(tick, packet) for tick, packet in self.sent if packet[3:5] == b"\x55\x23"]


class MfOffsetTest(unittest.TestCase):
    def test_confirmed_page_forwards_signed_ring_and_displays_only_host_values(self):
        run = SimulatedRun([
            Iteration(STARTUP, (4, -5, 8)),
            Iteration(deltas=(2, 3, -6)),
            Iteration((OFFSET_PAGE_LED,), (9, -8, 0)),
            Iteration(deltas=(8, 4, 100)),
            Iteration(deltas=(0, 0, -65), readback=EDITED),
            Iteration(deltas=(0, 0, 21), readback=EDITED, foreground=False),
        ]).run()

        self.assertEqual(run.sent[:3], [
            (0, encode(ID_RESPONSE)),
            (0, encode(OFFSET_PAGE_DOWN)),
            (0, encode(OFFSET_PAGE_UP)),
        ])
        self.assertEqual(run.ring_packets(), [
            (3, bytes.fromhex("F0 15 25 55 23 3F F7")),
            (3, bytes.fromhex("F0 15 25 55 23 25 F7")),
            (4, bytes.fromhex("F0 15 25 55 23 40 F7")),
            (4, bytes.fromhex("F0 15 25 55 23 7F F7")),
        ])
        self.assertEqual(
            [(tick, text) for tick, screen, row, text in run.display if (screen, row) == (0, 1)],
            [
                (-1, "Waiting for Resolve"),
                (1, "R 12.00 G 10.50 B 9.25"),
                (5, "R 11.75 G 11.25 B 13.50"),
                (6, "Value unavailable"),
            ],
        )
        self.assertEqual(run.display[-1], (6, 0, 4, "Offset control stopped"))

    def test_page_deselection_clears_control_prompt_and_blocks_ring(self):
        run = SimulatedRun([
            Iteration(STARTUP),
            Iteration((OFFSET_PAGE_LED,)),
            Iteration((OFFSET_PAGE_LED_OFF,), (0, 0, 8)),
        ]).run()

        self.assertEqual(run.ring_packets(), [])
        self.assertIn((1, 0, 4, "Turn Mf ring"), run.display)
        self.assertIn((2, 0, 4, "Resolve unavailable"), run.display)

    def test_page_deselection_during_hid_read_blocks_ring(self):
        run = SimulatedRun([
            Iteration(STARTUP),
            Iteration((OFFSET_PAGE_LED,)),
            Iteration(deltas=(0, 0, 8), during_input=(OFFSET_PAGE_LED_OFF,)),
            Iteration(),
        ]).run()

        self.assertEqual(run.ring_packets(), [])


if __name__ == "__main__":
    unittest.main()

from decimal import Decimal
import io
import json
import unittest
from unittest.mock import patch

import element_resolve
from element_resolve import RgbWorker, read_control_values


class FakeHelper:
    """A running --rgb-worker that answers each request line with one response line."""

    def __init__(self, answer):
        self.answer = answer
        self.requests = []
        self.killed = False
        self.stdout = io.StringIO()
        helper = self

        class Input(io.StringIO):
            def flush(self):
                for line in self.getvalue().splitlines()[len(helper.requests):]:
                    request = json.loads(line)
                    helper.requests.append(request)
                    response = helper.answer(request)
                    if response is not None:
                        helper.lines.put(json.dumps(response) + "\n")

        self.stdin = Input()
        self.lines = None

    def poll(self):
        return 0 if self.killed else None

    def kill(self):
        self.killed = True

    def wait(self):
        return 0


class ReadWorkerTests(unittest.TestCase):
    def start(self, answer):
        helpers = []

        def popen(args, **options):
            self.assertEqual(args[1:], ["--rgb-worker"])
            helper = FakeHelper(answer)
            helpers.append(helper)
            return helper

        self.enterContext(patch.object(element_resolve.subprocess, "Popen", popen))
        self.enterContext(patch.object(element_resolve.subprocess, "CREATE_NO_WINDOW", 0, create=True))
        self.enterContext(patch.object(element_resolve, "Thread"))
        worker = RgbWorker("helper.exe")
        original_start = worker.start

        def start():
            original_start()
            helpers[-1].lines = worker.responses

        worker.start = start
        return worker, helpers

    def test_reads_reuse_one_running_helper(self):
        worker, helpers = self.start(lambda request: {"values": {"lift_m": 0.02, "gain_m": "x"}, "reason": None})
        for _ in range(3):
            values = read_control_values("helper.exe", "Project - DaVinci Resolve", ("lift_m", "gain_m", "gamma_m"),
                                         worker)
            self.assertEqual(values, {"lift_m": Decimal("0.02")})
        self.assertEqual(len(helpers), 1)
        self.assertEqual(helpers[0].requests[-1],
                         {"Title": "Project - DaVinci Resolve", "Fields": ["lift_m", "gain_m", "gamma_m"]})

    def test_unanswered_read_restarts_the_helper_next_time(self):
        answers = iter((None, {"values": {"lift_m": 0.5}}))
        worker, helpers = self.start(lambda request: next(answers))
        with patch.object(element_resolve, "READ_TIMEOUT", 0.01):
            self.assertEqual(worker.read("Project", ("lift_m",)), {})
            self.assertTrue(helpers[0].killed)
            self.assertEqual(worker.read("Project", ("lift_m",)), {"lift_m": Decimal("0.5")})
        self.assertEqual(len(helpers), 2)

    def test_failed_read_reports_no_values(self):
        worker, _ = self.start(lambda request: {"values": None, "reason": "wrong_foreground_window"})
        self.assertEqual(worker.read("Project", ("lift_m",)), {})


if __name__ == "__main__":
    unittest.main()

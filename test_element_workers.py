from queue import Empty, Queue
from threading import Event
import time
import unittest
from unittest.mock import patch

from element_workers import ModuleSession, PanelWorkers


class FakePanel:
    def __init__(self, name):
        self.name = name
        self.reads = Queue()
        self.writes = Queue()
        self.closed = Event()
        self.write_error = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed.set()

    def read_input(self, timeout):
        try:
            report = self.reads.get(timeout=timeout)
        except Empty:
            return None
        if isinstance(report, OSError):
            raise report
        return report

    def write_row(self, *args):
        if self.write_error is not None:
            raise self.write_error
        self.writes.put(args)

    def report(self, buttons=0, delta=0):
        self.reads.put({"buttons": buttons, "deltas": (delta,)})


class PanelWorkersTests(unittest.TestCase):
    def wait_for(self, condition):
        deadline = time.monotonic() + 2.0
        while not condition():
            if time.monotonic() >= deadline:
                self.fail("Timed out waiting for a test panel session")
            time.sleep(0.005)

    def test_writer_keeps_latest_row_during_the_cooldown(self):
        panel = FakePanel("mf")
        panel.next_write = 1.075
        workers = PanelWorkers(("mf",))
        session = ModuleSession(panel)
        workers.connected["mf"] = session
        workers.display("mf", 1, 4, b"Offset 1.01".ljust(32), partial=True)
        now = 1.0
        writes = []

        def wait(delay):
            nonlocal now
            workers.display("mf", 1, 4, b"Offset 1.05".ljust(32), priority=True)
            now += delay

        def write(*row):
            writes.append(row)
            session.stop.set()

        with (patch.object(workers.condition, "wait", side_effect=wait),
              patch("element_workers.time.monotonic", side_effect=lambda: now),
              patch.object(panel, "write_row", side_effect=write)):
            workers.write(session)
        self.assertEqual(writes, [(1, 4, b"Offset 1.05".ljust(32))])

    def test_priority_feedback_allows_a_waiting_label_after_two_urgent_writes(self):
        panel = FakePanel("mf")
        workers = PanelWorkers(("mf",))
        session = ModuleSession(panel)
        workers.connected["mf"] = session
        for row, priority in ((2, False), (0, True), (4, True), (1, True)):
            workers.display("mf", 1, row, b" " * 32, priority=priority)
        rows = []

        def write(display, row, payload):
            rows.append(row)
            if len(rows) == 4:
                session.stop.set()

        with patch.object(panel, "write_row", side_effect=write):
            workers.write(session)
        self.assertEqual(rows, [0, 4, 2, 1])

    def test_read_failure_leaves_other_panel_live_and_restores_current_rows(self):
        knob, wheels = FakePanel("kb"), FakePanel("tk")
        available = {"kb": knob, "tk": wheels}

        def open_panel(name):
            if (panel := available.pop(name, None)) is None:
                raise OSError("Not plugged in")
            return panel

        with PanelWorkers(available, open_panel=open_panel, retry_interval=0.01) as workers:
            self.wait_for(lambda: set(workers.sessions()) == {"kb", "tk"})
            initial = workers.sessions()
            knob.report()
            knob.report(1, 3)
            timestamp, name, report = workers.input.get(timeout=1)
            self.assertTrue(workers.report_is_current(timestamp, name, initial))
            self.assertEqual(report, {"buttons": 1, "deltas": (3,)})

            knob.reads.put(OSError("Cable unplugged"))
            self.assertTrue(knob.closed.wait(1))
            self.assertEqual(workers.sessions(), {"tk": initial["tk"]})
            self.assertFalse(workers.report_is_current(timestamp, name, initial))
            wheels.report()
            wheels.report(0, -7)
            self.assertEqual(workers.input.get(timeout=1)[1:], ("tk", {"buttons": 0, "deltas": (-7,)}))

            workers.display("kb", 0, 1, b"Old label".ljust(32))
            wanted = b"Current label".ljust(32)
            workers.display("kb", 0, 1, wanted)
            replacement = FakePanel("kb")
            # The accelerated 10 ms retry can fit inside a Windows Python 3.12
            # clock tick. Production reconnects wait a full second.
            self.wait_for(lambda: time.monotonic() > timestamp)
            available["kb"] = replacement
            self.assertEqual(replacement.writes.get(timeout=1), (0, 1, wanted))
            recovered = workers.sessions()
            self.assertEqual(recovered["tk"], initial["tk"])
            self.assertGreater(recovered["kb"], initial["kb"])
            self.assertFalse(workers.report_is_current(timestamp, name, recovered))

            replacement.report(1, 50)
            replacement.report(1)
            replacement.report()
            replacement.report(1, -6)
            self.assertEqual([workers.input.get(timeout=1)[2] for _ in range(3)], [
                {"buttons": 0, "deltas": (0,)}, {"buttons": 0, "deltas": (0,)},
                {"buttons": 1, "deltas": (-6,)},
            ])
        self.assertTrue(wheels.closed.is_set())
        self.assertTrue(replacement.closed.is_set())

    def test_write_failure_closes_just_its_panel(self):
        knobs = FakePanel("kb")
        buttons = FakePanel("bt")
        knobs.write_error = OSError("Cable unplugged during OLED update")
        available = {"kb": knobs, "bt": buttons}

        def open_panel(name):
            if (panel := available.pop(name, None)) is None:
                raise OSError("Not plugged in")
            return panel

        with PanelWorkers(available, open_panel=open_panel, retry_interval=0.01) as workers:
            self.wait_for(lambda: set(workers.sessions()) == {"kb", "bt"})
            label = b"Current".ljust(32)
            workers.display("kb", 0, 1, label)
            workers.display("bt", 0, 2, label)
            self.assertTrue(knobs.closed.wait(1))
            self.assertFalse(buttons.closed.is_set())
            self.assertEqual(buttons.writes.get(timeout=1), (0, 2, label))

    def test_missing_module_can_join_an_existing_session(self):
        buttons = FakePanel("bt")
        absent = Event()
        available = {"bt": buttons}

        def open_panel(name):
            if (panel := available.pop(name, None)) is None:
                absent.set()
                raise OSError("Not plugged in")
            return panel

        with PanelWorkers(("kb", "bt"), open_panel=open_panel, retry_interval=0.01) as workers:
            self.assertTrue(absent.wait(1))
            self.wait_for(lambda: set(workers.sessions()) == {"bt"})
            previous = workers.sessions()["bt"]
            available["kb"] = FakePanel("kb")
            self.wait_for(lambda: set(workers.sessions()) == {"kb", "bt"})
            self.assertEqual(workers.sessions()["bt"], previous)


if __name__ == "__main__":
    unittest.main()

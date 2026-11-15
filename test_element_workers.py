from queue import Empty, Queue
from threading import Event
import time
import unittest

from element_workers import PanelWorkers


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

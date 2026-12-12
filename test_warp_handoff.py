from contextlib import contextmanager, nullcontext
import errno
from functools import partial
from pathlib import Path
from queue import SimpleQueue
from threading import Event
import time
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

from element_idle import PanelScreens
from element_resolve import run_bridge, run_tray_session
from element_settings import Preferences
from element_workers import ModuleSession, PanelWorkers


class WarpHandoffTest(unittest.TestCase):
    def test_quitting_hub_resumes_after_the_port_is_released(self):
        with patch.object(PanelScreens, "start_intro", autospec=True, side_effect=PanelScreens.start_intro) as intro:
            events, tray = self.handoff()
        intro.assert_called_once()
        self.assertEqual(events, [
            "bind", "open panels", "close panels", "close listener", "launch hub",
            "hub running", "hub closed", "port busy", "bind", "open panels",
            "close panels", "close listener",
        ])
        self.assertIsNone(tray.hub_handoff)
        self.assertIsNone(tray.handoff_error)

    def test_quitting_nudge_while_hub_runs_keeps_hub_running(self):
        events, _ = self.handoff(quit_nudge=True)
        self.assertEqual(events, [
            "bind", "open panels", "close panels", "close listener", "launch hub", "hub running",
        ])

    def test_launch_failure_allows_nudge_to_resume(self):
        events, tray = self.handoff(launch_fails=True)
        self.assertEqual(events, [
            "bind", "open panels", "close panels", "close listener", "launch hub", "bind",
            "open panels", "close panels", "close listener",
        ])
        self.assertEqual(tray.handoff_error, "Tangent Hub could not start")

    def test_startup_waits_for_the_port_before_opening_panels(self):
        events, _ = self.handoff(busy_on_start=True)
        self.assertEqual(events[:3], ["port busy at startup", "bind", "open panels"])

    def test_assigned_button_can_handoff_without_a_resolve_connection(self):
        events, tray = self.handoff(button=True)
        tray.request_hub_handoff.assert_called_once_with()
        self.assertIn("launch hub", events)
        self.assertEqual(tray.routed_reports, [
            {"buttons": 0, "deltas": ()},      # An old press cannot trigger the switch.
            {"buttons": 0, "deltas": (1,)},    # Holding the button does not swallow a knob turn.
            {"buttons": 0, "deltas": ()},
        ])

    def test_calibration_swallows_turns_and_warp_before_routing(self):
        from element_calibration import Calibration
        calibration = Calibration("resolve_knobs", False, time.monotonic() - 1)
        events, tray = self.handoff(button=True, calibration=calibration)
        tray.request_hub_handoff.assert_not_called()
        self.assertNotIn("launch hub", events)
        self.assertTrue(calibration.snapshot(time.monotonic() + 1)[0])
        self.assertEqual(len(tray.routed_reports), 4)
        self.assertTrue(all(not r["buttons"] and not any(r["deltas"]) for r in tray.routed_reports))

    def handoff(self, *, quit_nudge=False, launch_fails=False, button=False, busy_on_start=False, calibration=None):
        events = []
        assignments = {"Global/kb/Warp shortcut/0": "warp"} if button else {}
        preferences = Preferences(capture_mode="off", assignments=assignments)
        tray = SimpleNamespace(exiting=Event(), commands=SimpleQueue(),
                               hub_handoff=None, handoff_error=None, ready=False, routed_reports=[])
        if calibration:
            tray.settings_window = SimpleNamespace(calibration=calibration)
        args = SimpleNamespace(settings_file=Path("mock-settings.json"), seconds=3, stop_file=None,
                               stock_layout=False, mf_color_offset=None, offset_speed=None, trace=False)
        hub = Path("Tangent") / "TangentHub.exe"

        def request_hub_handoff():
            tray.hub_handoff = hub
            return True

        tray.request_hub_handoff = Mock(side_effect=request_hub_handoff)

        def tray_factory(get_preferences, *, stock):
            tray.preferences = get_preferences
            return nullcontext(tray)

        @contextmanager
        def worker_factory(**kwargs):
            with PanelWorkers(panel_names=(), **kwargs) as workers:
                events.append("open panels")
                if button and "launch hub" not in events:
                    now = time.monotonic()
                    workers.connected["kb"] = ModuleSession(SimpleNamespace(name="kb"), started_at=now - 2)
                    workers.input.put((now - 1, "kb", {"buttons": 1, "deltas": ()}))
                    workers.input.put((now, "kb", {"buttons": 1, "deltas": (1,)}))
                    workers.input.put((now, "kb", {"buttons": 0, "deltas": ()}))
                    workers.input.put((now, "kb", {"buttons": 1, "deltas": ()}))
                yield workers
            events.append("close panels")

        def accept():
            if "launch hub" in events or calibration:
                tray.exiting.set()
            elif not button:
                self.assertTrue(tray.ready)
                tray.hub_handoff = hub
            else:
                self.fail("A Warp shortcut should hand off before accepting a Resolve connection")
            raise TimeoutError

        def open_listener():
            if busy_on_start and not events:
                events.append("port busy at startup")
                raise OSError(errno.EADDRINUSE, "Fixture: another application owns the port")
            if events == ["port busy at startup"]:
                self.assertIn("Connection busy", tray.status)
            if "hub closed" in events and "port busy" not in events:
                events.append("port busy")
                raise OSError(errno.EADDRINUSE, "Fixture: Hub connection is still closing")
            events.append("bind")
            listener = MagicMock()
            listener.accept.side_effect = accept
            listener.__exit__.side_effect = lambda *exc: events.append("close listener")
            return listener

        def poll():
            if "hub running" in events:
                events.append("hub closed")
                return 0
            events.append("hub running")
            if quit_nudge:
                tray.exiting.set()
            return None

        def launch(command, **kwargs):
            self.assertEqual(command, [str(hub)])
            self.assertEqual(tray.hub_handoff, hub)
            events.append("launch hub")
            if launch_fails:
                raise OSError("Fixture: executable disappeared")
            return process

        process = Mock(poll=Mock(side_effect=poll))

        original_screen_report = PanelScreens.report

        def screen_report(screens, name, report, now, fresh):
            tray.routed_reports.append(report)
            return original_screen_report(screens, name, report, now, fresh)

        with (patch("element_resolve.open_listener", side_effect=open_listener),
              patch("element_resolve.run_bridge", partial(run_bridge, workers_factory=worker_factory)),
              patch("element_resolve.load_preferences", return_value=preferences),
              patch("element_resolve.subprocess.Popen", side_effect=launch),
              patch.object(PanelScreens, "report", autospec=True, side_effect=screen_report),
              patch("element_resolve.log")):
            self.assertEqual(run_tray_session(args, None, tray_factory), 0)
        process.terminate.assert_not_called()
        process.kill.assert_not_called()
        return events, tray

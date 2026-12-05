from pathlib import PureWindowsPath
from queue import Empty
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from element_focus import CaptureOneForeground, CaptureOneWindow, ProjectWindow, ResolveProjectWindow
import element_resolve


class ResolveWindowTests(unittest.TestCase):
    def test_transport_key_only_posts_a_pair_to_the_verified_resolve_window(self):
        project = ProjectWindow(10, 3, "DaVinci Resolve Studio - Cut 1")
        window = object.__new__(ResolveProjectWindow)
        window.foreground = Mock(return_value=10)
        window.key_state = Mock(return_value=0)
        window.map_virtual_key = Mock(return_value=0x25)
        window.post_message = Mock(return_value=True)
        window.is_child = Mock(side_effect=lambda root, child: root == 10 and child in (12, 20))

        def thread_for_window(handle, process_id):
            process_id._obj.value = 3 if handle != 20 else 4
            return 5

        def gui_info(thread, info):
            self.assertEqual(thread, 5)
            info._obj.active = 10
            info._obj.focus = focus
            info._obj.flags = flags
            return True

        window.window_process = thread_for_window
        window.gui_thread_info = gui_info
        focus, flags = 12, 0
        with patch.object(ResolveProjectWindow, "__call__", return_value=project):
            self.assertTrue(window.playback_key(project, ord("K")))
            down = 1 | (0x25 << 16)
            self.assertEqual(window.post_message.call_args_list, [
                call(12, 0x100, ord("K"), down), call(12, 0x101, ord("K"), down | (3 << 30)),
            ])
            focus = 20
            self.assertFalse(window.playback_key(project, ord("K")))
            focus, flags = 12, 4
            self.assertFalse(window.playback_key(project, ord("K")))
            flags = 0
            window.foreground.return_value = 11
            self.assertFalse(window.playback_key(project, ord("K")))
            window.foreground.return_value = 10
            window.key_state.return_value = 0x8000
            self.assertFalse(window.playback_key(project, ord("K")))
        with patch.object(ResolveProjectWindow, "__call__", return_value=None):
            self.assertFalse(window.playback_key(project, ord("K")))
        self.assertEqual(window.post_message.call_count, 2)

    def test_transport_falls_back_only_before_a_key_down_is_queued(self):
        project = ProjectWindow(10, 3, "DaVinci Resolve Studio - Cut 1")
        window = object.__new__(ResolveProjectWindow)
        window.foreground = Mock(return_value=10)
        window.key_state = Mock(return_value=0)
        window.map_virtual_key = Mock(return_value=0x25)
        window.playback_target = Mock(return_value=10)
        window.post_message = Mock(side_effect=[False, True, False])
        with patch.object(ResolveProjectWindow, "__call__", return_value=project):
            self.assertFalse(window.playback_key(project, ord("J")))
            self.assertTrue(window.playback_key(project, ord("J")))
        self.assertEqual(window.post_message.call_count, 3)

    def test_only_accepts_project_windows_from_the_first_verified_resolve_process(self):
        window = object.__new__(ResolveProjectWindow)
        caption = "DaVinci Resolve Studio - Cut 1"
        image = r"D:\Apps\Blackmagic Design\DaVinci Resolve\Resolve.exe"
        process_id = 3
        owner = 10

        def read_caption(_, buffer, __):
            buffer.value = caption
            return len(caption)

        def read_pid(_, pointer):
            pointer._obj.value = process_id
            return 5

        def read_image(_, __, buffer, length):
            buffer.value = image
            length._obj.value = len(image)
            return True

        window.foreground = lambda: 10
        window.ancestor = lambda *_: owner
        window.window_process = read_pid
        window.title_length = lambda _: len(caption)
        window.window_title = read_caption
        window.open_process = lambda *_: 7
        window.process_image = read_image
        window.close_handle = lambda _: True
        window.process_id = None

        owner = 11
        self.assertIsNone(window())
        owner = 10
        caption = "DaVinci Resolve Studio - Project Manager"
        self.assertIsNone(window())
        caption = "DaVinci Resolve Studio - Cut 1"
        image = r"C:\Other\Resolve.exe"
        self.assertIsNone(window())
        image = r"D:\Apps\Blackmagic Design\DaVinci Resolve\Resolve.exe"
        self.assertEqual(window(), ProjectWindow(10, process_id, caption))
        caption = "DaVinci Resolve Studio - Cut 2"
        self.assertEqual(window(), ProjectWindow(10, process_id, caption))
        process_id = 4
        self.assertIsNone(window())


class CaptureOneWindowTests(unittest.TestCase):
    def test_separates_same_executable_name_by_process_path_version_and_window(self):
        window = object.__new__(CaptureOneForeground)
        legacy = PureWindowsPath(r"C:\Program Files\Capture One\Capture One\CaptureOne.exe")
        trial = legacy.parent.parent / "Capture One 16.9" / legacy.name
        unrelated = PureWindowsPath(r"C:\Other\CaptureOne.exe")
        images = {3: legacy, 4: trial, 5: unrelated}
        versions = {legacy: (16, 4, 6, 2414), trial: (16, 9, 1, 3943)}
        selected = (3, 10)

        def read_pid(_, pointer):
            pointer._obj.value = selected[0]
            return 5

        window.foreground = lambda: selected[1]
        window.window_process = read_pid
        window.executable_path = images.get
        window.file_version = versions.get
        window.last_window = None

        self.assertEqual(window(), CaptureOneWindow(3, 10, legacy, versions[legacy]))
        selected = (4, 20)
        self.assertEqual(window(), CaptureOneWindow(4, 20, trial, versions[trial]))
        selected = (4, 21)
        self.assertEqual(window(), CaptureOneWindow(4, 21, trial, versions[trial]))
        selected = (5, 30)
        self.assertIsNone(window())


class FocusSessionTests(unittest.TestCase):
    def run_session(self, steps, *, follow=False, masks=None):
        current = iter(steps)
        now = 0.0
        observation = report = None
        seen = []
        trace = []

        def stopping():
            nonlocal now, observation, report
            step = next(current, None)
            if step is None:
                return True
            now, observation, report = step
            return False

        def next_input(*, timeout):
            if report is None:
                raise Empty
            timestamp, buttons = report
            return timestamp, "kb", {"buttons": buttons, "deltas": [1]}

        class Host:
            ready = True

            def __init__(self, *args, **kwargs):
                self.rows = {"old": True}

            def poll(self):
                return True

        class Layout:
            def __init__(self, host, *args, **kwargs):
                self.active = False
                self.host = host
                self.buttons = {}

            def set_active(self, active, when):
                self.active = active

            def advance(self, when):
                pass

            def reset_project(self):
                trace.append(("reset", self.active, not self.host.rows))

            def input(self, name, payload, when, fresh=True, *, captured_at=None):
                seen.append((when, self.active, fresh, self.buttons.get(name)))
                self.buttons[name] = payload["buttons"]

        workers = SimpleNamespace(panel_names=("kb",), stop=Event(), sessions=lambda: {"kb": 0.0},
                                  devices=lambda: {"kb"},
                                  input=SimpleNamespace(get=next_input), report_is_current=lambda *_: True,
                                  drain=lambda: None)
        screens = SimpleNamespace(buttons=masks or {}, display=lambda *_: None, connected=lambda _: None,
                                  focused=lambda _: None, advance=lambda _: None, report=lambda *_: None)
        title = "DaVinci Resolve Studio - Current"
        with (patch.object(element_resolve, "NativeTangent", Host),
              patch.object(element_resolve, "ElementLayout", Layout),
              patch.object(element_resolve, "foreground_title", lambda: observation),
              patch.object(element_resolve, "ResolveProjectWindow", lambda: lambda: observation),
              patch.object(element_resolve, "log", lambda text: trace.append(text)),
              patch.object(element_resolve.time, "monotonic", lambda: now)):
            element_resolve.serve(None, workers, screens, None, title, 0.5, False, False, stopping,
                                  follow_project=follow)
        return seen, trace

    def test_exact_title_drops_motion_captured_before_activation_and_preserves_held_mask(self):
        project = "DaVinci Resolve Studio - Current"
        seen, _ = self.run_session([
            (1.0, None, None),
            (1.2, project, (1.1, 0)),
            (1.3, project, (1.3, 0)),
            (1.4, None, None),
            (1.7, project, (1.5, 0)),
            (1.8, project, (1.8, 0)),
            (4.0, project, (1.9, 0)),
        ], masks={"kb": 1})
        self.assertEqual(seen, [(1.2, True, False, 1), (1.3, True, True, 0),
                                (1.7, True, False, 0), (1.8, True, True, 0), (4.0, True, False, 0)])

    def test_follow_project_waits_for_fresh_focus_and_rebinds_only_for_a_different_project(self):
        first = ProjectWindow(12, 1, "DaVinci Resolve Studio - Cut 1")
        second = ProjectWindow(12, 1, "DaVinci Resolve Studio - Cut 2")
        seen, trace = self.run_session([
            (1.0, first, None),
            (1.1, first, (1.1, 0)),
            (1.3, first, (1.2, 0)),
            (1.4, None, None),
            (1.5, first, None),
            (1.8, first, (1.8, 0)),
            (2.0, second, (2.0, 0)),
            (2.3, second, (2.2, 0)),
            (2.4, second, (2.4, 0)),
        ], follow=True)
        self.assertEqual(seen, [(1.1, False, True, None), (1.3, True, False, 0), (1.8, True, True, 0),
                                (2.0, False, True, 0), (2.3, True, False, 0), (2.4, True, True, 0)])
        self.assertEqual(trace, [f"Following Resolve project: {first.title}", ("reset", False, True),
                                 f"Following Resolve project: {second.title}"])

"""Identify the foreground Resolve project or exact Capture One process and window."""

import ctypes as ct
import time
from ctypes import wintypes as wt
from dataclasses import dataclass
from pathlib import PureWindowsPath

from element_hid import bind


PROJECT_PREFIXES = ("DaVinci Resolve Studio - ", "DaVinci Resolve - ")
RESOLVE_IMAGE = ("blackmagic design", "davinci resolve", "resolve.exe")
CAPTURE_ONE_16_4 = (16, 4, 6, 2414)
CAPTURE_ONE_16_9 = (16, 9, 1, 3943)
CAPTURE_ONE_VERSIONS = frozenset((CAPTURE_ONE_16_4, CAPTURE_ONE_16_9))
GA_ROOTOWNER = 3
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
PLAYBACK_MODIFIERS = (0x10, 0x11, 0x12, 0x5B, 0x5C)
GUI_MENU_OR_MOVE = 0x1E


class KeyboardInput(ct.Structure):
    _fields_ = [("vk", wt.WORD), ("scan", wt.WORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                ("extra", ct.c_size_t)]


class MouseInputPad(ct.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("data", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD),
                ("extra", ct.c_size_t)]


class InputUnion(ct.Union):
    _fields_ = [("ki", KeyboardInput), ("mi", MouseInputPad)]


class KeyInput(ct.Structure):
    _fields_ = [("type", wt.DWORD), ("u", InputUnion)]


KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP = 0x0001, 0x0002
EXTENDED_KEYS = frozenset((0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F))


class GuiThreadInfo(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("flags", wt.DWORD),
        ("active", wt.HWND), ("focus", wt.HWND), ("capture", wt.HWND),
        ("menu_owner", wt.HWND), ("move_size", wt.HWND), ("caret", wt.HWND),
        ("caret_bounds", wt.RECT),
    ]


@dataclass(frozen=True)
class ProjectWindow:
    handle: int
    process_id: int
    title: str


@dataclass(frozen=True)
class CaptureOneWindow:
    process_id: int
    handle: int
    image: PureWindowsPath
    version: tuple[int, int, int, int] | None


def is_project_caption(title):
    for prefix in PROJECT_PREFIXES:
        if title.startswith(prefix):
            name = title[len(prefix):].strip()
            return bool(name) and name.casefold() != "project manager"
    return False


class ResolveProjectWindow:
    def __init__(self):
        user = ct.WinDLL("user32")
        kernel = ct.WinDLL("kernel32")
        dword_pointer = ct.POINTER(wt.DWORD)
        self.foreground = bind(user, "GetForegroundWindow", wt.HWND)
        self.ancestor = bind(user, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
        self.window_process = bind(user, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, dword_pointer)
        self.title_length = bind(user, "GetWindowTextLengthW", ct.c_int, wt.HWND)
        self.window_title = bind(user, "GetWindowTextW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int)
        self.open_process = bind(kernel, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
        self.process_image = bind(kernel, "QueryFullProcessImageNameW", wt.BOOL,
                                  wt.HANDLE, wt.DWORD, wt.LPWSTR, dword_pointer)
        self.close_handle = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
        self.post_message = bind(user, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        self.gui_thread_info = bind(user, "GetGUIThreadInfo", wt.BOOL, wt.DWORD, ct.POINTER(GuiThreadInfo))
        self.is_child = bind(user, "IsChild", wt.BOOL, wt.HWND, wt.HWND)
        self.map_virtual_key = bind(user, "MapVirtualKeyW", wt.UINT, wt.UINT, wt.UINT)
        self.key_state = bind(user, "GetAsyncKeyState", ct.c_short, ct.c_int)
        self.send_input = bind(user, "SendInput", wt.UINT, wt.UINT, ct.POINTER(KeyInput), ct.c_int)
        self.process_id = None

    def playback_target(self, project):
        process_id = wt.DWORD()
        thread = self.window_process(project.handle, ct.byref(process_id))
        if not thread or process_id.value != project.process_id:
            return None
        info = GuiThreadInfo(size=ct.sizeof(GuiThreadInfo))
        if (not self.gui_thread_info(thread, ct.byref(info)) or info.active != project.handle
                or not info.focus or info.flags & GUI_MENU_OR_MOVE):
            return None
        if info.focus != project.handle and not self.is_child(project.handle, info.focus):
            return None
        if (self.window_process(info.focus, ct.byref(process_id)) != thread
                or process_id.value != project.process_id):
            return None
        return info.focus

    def playback_down(self, project, key, expected_target=None):
        """Return the exact recipient and message bits only after a successful down."""
        if project is None or self() != project:
            return None
        if any(self.key_state(vk) & 0x8000 for vk in (*PLAYBACK_MODIFIERS, key)):
            return None
        target = self.playback_target(project)
        scancode = self.map_virtual_key(key, 0)
        if (not target or not scancode or (expected_target is not None and target != expected_target)
                or self.foreground() != project.handle
                or self.playback_target(project) != target):
            return None
        event = 1 | (scancode << 16)
        return (target, event) if self.post_message(target, WM_KEYDOWN, key, event) else None

    def playback_key(self, project, key):
        """Single tap for Stop outside the Edit and Color layouts."""
        receipt = self.playback_down(project, key)
        if not receipt:
            return False
        target, event = receipt
        # A queued key-down may already have run. Never send a second transport action.
        self.post_message(target, WM_KEYUP, key, event | (3 << 30))
        return True

    def shortcut_target(self, project, key, owned=()):
        if project is None or self() != project or self.foreground() != project.handle:
            return None
        if any(self.key_state(vk) & 0x8000 for vk in (*PLAYBACK_MODIFIERS, key) if vk not in owned):
            return None
        return self.playback_target(project)

    def shortcut_events(self, downs, ups, project=None, target=None):
        """Only key-ups for previously sent keys may bypass the foreground check."""
        def event(vk, up):
            flags = (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_KEYS else 0)
            return KeyInput(type=1, u=InputUnion(ki=KeyboardInput(vk=vk, scan=self.map_virtual_key(vk, 0) & 0xFF,
                                                                   flags=flags)))

        events = [event(vk, False) for vk in downs] + [event(vk, True) for vk in ups]
        array = (KeyInput * len(events))(*events)
        if downs and (not project or not target or self.foreground() != project.handle
                      or self.playback_target(project) != target):
            return 0
        return self.send_input(len(events), array, ct.sizeof(KeyInput))

    def shortcut(self, project, modifiers, key):
        """Immediate tap for a gesture recognised only on release."""
        target = self.shortcut_target(project, key)
        if not target:
            return False
        order = (*modifiers, key)
        sent = self.shortcut_events(order, reversed(order), project, target)
        if sent != 2 * len(order):
            if sent:
                self.shortcut_events((), reversed(order))
            return False
        return True

    def is_resolve_process(self, process_id):
        return self.image_matches(process_id, RESOLVE_IMAGE)

    def image_matches(self, process_id, image_tail):
        path = self.executable_path(process_id)
        return path is not None and tuple(part.casefold() for part in path.parts[-len(image_tail):]) == image_tail

    def executable_path(self, process_id):
        process = self.open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
        if not process:
            return None
        try:
            length = wt.DWORD(32768)
            image = ct.create_unicode_buffer(length.value)
            if not self.process_image(process, 0, image, ct.byref(length)):
                return None
            return PureWindowsPath(image.value)
        finally:
            self.close_handle(process)

    def __call__(self):
        handle = self.foreground()
        if not handle or self.ancestor(handle, GA_ROOTOWNER) != handle:
            return None
        process_id = wt.DWORD()
        if not self.window_process(handle, ct.byref(process_id)) or not process_id.value:
            return None
        pid = process_id.value
        if self.process_id is not None and pid != self.process_id:
            return None

        length = self.title_length(handle)
        if not 0 < length <= 32767:
            return None
        text = ct.create_unicode_buffer(length + 1)
        if self.window_title(handle, text, len(text)) != length or not is_project_caption(text.value):
            return None
        if self.process_id is None and not self.is_resolve_process(pid):
            return None
        confirmed = ct.create_unicode_buffer(length + 1)
        if (self.window_title(handle, confirmed, len(confirmed)) != length or confirmed.value != text.value
                or self.foreground() != handle):
            return None
        self.process_id = pid
        return ProjectWindow(handle, pid, text.value)


class AssignedKeys:
    """Pair each Windows shortcut with its physical button, independent of bank changes."""

    def __init__(self, window, current_project):
        self.window = window
        self.current_project = current_project
        self.project = self.target = None
        self.held = {}
        self.pending_up = []

    def press(self, source, modifiers, key):
        order = (*modifiers, key)
        if source in self.held:
            return self.held[source] == order
        # Two Ctrl shortcuts may share Ctrl. Never silently turn C into Ctrl+C.
        if self.pending_up or any(keys[:-1] != order[:-1] for keys in self.held.values()):
            return False
        project = self.current_project()
        owned = {vk for keys in self.held.values() for vk in keys}
        target = self.window.shortcut_target(project, key, owned)
        if not target:
            return False
        if self.held and (project, target) != (self.project, self.target):
            self.clear()
            return False
        downs = [vk for vk in order if vk not in owned]
        if downs:
            sent = self.window.shortcut_events(downs, (), project, target)
            if sent != len(downs):
                self.pending_up.extend(reversed(downs[:sent]))
                self.flush()
                return False
        self.project, self.target = project, target
        self.held[source] = order
        return True

    def release(self, source):
        order = self.held.pop(source, ())
        for vk in reversed(order):
            if not any(vk in keys for keys in self.held.values()):
                self.pending_up.append(vk)
        self.flush()

    def flush(self):
        if self.pending_up:
            sent = self.window.shortcut_events((), self.pending_up)
            del self.pending_up[:sent]
        if not self.held:
            self.project = self.target = None

    def release_missing(self, panel, buttons):
        for source in tuple(self.held):
            if source[0] == panel and not buttons & (1 << source[1]):
                self.release(source)

    def clear(self):
        for source in reversed(tuple(self.held)):
            self.release(source)
        self.flush()

    def poll(self, project):
        if not self.held and not self.pending_up:
            return
        if self.held and (project != self.project or self.window.playback_target(project) != self.target):
            self.clear()
        else:
            self.flush()


class PlaybackKeys:
    """Keep Mf key edges paired with one verified Resolve control, even on focus loss."""

    HOLD_DELAY = 0.35
    REPEAT_INTERVAL = 0.10

    def __init__(self, window, current_project):
        self.window = window
        self.current_project = current_project
        self.project = self.target = None
        self.held = {}
        self.pending_up = set()
        self.repeat_key = None
        self.repeat_at = 0.0

    def press(self, key):
        if key in self.held:
            return True
        project = self.current_project()
        if self.pending_up or (self.held and project != self.project):
            return False
        receipt = self.window.playback_down(project, key, self.target)
        if not receipt:
            return False
        self.project = project
        self.target, self.held[key] = receipt
        # A tap steps once. A held direction after K needs a keyboard repeat
        # to start slow play in Edit, and recurring repeats on Color.
        self.repeat_key = None
        if key in (ord("J"), ord("L")) and ord("K") in self.held and len(self.held) == 2:
            self.repeat_key = key
            self.repeat_at = time.monotonic() + self.HOLD_DELAY
        return True

    def repeat(self, now):
        key = self.repeat_key
        if key is None or now < self.repeat_at:
            return
        # No catch-up bursts or target changes. Only repeat a verified K+direction.
        if (self.pending_up or self.window() != self.project or self.window.playback_target(self.project) != self.target
                or any(self.window.key_state(vk) & 0x8000 for vk in (*PLAYBACK_MODIFIERS, key, ord("K")))
                or self.window.foreground() != self.project.handle
                or not self.window.post_message(self.target, WM_KEYDOWN, key, self.held[key] | (1 << 30))):
            self.clear()
            return
        self.repeat_at = now + self.REPEAT_INTERVAL

    def owns_target(self):
        # A release can be necessary after focus has moved. Never send it to the new window.
        pid = wt.DWORD()
        root = self.project.handle
        thread = self.window.window_process(root, ct.byref(pid))
        return bool(thread and pid.value == self.project.process_id
                    and (self.target == root or self.window.is_child(root, self.target))
                    and self.window.window_process(self.target, ct.byref(pid)) == thread
                    and pid.value == self.project.process_id)

    def release(self, key):
        if key not in self.held:
            return
        self.repeat_key = None
        if self.owns_target() and not self.window.post_message(
                self.target, WM_KEYUP, key, self.held[key] | (3 << 30)):
            self.pending_up.add(key)
            return
        self.pending_up.discard(key)
        del self.held[key]
        if not self.held:
            self.project = self.target = None

    def clear(self):
        for key in reversed(tuple(self.held)):
            self.release(key)

    def poll(self, project):
        if not self.held:
            return
        if project != self.project or self.window.playback_target(project) != self.target:
            self.clear()
        else:
            for key in tuple(self.pending_up):
                self.release(key)


class CaptureOneForeground(ResolveProjectWindow):
    """Find the exact process for a project, modal, or floating tool."""

    def __init__(self):
        super().__init__()
        version = ct.WinDLL("version")
        self.version_size = bind(version, "GetFileVersionInfoSizeW", wt.DWORD, wt.LPCWSTR, ct.POINTER(wt.DWORD))
        self.read_version = bind(version, "GetFileVersionInfoW", wt.BOOL,
                                 wt.LPCWSTR, wt.DWORD, wt.DWORD, ct.c_void_p)
        self.version_value = bind(version, "VerQueryValueW", wt.BOOL,
                                  ct.c_void_p, wt.LPCWSTR, ct.POINTER(ct.c_void_p), ct.POINTER(wt.UINT))
        self.last_window = None
        self.capture_one = None

    def file_version(self, path):
        size = self.version_size(str(path), None)
        if not 0 < size <= 1024 * 1024:
            return None
        data = ct.create_string_buffer(size)
        if not self.read_version(str(path), 0, size, data):
            return None
        info, count = ct.c_void_p(), wt.UINT()
        if not self.version_value(data, "\\", ct.byref(info), ct.byref(count)) or count.value < 16 or not info:
            return None
        signature, _, high, low = ct.cast(info, ct.POINTER(ct.c_uint32 * 4)).contents
        if signature != 0xFEEF04BD:  # VS_FIXEDFILEINFO
            return None
        return high >> 16, high & 0xffff, low >> 16, low & 0xffff

    def identify(self, pid, handle):
        path = self.executable_path(pid)
        if path is None or path.name.casefold() != "captureone.exe":
            return None
        directory = path.parent.name.casefold()
        if directory != "capture one" and not (directory.startswith("capture one ")
                                                  and path.parent.parent.name.casefold() == "capture one"):
            return None
        return CaptureOneWindow(pid, handle, path, self.file_version(path))

    def __call__(self):
        handle = self.foreground()
        pid = wt.DWORD()
        if not handle or not self.window_process(handle, ct.byref(pid)) or not pid.value:
            self.last_window = None
            self.capture_one = None
            return None
        current = (pid.value, handle)
        if current != self.last_window:
            self.capture_one = self.identify(pid.value, handle)
            self.last_window = current
        return self.capture_one if self.foreground() == handle else None

    def is_primary_window(self, target):
        return self.ancestor(target.handle, GA_ROOTOWNER) == target.handle

"""Identify the foreground project of the Resolve process bound to this session."""

import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
from pathlib import PureWindowsPath

from element_hid import bind


PROJECT_PREFIXES = ("DaVinci Resolve Studio - ", "DaVinci Resolve - ")
RESOLVE_IMAGE = ("blackmagic design", "davinci resolve", "resolve.exe")
GA_ROOTOWNER = 3
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass(frozen=True)
class ProjectWindow:
    handle: int
    process_id: int
    title: str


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
        self.process_id = None

    def is_resolve_process(self, process_id):
        process = self.open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
        if not process:
            return False
        try:
            length = wt.DWORD(32768)
            image = ct.create_unicode_buffer(length.value)
            if not self.process_image(process, 0, image, ct.byref(length)):
                return False
            path = PureWindowsPath(image.value)
            return tuple(part.casefold() for part in path.parts[-3:]) == RESOLVE_IMAGE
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

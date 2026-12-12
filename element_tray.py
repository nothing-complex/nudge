"""Windows notification area controls for Nudge."""

import ctypes as ct
from ctypes import wintypes as wt
import gc
import os
from pathlib import Path
from queue import SimpleQueue
import subprocess
import sys
from threading import Event, Thread

from element_assignments import WARP_LABEL
from element_hid import Guid, bind
from element_settings import APP_NAME, SETTING_CHOICES
from element_ofx import LayoutHistory


ICON_PATH = Path(__file__).with_name("Nudge.ico")
WINDOW_CLASS = "PanelBeaterTray"
TRAY_ICON_ID = 1
TRAY_MESSAGE = 0x8001  # WM_APP + 1
WM_CONTEXTMENU = 0x007B
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_NULL = 0
WM_LBUTTONDBLCLK = 0x0203
NIM_ADD, NIM_DELETE, NIM_SETVERSION = 0, 2, 4
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_SHOWTIP = 1, 2, 4, 0x80
MF_GRAYED, MF_CHECKED, MF_POPUP, MF_SEPARATOR = 1, 8, 0x10, 0x800
TPM_RIGHTBUTTON, TPM_RETURNCMD = 2, 0x100
SCREENSAVER, MF_OFFSET, EXIT, SETTINGS, HANDOFF = 1, 2, 3, 4, 5
SPEEDS = {10: 0.1, 11: 0.25, 12: 0.5, 13: 1.0, 14: 2.0}
CURSOR_MODES = dict(enumerate(SETTING_CHOICES["mf_cursor"], 20))

WNDPROC = ct.WINFUNCTYPE(ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WindowClass(ct.Structure):
    _fields_ = [
        ("style", wt.UINT), ("procedure", WNDPROC), ("class_extra", ct.c_int),
        ("window_extra", ct.c_int), ("instance", wt.HINSTANCE), ("icon", wt.HANDLE),
        ("cursor", wt.HANDLE), ("background", wt.HANDLE), ("menu", wt.LPCWSTR), ("name", wt.LPCWSTR),
    ]


class NotifyIcon(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("window", wt.HWND), ("id", wt.UINT), ("flags", wt.UINT),
        ("message", wt.UINT), ("icon", wt.HANDLE), ("tip", ct.c_wchar * 128),
        ("state", wt.DWORD), ("state_mask", wt.DWORD), ("info", ct.c_wchar * 256),
        ("version", wt.UINT), ("info_title", ct.c_wchar * 64), ("info_flags", wt.DWORD),
        ("guid", Guid), ("balloon", wt.HANDLE),
    ]


def show_error(message):
    ct.windll.user32.MessageBoxW(None, str(message), APP_NAME, 0x10)


def installed_tangent_hub():
    for location in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if root := os.environ.get(location):
            executable = Path(root) / "Tangent" / "TangentHub.exe"
            if executable.is_file():
                return executable
    return None


class Tray:
    def __init__(self, preferences, *, stock=False, catalogue_path=None):
        self.preferences = preferences
        self.stock = stock
        self.status = "Starting Nudge"
        self.devices = frozenset()
        self.commands = SimpleQueue()
        self.exiting = Event()
        self.started = Event()
        self.thread = Thread(target=self.run, name=f"{APP_NAME} tray", daemon=True)
        self.window = None
        self.error = None
        self.data = None
        self.settings_window = None
        self.catalogue_path = catalogue_path
        self.fx_history = LayoutHistory.load(catalogue_path) if catalogue_path else LayoutHistory()
        self.saved_layouts = self.fx_history.learned
        self.hub_handoff = None
        self.handoff_error = None
        self.ready = False

    def __enter__(self):
        self.thread.start()
        self.started.wait()
        if self.error is not None:
            self.thread.join()
            raise self.error
        return self

    def __exit__(self, *exc):
        if self.window is not None:
            self.post(self.window, WM_CLOSE, 0, 0)
        self.thread.join()
        self.save_layouts()

    def save_layouts(self):
        # Disk access stays off the panel input path. Never save a grade or a live binding.
        history = self.fx_history
        if self.catalogue_path and self.saved_layouts != history.learned:
            try:
                history.save(self.catalogue_path)
                self.saved_layouts = history.learned
            except OSError as error:
                print(f"Could not cache effect controls: {error}", flush=True)

    def run(self):
        try:
            self.message_loop()
        except Exception as error:
            self.error = OSError(f"Could not start the {APP_NAME} tray. {error}")
        finally:
            self.exiting.set()
            self.started.set()

    def message_loop(self):
        user = ct.WinDLL("user32", use_last_error=True)
        shell = ct.WinDLL("shell32", use_last_error=True)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        self.notify = bind(shell, "Shell_NotifyIconW", wt.BOOL, wt.DWORD, ct.POINTER(NotifyIcon))
        self.default = bind(user, "DefWindowProcW", ct.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        self.destroy = bind(user, "DestroyWindow", wt.BOOL, wt.HWND)
        self.post = bind(user, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        self.quit = bind(user, "PostQuitMessage", None, ct.c_int)
        self.create_menu = bind(user, "CreatePopupMenu", wt.HMENU)
        self.destroy_menu = bind(user, "DestroyMenu", wt.BOOL, wt.HMENU)
        self.append = bind(user, "AppendMenuW", wt.BOOL, wt.HMENU, wt.UINT, ct.c_size_t, wt.LPCWSTR)
        self.track = bind(user, "TrackPopupMenu", wt.UINT, wt.HMENU, wt.UINT, ct.c_int, ct.c_int, ct.c_int,
                          wt.HWND, ct.c_void_p)
        self.foreground = bind(user, "SetForegroundWindow", wt.BOOL, wt.HWND)
        self.cursor = bind(user, "GetCursorPos", wt.BOOL, ct.POINTER(wt.POINT))
        self.recreated = bind(user, "RegisterWindowMessageW", wt.UINT, wt.LPCWSTR)("TaskbarCreated")
        instance = bind(kernel, "GetModuleHandleW", wt.HINSTANCE, wt.LPCWSTR)(None)
        register = bind(user, "RegisterClassW", wt.WORD, ct.POINTER(WindowClass))
        unregister = bind(user, "UnregisterClassW", wt.BOOL, wt.LPCWSTR, wt.HINSTANCE)
        create = bind(user, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                      ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, ct.c_void_p)
        load_image = bind(user, "LoadImageW", wt.HANDLE, wt.HINSTANCE, wt.LPCWSTR, wt.UINT,
                          ct.c_int, ct.c_int, wt.UINT)
        destroy_icon = bind(user, "DestroyIcon", wt.BOOL, wt.HANDLE)
        get_message = bind(user, "GetMessageW", ct.c_int, ct.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
        dispatch = bind(user, "DispatchMessageW", ct.c_ssize_t, ct.POINTER(wt.MSG))
        callback = WNDPROC(self.window_proc)
        window_class = WindowClass(procedure=callback, instance=instance, name=WINDOW_CLASS)
        if not register(ct.byref(window_class)):
            raise ct.WinError(ct.get_last_error())
        icon = None
        try:
            self.window = create(0, WINDOW_CLASS, APP_NAME, 0, 0, 0, 0, 0, None, None, instance, None)
            if not self.window:
                raise ct.WinError(ct.get_last_error())
            icon = load_image(None, str(ICON_PATH), 1, 16, 16, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if not icon:
                raise OSError(f"Could not load {ICON_PATH.name}.")
            self.data = NotifyIcon(ct.sizeof(NotifyIcon), self.window, TRAY_ICON_ID,
                                   NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP,
                                   TRAY_MESSAGE, icon, APP_NAME, version=4)
            if not self.add_icon():
                raise OSError(f"Windows could not add the {APP_NAME} tray icon.")
            self.started.set()
            message = wt.MSG()
            while get_message(ct.byref(message), None, 0, 0) > 0:
                dispatch(ct.byref(message))
        finally:
            if self.window:
                self.close_window(self.window)
            if icon:
                destroy_icon(icon)
            unregister(WINDOW_CLASS, instance)

    def add_icon(self):
        if not self.notify(NIM_ADD, ct.byref(self.data)):
            return False
        if self.notify(NIM_SETVERSION, ct.byref(self.data)):
            return True
        self.notify(NIM_DELETE, ct.byref(self.data))
        return False

    def close_window(self, window):
        if self.settings_window is not None:
            self.settings_window.close()
        if self.data is not None:
            self.notify(NIM_DELETE, ct.byref(self.data))
        self.destroy(window)

    def window_proc(self, window, message, wparam, lparam):
        if message == TRAY_MESSAGE and lparam & 0xffff == WM_CONTEXTMENU:
            self.menu(window)
            return 0
        if message == TRAY_MESSAGE and lparam & 0xffff == WM_LBUTTONDBLCLK and not self.stock:
            self.open_settings()
            return 0
        if self.recreated and message == self.recreated and self.data is not None:
            self.add_icon()
            return 0
        if message == WM_CLOSE:
            self.close_window(window)
            return 0
        if message == WM_DESTROY:
            self.window = None
            self.quit(0)
            return 0
        return self.default(window, message, wparam, lparam)

    def menu(self, window):
        menu = self.create_menu()
        if not menu:
            return
        choice = 0
        try:
            ready = self.ready and self.hub_handoff is None
            self.append(menu, MF_GRAYED, 0, self.status)
            devices = self.devices
            if self.handoff_error:
                self.append(menu, MF_GRAYED, 0, self.handoff_error)
            if ready and "ripple" in devices:
                self.append(menu, MF_GRAYED, 0, "Tangent Ripple connected")
            self.append(menu, MF_SEPARATOR, 0, None)
            if ready and not self.stock:
                settings = self.preferences()
                self.append(menu, 0, SETTINGS, "Settings…")
                self.append(menu, MF_SEPARATOR, 0, None)
                if devices != {"ripple"}:
                    self.append(menu, MF_CHECKED if settings.screensaver else 0, SCREENSAVER, "Screensaver")
                if "ripple" not in devices or "mf" in devices:
                    cursor = self.create_menu()
                    if cursor:
                        names = SETTING_CHOICES["mf_cursor"]
                        for item, mode in CURSOR_MODES.items():
                            self.append(cursor, MF_CHECKED if settings.mf_cursor == mode else 0, item, names[mode])
                        if not self.append(menu, MF_POPUP, cursor, f"Mf cursor ({names[settings.mf_cursor]})"):
                            self.destroy_menu(cursor)
                    self.append(menu, MF_CHECKED if settings.mf_color_offset else 0, MF_OFFSET, "Mf RGB Offset")
                    speeds = self.create_menu()
                    if speeds:
                        for key, speed in SPEEDS.items():
                            self.append(speeds, MF_CHECKED if settings.offset_speed == speed else 0, key, f"{speed:g}×")
                        if not self.append(menu, MF_POPUP, speeds, f"Offset speed ({settings.offset_speed:g}×)"):
                            self.destroy_menu(speeds)
                if devices != {"ripple"}:
                    self.append(menu, MF_SEPARATOR, 0, None)
            if ready and self.settings_window is None and installed_tangent_hub() is not None:
                self.append(menu, 0, HANDOFF, WARP_LABEL)
            self.append(menu, 0, EXIT, f"Exit {APP_NAME}")
            position = wt.POINT()
            if self.cursor(ct.byref(position)):
                self.foreground(window)
                choice = self.track(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, position.x, position.y, 0, window, None)
                self.post(window, WM_NULL, 0, 0)
        finally:
            self.destroy_menu(menu)
        if choice == EXIT:
            self.exiting.set()
        elif choice == HANDOFF:
            self.request_hub_handoff()
        elif choice == SETTINGS:
            self.open_settings()
        elif choice == SCREENSAVER:
            self.commands.put(("screensaver", not settings.screensaver))
        elif choice == MF_OFFSET:
            self.commands.put(("mf_color_offset", not settings.mf_color_offset))
        elif choice in SPEEDS:
            self.commands.put(("offset_speed", SPEEDS[choice]))
        elif choice in CURSOR_MODES:
            self.commands.put(("mf_cursor", CURSOR_MODES[choice]))

    def request_hub_handoff(self):
        if not self.ready or self.hub_handoff is not None or self.exiting.is_set() or self.settings_window is not None:
            return False
        hub = installed_tangent_hub()
        if hub is None:
            self.handoff_error = "Tangent Hub was not found"
            return False
        self.handoff_error = None
        self.hub_handoff = hub
        return True

    def open_settings(self):
        if not self.ready or self.hub_handoff is not None:
            return
        self.save_layouts()
        if self.settings_window is not None:
            self.settings_window.lift()
            return
        try:
            from element_preferences_window import PreferencesWindow
            self.settings_window = PreferencesWindow(
                self.preferences(), lambda changes, completed: self.commands.put(("preferences", (changes, completed))),
                APP_NAME, ICON_PATH, self.exiting, devices=lambda: self.devices, warp_shortcuts=True,
                live_calibration=not self.stock,
                fx_history=lambda: self.fx_history,
                preview=lambda options, replay: self.commands.put(("brand_preview", (options, replay))),
            )
            self.settings_window.root.mainloop()
        except Exception as error:
            show_error(f"Could not open settings. {error}")
        finally:
            self.settings_window = None
            self.save_layouts()
            # Collect cycles from destroyed widgets here, on Tk's owning thread,
            # before panel work on another thread triggers a collection.
            gc.collect()
            try:
                from element_preferences_window import leave_sharp_text
                leave_sharp_text()
            except ImportError:
                pass


if __name__ == "__main__":
    try:
        script = Path(__file__).with_name("element_resolve.py")
        subprocess.Popen([sys.executable, "-B", "-u", str(script), "--tray", *sys.argv[1:]],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError as error:
        show_error(error)
        sys.exit(1)

"""Own one Linux bridge and open Settings on its main thread on demand."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
from queue import SimpleQueue
import socket
import struct
from threading import Event

from element_ofx import LayoutHistory
from element_settings import load_preferences, settings_path

PAGES = ("Grading", "Edit", "Assignments", "Displays")


def address():
    digest = sha256(os.fsencode(settings_path().resolve())).hexdigest()[:20]
    return f"\0nudge-settings-{os.getuid()}-{digest}"


def same_user(sock):
    credentials = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    return struct.unpack("3i", credentials)[1] == os.getuid()


def open_running():
    # The only IPC operation is to open Settings. No paths, JSON, or host commands.
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(1)
        try:
            sock.connect(address())
        except (FileNotFoundError, ConnectionRefusedError):
            return False
        return same_user(sock) and sock.recv(1) == b"1"


class LinuxSession:
    hub_handoff = settings_window = None
    devices = frozenset()
    status = "Starting Nudge"

    def __init__(self):
        self.commands = SimpleQueue()
        self.preferences = lambda: load_preferences(settings_path())
        self.exiting = Event()
        self.open_settings = Event()
        self.catalogue = settings_path().with_name("ofx-layouts.json")
        self.fx_history = LayoutHistory.load(self.catalogue)
        self.saved_layouts = self.fx_history.learned

    def save_layouts(self):
        history = self.fx_history
        if self.saved_layouts != history.learned:
            try:
                history.save(self.catalogue)
                self.saved_layouts = history.learned
            except OSError as error:
                print(f"Could not cache effect controls: {error}", flush=True)

    def requested(self):
        if self.open_settings.is_set():
            self.open_settings.clear()
            return True
        try:
            client, _ = self.server.accept()
        except BlockingIOError:
            return False
        with client:
            if not same_user(client):
                return False
            try:
                client.sendall(b"1")
            except BrokenPipeError:
                return False
        return True

    def show(self, tray):
        from element_preferences_window import PreferencesWindow
        window = PreferencesWindow(
            self.preferences(), lambda changes, done: self.commands.put(("preferences", (changes, done))),
            "Nudge", Path(__file__).parent / "docs/nudge-logo.png", self.exiting,
            pages=PAGES, devices=lambda: self.devices, live_calibration=True,
            preview=lambda options, replay: self.commands.put(("brand_preview", (options, replay))),
            fx_history=lambda: self.fx_history)
        self.settings_window = window

        def check():
            tray.present(window.root)
            if tray.context.is_set():
                tray.popup(window.root)
            if self.requested():
                window.root.deiconify()
                window.root.lift()
            if not window.closed:
                window.root.after(100, check)
        try:
            check()
            window.root.mainloop()
        finally:
            self.settings_window = None

    def run(self, args, bridge, **options):
        from element_resolve import stop_condition
        deadline = stop_condition(args)
        with socket.socket(socket.AF_UNIX) as self.server, ThreadPoolExecutor(max_workers=1) as pool:
            self.server.bind(address())
            self.server.listen(2)
            self.server.setblocking(False)
            future = pool.submit(bridge, args, None, tray=self,
                                 should_stop=lambda: self.exiting.is_set() or deadline(), **options)
            future.add_done_callback(lambda _: self.exiting.set())
            from element_linux_tray import LinuxTray
            import gc
            import time
            tray = LinuxTray(self)
            try:
                if not future.done() and not getattr(args, "no_tray", False):
                    tray.start()
                fallback_at = time.monotonic() + 1.2
                while not self.exiting.wait(.08):
                    self.save_layouts()
                    present = tray.present()
                    if self.requested():
                        self.show(tray)
                    elif tray.context.is_set():
                        tray.popup()
                    elif (getattr(args, "desktop", False) and not present
                          and time.monotonic() >= fallback_at):
                        tray.fallback(self.requested)
                    else:
                        continue
                    # Release cyclic widget references here on the Tk thread.
                    gc.collect()
            finally:
                self.exiting.set()
                tray.close()
                self.save_layouts()
            return future.result()

"""Linux launcher for Nudge's Resolve Color and Edit controls."""

import argparse
from contextlib import ExitStack, contextmanager
from functools import partial
import json
import os
from pathlib import Path
import platform
import sys
import time


def doctor(*, resolve_script=False):
    from importlib.util import find_spec
    from element_linux_focus import desktop_backend, resolve_executable
    from element_linux_hid import interfaces, report_lengths, SYS_HIDRAW
    from element_hid import ELEMENT_GEOMETRY

    print(f"Nudge for Linux | {platform.freedesktop_os_release().get('PRETTY_NAME', 'Linux')} | "
          f"{platform.machine()} | Python {platform.python_version()}")
    backend = desktop_backend(os.environ)
    print(f"Desktop focus: {backend or 'unavailable'}")
    packages = {"x11": ("Xlib", "jeepney"), "kwin": ("dbus_next",)}
    for package in packages.get(backend, ()):
        print(f"  {package}: {'found' if find_spec(package) else 'missing (see Linux setup)'}")
    from shutil import which
    from subprocess import run, TimeoutExpired
    try:
        languages = run(["tesseract", "--list-langs"], capture_output=True, timeout=3).stdout.splitlines() if which("tesseract") else []
    except (OSError, TimeoutExpired):
        languages = []
    print("Inspector labels: " + ("English OCR found" if b"eng" in languages else "install Tesseract English data"))
    executable = resolve_executable()
    api = Path(os.environ.get("RESOLVE_SCRIPT_API", "/opt/resolve/Developer/Scripting"))
    library = Path(os.environ.get("RESOLVE_SCRIPT_LIB", "/opt/resolve/libs/Fusion/fusionscript.so"))
    for label, path in (("Resolve", executable), ("Scripting module", api / "Modules/DaVinciResolveScript.py"),
                        ("Scripting library", library)):
        print(f"{label}: {path} ({'found' if path.is_file() else 'missing'})")
    devices = interfaces()
    for module in (*ELEMENT_GEOMETRY, "ripple"):
        label = "Tangent Ripple" if module == "ripple" else f"Element-{module.capitalize()}"
        matches = [path for name, path in devices if name == module]
        if len(matches) != 1:
            print(f"{label}: {'absent' if not matches else 'ambiguous'}")
            continue
        path, = matches
        try:
            sizes = report_lengths((SYS_HIDRAW / path.name / "device/report_descriptor").read_bytes())
            descriptor = f"input/output payloads {sizes[0]}/{sizes[1]} bytes"
        except (OSError, ValueError) as error:
            descriptor = f"descriptor unavailable ({error})"
        mode = os.R_OK if module == "ripple" else os.R_OK | os.W_OK
        allowed = "read allowed" if module == "ripple" else "read/write allowed"
        access = allowed if os.access(path, mode) else "check USB permissions"
        print(f"{label}: {path}, {access}, {descriptor}")
    if resolve_script:
        from element_edit import API_ERRORS, script_application
        try:
            resolve = script_application()
            page = resolve.GetCurrentPage() if resolve else None
        except API_ERRORS:
            page = None
        print(f"Resolve Local scripting: {'connected; page ' + page if isinstance(page, str) else 'not connected'}")
    return 0


def monitor(name, seconds):
    from element_linux_hid import open_panel, read_panel_input

    fd = open_panel(name, writable=False)
    try:
        deadline = time.monotonic() + seconds
        label = "Tangent Ripple" if name == "ripple" else f"Element-{name.capitalize()}"
        print(f"Move a control on {label}. Listening for {seconds:g} seconds.", flush=True)
        while time.monotonic() < deadline:
            report = read_panel_input(fd, name, deadline)
            if report is not None:
                print(json.dumps(report), flush=True)
    finally:
        os.close(fd)
    return 0


def identify(name):
    from element_linux_hid import LinuxPanel
    from tangent_native import open_listener
    # Reserve the same port as a live session so a running Nudge/Hub wins.
    with open_listener(), LinuxPanel(name, ripple=False) as panel:
        rows = range(panel.geometry.displays)
        try:
            for display in rows:
                panel.write_line(display, 0, f"Nudge | Element-{name.capitalize()}")
                panel.write_line(display, 1, f"Display {display + 1} of {panel.geometry.displays}")
            print("Panel identification is on screen for four seconds.", flush=True)
            time.sleep(4)
        finally:
            for display in rows:
                for row in (0, 1):
                    panel.write_line(display, row, "")
    return 0


@contextmanager
def settings_owner():
    import fcntl
    from element_settings import settings_path
    path = settings_path().with_name("session.lock")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise OSError("Close the running Linux Nudge or Settings session first") from error
        yield


def settings():
    from element_linux_session import PAGES, open_running
    from element_ofx import LayoutHistory
    if open_running():
        return 0
    from element_hid import trackball_device
    from element_linux_hid import interfaces
    from threading import Event
    try:
        from tkinter import TclError
        from element_preferences_window import PreferencesWindow
    except ImportError as error:
        raise OSError("Install the Tk package matching your Python to open Settings") from error
    from element_settings import apply_changes, load_preferences, save_preferences, settings_path

    path = settings_path()
    def devices():
        present = {name for name, _ in interfaces()}
        if trackball_device(present) == "tk":
            present.discard("ripple")
        return frozenset(present)

    def save(changes, complete):
        updated = apply_changes(load_preferences(path), changes)
        try:
            save_preferences(path, updated)
        except OSError:
            complete(updated, False)
        else:
            complete(updated, True)

    try:
        with settings_owner():
            history = LayoutHistory.load(path.with_name("ofx-layouts.json"))
            window = PreferencesWindow(load_preferences(path), save, "Nudge",
                                       Path(__file__).parent / "docs/nudge-logo.png", Event(),
                                       pages=PAGES, devices=devices, fx_history=lambda: history)
            window.root.mainloop()
    except TclError as error:
        raise OSError(f"Cannot open the Settings window: {error}") from error
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if sys.platform != "linux" or platform.machine() != "x86_64" or sys.version_info < (3, 12):
        parser.exit(1, "Nudge requires x86-64 Linux with Python 3.12 or newer.\n")
    sub = parser.add_subparsers(dest="command", required=True)
    diagnostic = sub.add_parser("doctor", help="Report the desktop, Resolve paths and visible panels")
    diagnostic.add_argument("--resolve-script", action="store_true", help="Also test the Local scripting connection")
    sub.add_parser("settings", help="Open live Settings or configure the next session")
    capture = sub.add_parser("monitor", help="Read one panel without sending anything to Resolve or the OLEDs")
    capture.add_argument("panel", choices=("bt", "mf", "tk", "kb", "ripple"))
    capture.add_argument("--seconds", type=int, choices=range(1, 61), metavar="1-60", default=10)
    oled = sub.add_parser("identify", help="Label the selected panel's displays for four seconds")
    oled.add_argument("panel", choices=("bt", "mf", "tk", "kb"))
    focus = sub.add_parser("focus", help="Watch foreground verification without opening the panels")
    focus.add_argument("--seconds", type=int, choices=range(1, 61), metavar="1-60", default=15)
    run = sub.add_parser("run", help="Connect the panels to foreground Resolve Studio")
    run.add_argument("--desktop", action="store_true", help="Show a small menu window if the desktop has no tray")
    run.add_argument("--no-tray", action="store_true", help="Use the terminal without a tray icon")
    run.add_argument("--trace", action="store_true", help="Print panel activity to this terminal")
    run.add_argument("--ripple", action=argparse.BooleanOptionalAction, default=None,
                     help="Choose Ripple or Tk explicitly. The default detects both and gives Tk priority.")
    run.add_argument("--mf-color-offset", action=argparse.BooleanOptionalAction, default=None)
    route = run.add_mutually_exclusive_group()
    route.add_argument("--script-edit", action="store_true",
                       help="Use Studio Local scripting for Edit without starting a panel listener")
    route.add_argument("--remote-panel", action="store_true",
                       help="Use the default Local scripting and Remote Panel routes")
    route.add_argument("--native-tangent", action="store_true",
                       help="Use the legacy bridge only on a Resolve host that registers a Tangent connection")
    run.add_argument("--remote-port", type=int, default=None,
                     help="Local port for the default Remote Panel route. Defaults to 20323.")
    run.set_defaults(stock_layout=False, offset_speed=None, seconds=None, stop_file=None, window_title=None,
                     follow_project=True)
    args = parser.parse_args(argv)
    if args.command == "run" and args.remote_port is not None and (
        args.script_edit or args.native_tangent or not 1024 <= args.remote_port <= 65535
    ):
        parser.error("--remote-port requires the Remote Panel route and a port from 1024 through 65535")
    try:
        if args.command == "doctor":
            return doctor(resolve_script=args.resolve_script)
        if args.command == "monitor":
            return monitor(args.panel, args.seconds)
        if args.command == "identify":
            return identify(args.panel)
        if args.command == "settings":
            return settings()

        from element_linux_focus import desktop_backend, project_window
        with ExitStack() as stack:
            if args.command == "run":
                if args.desktop:
                    from element_linux_session import open_running
                    if open_running():
                        return 0
                stack.enter_context(settings_owner())
            project = project_window()
            stack.callback(project.close)
            if args.command == "focus":
                print("Bring your Resolve project forward, then switch away. Ctrl+C exits.", flush=True)
                deadline = time.monotonic() + args.seconds
                last = object()
                while time.monotonic() < deadline:
                    current = project()
                    if current != last:
                        print(current.title if current else "Paused", flush=True)
                        last = current
                    time.sleep(0.1)
                return 0

            from element_linux_hid import LinuxPanel
            from element_workers import PanelWorkers
            from element_resolve import run_bridge
            edit_window = project
            if desktop_backend(os.environ) == "x11":
                # The Edit worker gets its own X connection.
                edit_window = project_window()
                stack.callback(edit_window.close)
            print("Nudge for Linux. Exit Nudge or Ctrl+C releases the panels.", flush=True)
            if args.ripple:
                print("Tangent Ripple is selected for the Tk controls.", flush=True)
            if args.native_tangent:
                print("Legacy mode. Waiting for Resolve to register a Tangent connection.", flush=True)
            panel_factory = partial(LinuxPanel, ripple=args.ripple)
            from element_linux_remote import PORT
            from element_linux_session import LinuxSession
            return LinuxSession().run(args, run_bridge, workers_factory=partial(PanelWorkers, open_panel=panel_factory),
                              linux_windows=(project, edit_window), script_edit=args.script_edit,
                              remote_port=None if args.script_edit or args.native_tangent else args.remote_port or PORT)
    except (OSError, ValueError) as error:
        if getattr(args, "desktop", False):
            try:
                from tkinter import messagebox
                messagebox.showerror("Nudge", str(error))
            except Exception:
                # The desktop itself may be unavailable.
                pass
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

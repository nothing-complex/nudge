"""Panel Beater runs a full Tangent Element set through Resolve's native panel profile."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
from pathlib import Path
from queue import Empty
import socket
import subprocess
import sys
import time

from element_focus import ResolveProjectWindow
from element_idle import STARTUP_FRAME_INTERVAL, PanelScreens
from element_layout import DEFAULT_OFFSET_SPEED, ElementLayout, plain
from element_settings import load_screensaver, save_screensaver, settings_path
from element_workers import PanelWorkers
from mf_offset import foreground_title, log, parse_speed
from tangent_native import NativeTangent, open_listener


INPUT_LIFETIME = 2.0
READBACK_INTERVAL = 0.18
PROJECT_SETTLE = 0.2
DEFAULT_READER = (Path(__file__).resolve().parent / "offset_feedback" / "bin" / "Release"
                  / "net9.0-windows" / "ResolveOffsetFeedback.exe")


def read_control_values(reader, title, fields):
    try:
        result = subprocess.run(
            [reader, "--window-title", title, "--controls", "--fields", ",".join(fields)],
            capture_output=True, text=True, timeout=1.25,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
        if result.returncode:
            return {}
        payload = json.loads(result.stdout, parse_float=Decimal, parse_int=Decimal)
        return {field: payload[field] for field in fields if field in payload
                and isinstance(payload[field], Decimal) and payload[field].is_finite()}
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
        return {}


def serve(connection, workers, screens, reader, title, offset_speed, stock, trace, stopping,
          toggle_screensaver=None, *, follow_project=False, mf_color_offset=False):
    def on_display(*args):
        layout.on_display(*args)
        if trace:
            name, display, row, payload = args
            log(f"OLED {name} {display}/{row}: {plain(payload).rstrip()}")

    module_sessions = workers.sessions()
    host = NativeTangent(connection, connected=module_sessions, on_display=on_display, log=log)
    layout = ElementLayout(host, screens.display, offset_speed, stock, log,
                           toggle_screensaver=toggle_screensaver, mf_color_offset=mf_color_offset)
    layout.buttons.update({name: mask for name, mask in screens.buttons.items() if name in module_sessions})
    for name in workers.panel_names:
        if name not in module_sessions:
            layout.module_connection_changed(name, False, time.monotonic())
    ready = False
    resolve_project = ResolveProjectWindow() if follow_project else None
    focus_since = 0.0
    project_since = 0.0
    observed_project = active_project = None
    readback_title = title

    def sync_modules(now):
        current_sessions = workers.sessions()
        for name in workers.panel_names:
            previous = module_sessions.get(name)
            current = current_sessions.get(name)
            if previous == current:
                continue
            if previous is not None:
                screens.buttons.pop(name, None)
                layout.module_connection_changed(name, False, now)
                host.set_connected(name, False)
            if current is not None:
                host.set_connected(name, True)
                layout.module_connection_changed(name, True, now)
        module_sessions.clear()
        module_sessions.update(current_sessions)

    def update_session(now):
        nonlocal ready, focus_since, project_since, observed_project, active_project, readback_title
        sync_modules(now)
        if host.ready and not ready:
            screens.connected(now)
        ready = host.ready
        if resolve_project is None:
            active = ready and foreground_title() == title
        else:
            project = resolve_project() if ready else None
            if project != observed_project:
                observed_project = project
                project_since = now
            active = project is not None and now - project_since >= PROJECT_SETTLE
            if active and project != active_project:
                if active_project is not None and not stock:
                    host.rows.clear()
                    layout.reset_project()
                active_project = project
                readback_title = project.title
                log(f"Following Resolve project: {readback_title}")
        if active and not layout.active:
            focus_since = time.monotonic()
            screens.focused(now)
        layout.set_active(active, now)
        layout.advance(now)
        screens.advance(now)
        return active

    next_readback = 0.0
    sample = None
    sample_epoch = sample_time = None
    with ThreadPoolExecutor(max_workers=1) as sampler:
        try:
            while not stopping() and not workers.stop.is_set() and host.poll():
                now = time.monotonic()
                active = update_session(now)
                if sample is not None and sample.done():
                    if active and sample_epoch == layout.feedback_epoch:
                        values = sample.result()
                        layout.readouts.update(values, sample_time)
                        if trace and values:
                            log("VALUES " + " ".join(f"{field}={value:f}" for field, value in values.items()))
                    sample = None
                if reader and active and sample is None and now >= next_readback:
                    fields = layout.readouts.pending(now)
                    if fields:
                        sample_epoch, sample_time = layout.feedback_epoch, now
                        sample = sampler.submit(read_control_values, reader, readback_title, fields)
                        next_readback = now + READBACK_INTERVAL
                try:
                    timestamp, name, report = workers.input.get(timeout=0.01)
                except Empty:
                    continue
                if not host.poll():
                    break
                now = time.monotonic()
                update_session(now)
                if not workers.report_is_current(timestamp, name, module_sessions):
                    continue
                timely = now - timestamp <= INPUT_LIFETIME
                fresh = timely and (not layout.active or timestamp >= focus_since)
                screens.report(name, report, now, timely)
                if trace and (any(report["deltas"]) or report["buttons"] != layout.buttons.get(name, 0)):
                    state = "paused" if not layout.active else "active" if fresh else "stale"
                    log(f"INPUT {name} {report['buttons']:#x} {report['deltas']} {state}")
                layout.input(name, report, now, fresh)
        finally:
            if host.ready:
                try:
                    layout.set_active(False, time.monotonic())
                except OSError:
                    pass
            workers.drain()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    project = parser.add_mutually_exclusive_group(required=True)
    project.add_argument("--window-title", help="Exact title of the foreground Resolve project")
    project.add_argument("--follow-project", action="store_true", help="Follow projects in the foreground Resolve window")
    parser.add_argument("--reader", type=Path, help="Override the default Release build of ResolveOffsetFeedback.exe")
    parser.add_argument("--offset-speed", type=parse_speed, default=DEFAULT_OFFSET_SPEED)
    parser.add_argument("--mf-color-offset", action="store_true", help="Enable experimental Mf ball color offset")
    parser.add_argument("--stock-layout", action="store_true", help="Pass through the native controls and OLEDs")
    parser.add_argument("--trace", action="store_true", help="Print OLED activity, raw motion and verified values")
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--seconds", type=float, help="Exit after this many seconds")
    args = parser.parse_args(argv)
    if args.mf_color_offset and args.stock_layout:
        parser.error("--mf-color-offset requires the Panel Beater layout")
    if sys.platform != "win32":
        parser.error("Panel Beater requires Windows HID")
    if args.seconds is not None and not 0 < args.seconds <= 3600:
        parser.error("--seconds must be greater than zero and at most 3600")
    reader_path = None if args.stock_layout else args.reader or DEFAULT_READER
    if reader_path and not reader_path.is_file():
        parser.error("Build the Offset feedback helper in Release or supply its executable with --reader")
    if args.stop_file and args.stop_file.exists():
        parser.error("Remove the existing stop marker before starting")
    deadline = None if args.seconds is None else time.monotonic() + args.seconds
    reader = str(reader_path.resolve()) if reader_path else None
    preference = settings_path() if not args.stock_layout else None

    def stopping():
        return ((deadline is not None and time.monotonic() >= deadline)
                or (args.stop_file is not None and args.stop_file.exists()))

    try:
        with open_listener() as listener, PanelWorkers(log=log) as workers:
            if not args.stock_layout:
                listener.settimeout(STARTUP_FRAME_INTERVAL)
            screens = PanelScreens(workers.display, workers.panel_names,
                                   enabled=preference is not None and load_screensaver(preference),
                                   trace=log if args.trace else None)

            def toggle_screensaver(now):
                enabled = not screens.enabled
                screens.set_enabled(enabled, now)
                message = "Screensaver on" if enabled else "Screensaver off"
                try:
                    save_screensaver(preference, enabled)
                except OSError as error:
                    log(f"{message} for this session. Could not save the setting. {error}")
                    return f"{message} (this session)"
                log(message)
                return message

            screens.waiting(time.monotonic(), play_intro=True)
            log("LISTEN 127.0.0.1:64246. Waiting for Resolve.")
            while not stopping() and not workers.stop.is_set():
                workers.drain(screens, lifetime=INPUT_LIFETIME)
                screens.advance(time.monotonic())
                try:
                    connection, _ = listener.accept()
                except socket.timeout:
                    continue
                with connection:
                    try:
                        serve(connection, workers, screens, reader, args.window_title, float(args.offset_speed),
                              args.stock_layout, args.trace, stopping,
                              toggle_screensaver if preference is not None else None,
                              follow_project=args.follow_project, mf_color_offset=args.mf_color_offset)
                    except (OSError, ValueError) as error:
                        log(f"Resolve session ended: {error}")
                screens.waiting(time.monotonic())
    except OSError as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

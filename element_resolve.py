"""Route a Tangent Element set to the foreground Resolve or Capture One editor."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from dataclasses import dataclass, replace
from decimal import Decimal
import errno
from functools import partial
import json
import math
import os
from pathlib import Path
from queue import Empty, Full, Queue
import socket
import subprocess
import sys
from threading import Thread
import time

from element_assignments import OFX_GROUP, OFX_KNOBS, TRACKER_ACTIONS, warp_button_masks
from element_ofx import AutoLoad, FxSession, leaves_bank, parse_snapshot, status_text
from element_palettes import HDR_BUTTON, HDR_PAGE, PRIMARIES_BUTTON, PaletteWatch, palette_tool, parse_palettes
from element_display import DISPLAY_INTERVALS_MS, ElementPanel
from element_spread import spread
import element_spread_grid
from element_glyphs import CUSTOM_GLYPHS_WORK
from element_edit import JOG_LIFETIME, JUMP_LIFETIME, REFRAME_LIFETIME, EditSession, ResolveEditor
from element_focus import AssignedKeys, PlaybackKeys, ProjectWindow, ResolveProjectWindow
from element_idle import PanelScreens
from element_layout import DEFAULT_OFFSET_SPEED, ElementLayout, plain
from element_settings import (APP_NAME, apply_changes, load_preferences, save_preferences, settings_path,
                              trackball_preferences, value_hold)
from element_workers import PanelWorkers
from mf_offset import foreground_title, log, parse_speed
from tangent_native import NativeTangent, open_listener


INPUT_LIFETIME = 2.0
WARP_BUTTON_LIFETIME = 0.25
READBACK_INTERVAL = 0.18
# The running helper skips process start-up, so samples can follow each other closely.
WORKER_READBACK_INTERVAL = 0.06
READ_TIMEOUT = 1.25
PROJECT_SETTLE = 0.2
LINUX_PAGE_LIFETIME = 0.75
HDR_LIFETIME = 0.5
GRADE_KNOB_LIFETIME = 0.65
FX_FIELD = "ofx_strength"
FX_ARM = "ofx-arm"
FX_REFRESH = "ofx-refresh"  # recheck an open bank without changing pages or opening any UI
FX_TRANSIENT = ("automation_unavailable", "busy", "hdr_expired", "timeout",
                "fx_target_changed", "wrong_foreground_window")
FX_AUTO = "ofx-auto"  # look at the inspector without opening it (Load effects automatically)
PALETTE_LOOK = "palette-look"  # which palettes are lit under Resolve's viewer (Follow palettes)
# A knob turn that needs the other palette opens it (one helper click) and tries once more.
PALETTE_FOR = {"Open HDR": "hdr-wheels", "Open Prim": "primaries"}
FX_PARAM = "ofx_param"
FX_SWITCH = FX_PARAM + ":bt:"
HDR_BATCH_TIME = 0.025
RGB_BATCH_TIME = 0.008
HDR_STEP = 0.001
# The helper drags at most 96 pixels per write (one pixel per knob step). A faster turn is sent in
# pieces instead of losing the rest; OFX rows drag 1.25 pixels per step.
MAX_WRITE_STEPS = 96
# Black Offset and RGB LGG hold one drag per knob gesture (Windows running helper) and let go when the
# knob has rested this long.
HOLD_IDLE = 0.3
HOLD_FIELDS = frozenset({"hdr_black_offset", *(f"{wheel}_{channel}" for wheel in ("lift", "gamma", "gain")
                                               for channel in "rgb")})
HOLD_REASONS = {"mouse_moved": "Mouse moved", "wrong_foreground_window": "Turn again", "hdr_editing": "Close edit",
                "open_primaries": "Open Prim", "hdr_unavailable": "Open HDR", "hdr_expired": "Turn again",
                "hdr_read_only": "Read only"}
MAX_FX_WRITE_STEPS = 76
HDR_OPEN_LIFETIME = 0.9
DEFAULT_READER = (Path(__file__).resolve().parent / "offset_feedback" / "bin" / "Release"
                  / "net10.0-windows" / "ResolveOffsetFeedback.exe")


OWN_MOVE_SLACK_MS = 60
PREVIEW_MEMORY = 2.0


class WritePreview:
    """Predict a knob-written value while the helper is still writing it.

    Keeps the last value the helper read for each field and how far one knob step moved it, so the
    Kb can show the value the moment the knob turns. The helper's own reading always wins.
    """

    def __init__(self):
        self.known = {}  # field: (epoch, value, per_step, read at)
        self.unsent = {}  # field: steps queued but not yet written
        self.in_flight = {}  # field: steps being written

    def guess(self, field, queued, epoch):
        self.unsent[field] = queued
        known = self.known.get(field)
        # An old reading may belong to another node or clip: wait for the helper instead.
        if known is None or known[0] != epoch or time.monotonic() - known[3] > PREVIEW_MEMORY:
            return None
        _, value, per_step, _ = known
        ahead = queued + self.in_flight.get(field, 0)
        try:
            return (value + Decimal(str(ahead * per_step))).quantize(value)
        except (ArithmeticError, ValueError):
            return None

    def sent(self, field, movement, remaining=0):
        self.in_flight[field] = movement or 0
        self.unsent[field] = remaining or 0

    def confirmed(self, field, movement, value, epoch):
        """Learn from a finished write and return the value to show (the reading plus steps still queued)."""
        self.in_flight.pop(field, None)
        if not isinstance(value, Decimal) or not value.is_finite():
            return value
        known = self.known.get(field)
        per_step = HDR_STEP if known is None else known[2]
        if known is not None and known[0] == epoch and movement:
            observed = float(value - known[1]) / movement
            if 0.2 * HDR_STEP <= observed <= 5 * HDR_STEP:
                per_step = 0.7 * per_step + 0.3 * abs(observed)
        self.known[field] = (epoch, value, per_step, time.monotonic())
        queued = self.unsent.get(field, 0)
        if not queued:
            return value
        try:
            return (value + Decimal(str(queued * per_step))).quantize(value)
        except (ArithmeticError, ValueError):
            return value


def read_control_values(reader, title, fields, worker=None):
    if worker is not None:
        return worker.read(title, fields)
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


@dataclass(frozen=True)
class HdrAdjustment:
    project: ProjectWindow
    epoch: int
    index: int
    movement: float | None
    started: float
    field: str = "hdr_black_offset"
    queued_at: float | None = None

    @property
    def deadline(self):
        return self.started + (HDR_LIFETIME if self.field == "hdr_black_offset" else GRADE_KNOB_LIFETIME)


@dataclass(frozen=True)
class HoldRelease:
    """Let go of a held Black Offset or RGB drag; shows the settled value on the knob that held it."""
    project: ProjectWindow
    epoch: int
    index: int
    field: str


@dataclass(frozen=True)
class HdrOpen:
    project: ProjectWindow
    epoch: int
    started: float
    action: str = "hdr-wheels"

    @property
    def deadline(self):
        return self.started + (1.85 if self.action.startswith('linux-expand:') else HDR_OPEN_LIFETIME)


class RgbWorker:
    """Keep the Windows helper warm across RGB turns or OLED readouts within a panel session."""

    def __init__(self, reader):
        self.reader = reader
        self.process = None
        self.responses = None
        self.holding = False

    def start(self):
        if self.process is not None and self.process.poll() is None:
            return
        if self.process is not None:
            self.close()
        process = subprocess.Popen([self.reader, "--rgb-worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
        responses = Queue(maxsize=1)
        self.process, self.responses = process, responses

        def read():
            try:
                with process.stdout:
                    for line in process.stdout:
                        responses.put_nowait(line)
            except (OSError, Full):
                pass
            finally:
                try:
                    responses.put_nowait(None)
                except Full:
                    pass

        Thread(target=read, daemon=True).start()

    def close(self):
        stuck = self.holding
        if stuck and self.process is not None:
            _, reason = self.release()  # let the helper put the cursor back if it still answers
            stuck = reason == "automation_unavailable"
        self.holding = False
        if self.process is not None:
            process, self.process = self.process, None
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdin.close()
        if stuck:
            # The helper went away mid-gesture: make sure Resolve doesn't keep a button held.
            release_left_button()

    def hold(self, request, pixels):
        """Move the held drag on request.field by pixels, pressing first if needed. Returns (values, reason)."""
        remaining = request.deadline - time.monotonic()
        if remaining <= 0:
            return {}, "hdr_expired"
        command = dict(Op="hold", Title=request.project.title, Handle=request.project.handle, Field=request.field,
                       Change=str(int(pixels)), Deadline=int((time.time() + remaining) * 1000))
        self.holding = True
        values, reason = self.send(command, max(remaining, 0.3) + 0.1)
        if reason in ("mouse_moved", "wrong_foreground_window", "field_unavailable", "automation_unavailable",
                      "hdr_read_only", "hdr_unavailable", "open_primaries", "hdr_editing"):
            self.holding = False  # the helper let go (or never pressed)
        return values, reason

    def palettes(self, project):
        """Which palette buttons are lit, and the HDR palette's sliders when it is open."""
        return self.send(dict(Op="palettes", Title=project.title, Handle=project.handle), 0.6)

    def release(self):
        """Let go of the held drag and read the value it settled on. Returns (values, reason)."""
        if not self.holding or self.process is None:
            return {}, "not_held"
        self.holding = False
        return self.send(dict(Op="release"), 0.4)

    def adjust(self, request, delta):
        remaining = request.deadline - time.monotonic()
        if remaining <= 0:
            return {}, "hdr_expired"
        command = dict(Title=request.project.title, Handle=request.project.handle, Field=request.field,
                       Change=delta, Deadline=int((time.time() + remaining) * 1000))
        return self.send(command, remaining + 0.1)

    def fx_param(self, project, expires, token, tick, key, change):
        """One OFX row change through the running helper, guarded like --adjust-ofx-param."""
        remaining = expires - time.monotonic()
        if remaining <= 0:
            return {}, "hdr_expired"
        command = dict(Title=project.title, Handle=project.handle, Field="ofx_param", Change=change, Key=key,
                       Target=int(token), Input=int(tick), Deadline=int((time.time() + remaining) * 1000))
        values, reason = self.send(command, remaining + 0.1)
        return (values, None) if values else ({}, reason or "fx_target_changed")

    def read(self, title, fields):
        """Read Color values through the running helper instead of launching it for every sample."""
        values, _ = self.send(dict(Title=title, Fields=list(fields)), READ_TIMEOUT)
        return {field: values[field] for field in fields if field in values
                and isinstance(values[field], Decimal) and values[field].is_finite()}

    def send(self, command, timeout):
        try:
            self.start()
            self.process.stdin.write(json.dumps(command) + "\n")
            self.process.stdin.flush()
            line = self.responses.get(timeout=timeout)
            if line is None:
                self.close()
                return {}, "automation_unavailable"
            response = json.loads(line, parse_float=Decimal, parse_int=Decimal)
            return response.get("values") or {}, response.get("reason")
        except (OSError, Empty, ValueError, TypeError, AttributeError):
            # A request may already have reached Resolve. Restart on the next turn without replaying it.
            self.close()
            return {}, "automation_unavailable"


def holdable(field):
    """Fields written by one held drag per knob gesture (the running helper only)."""
    return field in HOLD_FIELDS or field.startswith("hdr:")


def release_left_button():
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)  # MOUSEEVENTF_LEFTUP


def hold_write(rgb_worker, request):
    """One step of a held drag: (value or None, status). status "fallback" means use a plain write."""
    values, reason = rgb_worker.hold(request, round(request.movement))
    value = values.get(request.field)
    if isinstance(value, Decimal) and value.is_finite():
        return value, ""
    if reason == "hdr_read_only":
        return None, "fallback"
    return None, HOLD_REASONS.get(reason, "Unavailable")


def adjust_black_offset(reader, adjustment, rgb_worker=None):
    remaining = adjustment.deadline - time.monotonic()
    if remaining <= 0:
        return None, "Turn again"
    delta = "reset" if adjustment.movement is None else f"{adjustment.movement * HDR_STEP:.9f}"
    if delta != "reset" and not float(delta):
        return None, "Turn again"
    deadline = int((time.time() + remaining) * 1000)
    project = adjustment.project
    field = adjustment.field
    change = ["--hdr-black-offset", delta] if field == "hdr_black_offset" else ["--adjust-rgb", field, delta]
    if rgb_worker is not None:
        # Black Offset and RGB Lift Gamma Gain both go through the running helper.
        values, reason = rgb_worker.adjust(adjustment, delta)
        value = values.get(field)
        if isinstance(value, Decimal) and value.is_finite():
            return value, ""
        return None, {"hdr_unavailable": "Open HDR", "hdr_expired": "Turn again", "hdr_no_change": "No change", "hdr_read_only": "Read only",
                      "hdr_editing": "Close edit", "open_primaries": "Open Prim"}.get(reason, "Unavailable")
    try:
        result = subprocess.run(
            [reader, "--window-title", project.title, *change,
             "--project-handle", str(project.handle), "--deadline-unix-ms", str(deadline)],
            capture_output=True, text=True, timeout=max(0.6, remaining + 0.15),
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
        if result.returncode:
            return None, {
                "hdr_unavailable": "Open HDR",
                "hdr_read_only": "Read only",
                "hdr_expired": "Turn again",
                "hdr_no_change": "No change",
                "hdr_editing": "Close edit",
                "open_primaries": "Open Prim",
            }.get(result.stderr.strip(), "Unavailable")
        value = json.loads(result.stdout, parse_float=Decimal, parse_int=Decimal).get(field)
        if isinstance(value, Decimal) and value.is_finite():
            return value, ""
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, AttributeError):
        pass
    return None, "Unavailable"


def open_hdr_palette(reader, request):
    remaining = request.deadline - time.monotonic()
    if remaining <= 0:
        return "Try HDR again"
    project = request.project
    deadline = int((time.time() + remaining) * 1000)
    try:
        result = subprocess.run(
            [reader, "--window-title", project.title, "--open-hdr-wheels",
             "--project-handle", str(project.handle), "--deadline-unix-ms", str(deadline)],
            capture_output=True, text=True, timeout=1.1,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
        if result.returncode == 0:
            return "HDR Wheels open"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "HDR unavailable"


def resolve_action(reader, project, action, remaining):
    if remaining <= 0:
        return "unavailable"
    deadline = int((time.time() + remaining) * 1000)
    try:
        result = subprocess.run(
            [reader, "--window-title", project.title, "--resolve-action", action,
             "--project-handle", str(project.handle), "--deadline-unix-ms", str(deadline)],
            capture_output=True, text=True, timeout=remaining + 0.1,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
        if not result.returncode:
            return "sent"
        if result.stderr.strip() in ("action_unavailable", "wrong_foreground_window"):
            return "unavailable"
        return "uncertain"
    except OSError:
        return "unavailable"
    except subprocess.TimeoutExpired:
        return "uncertain"


def fx_values(reader, project, expires, *, binding=None, movement=None):
    remaining = expires - time.monotonic()
    if remaining <= 0:
        return {}, "Turn again"
    args = [reader, "--window-title", project.title, "--probe-ofx"]
    if binding is not None:
        token, tick = binding
        deadline = int((time.time() + remaining) * 1000)
        delta = max(-1, min(1, movement * HDR_STEP))
        args[3:] = ["--adjust-ofx", f"{delta:.9f}", "--target", str(token), "--input-tick", str(tick),
                    "--project-handle", str(project.handle), "--deadline-unix-ms", str(deadline)]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=remaining + 0.1,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        if result.returncode:
            return {}, {"fx_inspector_closed": "Open FX", "fx_unavailable": "Check Blur", "fx_target_changed": "Re-arm FX",
                        "hdr_editing": "Close edit", "hdr_expired": "Turn again",
                        "hdr_no_change": "No change"}.get(result.stderr.strip(), "Re-arm FX")
        payload = json.loads(result.stdout, parse_float=Decimal, parse_int=Decimal)
        return payload if isinstance(payload, dict) else {}, "Re-arm FX"
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}, "Re-arm FX"


def last_input():
    """Windows: (tick of the last mouse or keyboard input, seconds since). (None, None) elsewhere."""
    if sys.platform != "win32":
        return None, None
    import ctypes

    class LastInputInfo(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    info = LastInputInfo(ctypes.sizeof(LastInputInfo), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None, None
    elapsed = (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
    return int(info.dwTime), elapsed / 1000


def fx_params_probe(reader, project, expires, worker=None):
    """Experimental: read every numeric row of the visible effect. Returns (FxBinding or None, reason)."""
    remaining = expires - time.monotonic()
    if remaining <= 0:
        return None, "hdr_expired"
    if worker is not None:
        payload, reason = worker.send(dict(Op="ofx-probe", Title=project.title, Handle=project.handle),
                                      remaining + 0.1)
        binding = parse_snapshot(payload)
        return (binding, None) if binding else (None, reason or "automation_unavailable")
    try:
        result = subprocess.run([reader, "--window-title", project.title, "--probe-ofx-params"],
                                capture_output=True, text=True, timeout=remaining + 0.1,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        if result.returncode:
            return None, result.stderr.strip() or "automation_unavailable"
        binding = parse_snapshot(json.loads(result.stdout))
        return (binding, None) if binding is not None else (None, "automation_unavailable")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None, "automation_unavailable"


def fx_param_adjust(reader, project, expires, binding, key, change, worker=None):
    """Apply one change to a parameter of the bound effect. Returns (values, reason).

    ``change`` is a signed drag amount, "reset" (slider reset button), "toggle" (checkbox) or
    "next"/"prev" (dropdown option).
    """
    if worker is not None:
        return worker.fx_param(project, expires, binding.token, binding.tick, key, change)
    remaining = expires - time.monotonic()
    if remaining <= 0:
        return {}, "hdr_expired"
    deadline = int((time.time() + remaining) * 1000)
    try:
        result = subprocess.run(
            [reader, "--window-title", project.title, "--adjust-ofx-param", key, change,
             "--target", str(binding.token), "--input-tick", str(binding.tick),
             "--project-handle", str(project.handle), "--deadline-unix-ms", str(deadline)],
            capture_output=True, text=True, timeout=remaining + 0.1,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        if result.returncode:
            return {}, result.stderr.strip() or "fx_target_changed"
        payload = json.loads(result.stdout, parse_float=Decimal, parse_int=Decimal)
        return (payload, None) if isinstance(payload, dict) else ({}, "fx_target_changed")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}, "fx_target_changed"


def serve(connection, workers, screens, reader, title, offset_speed, stock, trace, stopping,
          toggle_screensaver=None, *, follow_project=False, mf_color_offset=False, edit_markers=False,
          update_preferences=None, tray=None, capture_one=None, announced=False, linux_windows=None,
          input_filter=None, script_edit=False, remote_panel=False, waiting_for_color=False, linux_transport=None,
          linux_hdr=None):
    def on_display(*args):
        layout.on_display(*args)
        if trace:
            name, display, row, payload = args
            log(f"OLED {name} {display}/{row}: {plain(payload).rstrip()}")

    module_sessions = workers.sessions()
    remote = None
    if remote_panel:
        from element_linux_remote import LinuxRemoteColor, RemotePanel
        remote = RemotePanel(connection)
    host = None if script_edit or remote_panel else NativeTangent(
        connection, connected=module_sessions, on_display=on_display, log=log, announce=not announced)
    layout = ElementLayout(host, screens.display, offset_speed, stock, log,
                           toggle_screensaver=toggle_screensaver, mf_color_offset=mf_color_offset,
                           urgent_emit=screens.urgent if getattr(screens, "prioritize_live", False) else None)
    if not stock and hasattr(screens, "show_spread"):
        def readout_options():
            return element_spread_grid.ReadoutOptions.from_preferences(layout.preferences)

        def spread_value(panel, fields, values):
            screens.show_spread(panel, spread(screens.surfaces, panel, fields, values, readout_options()),
                                time.monotonic(), layout.readouts.hold)

        layout.readouts.listener = spread_value
        if not CUSTOM_GLYPHS_WORK:
            # Edit reframes and OFX dials have firmware-grid pictures only.
            def spread_reframe(panel, recent):
                options = readout_options()
                if "reframe" not in options.scenes:
                    return
                pictures = element_spread_grid.place(screens.surfaces, panel,
                                                     [element_spread_grid.reframe_rows(recent)], options=options)
                screens.show_spread(panel, pictures, time.monotonic(), value_hold(layout.preferences))

            def spread_ofx(index, info):
                panel = info.get("source", "kb")
                options = readout_options()
                if "ofx" not in options.scenes:
                    return
                pictures = element_spread_grid.place(screens.surfaces, panel, [element_spread_grid.ofx_rows(info)],
                                                     options=options)
                screens.show_spread(panel, pictures, time.monotonic(), layout.readouts.hold)

            layout.reframe_listener = spread_reframe
            layout.ofx_listener = spread_ofx
    if waiting_for_color:
        layout.offline_color_status = "Waiting for Remote Panel"
    layout.ripple = "ripple" in workers.devices()
    layout.show_warp_buttons = input_filter is not None and not linux_windows
    layout.buttons.update({name: mask for name, mask in screens.buttons.items() if name in module_sessions})
    for name in workers.panel_names:
        if name not in module_sessions:
            layout.module_connection_changed(name, False, time.monotonic())
    ready = False
    resolve_project = None
    if follow_project:
        resolve_project = linux_windows[0] if linux_windows else ResolveProjectWindow()
    focus_since = 0.0
    project_since = 0.0
    observed_project = active_project = None
    readback_title = title
    color = None
    pending_values = {}
    pending_hdr_open = None
    hdr_job = None
    held = None  # HoldRelease for the drag the helper is holding, and when it last moved
    held_at = 0.0
    ofx_binding = None
    fx_bound = None  # experimental generic OFX: (project, epoch, FxBinding, {index: key})
    fx_session = FxSession()
    fx_bound_at = 0.0
    fx_last_turn = None
    fx_wait_for_rest = False
    previews = WritePreview()

    def own_pointer_tick(bound_tick):
        """The current input tick when the only input since bound_tick was Nudge's own Mf cursor moves."""
        pointer = layout.pointer
        tick, _ = last_input()
        if pointer is None or tick is None or tick == bound_tick or not pointer.moved_at:
            return bound_tick
        def after(a, b):  # GetTickCount wraps every 49.7 days
            return 0 < (a - b) % 2 ** 32 < 2 ** 31

        if pointer.clicked_at and after(pointer.clicked_at, bound_tick):
            return bound_tick  # an Mf dot click or scroll may have picked another node
        ours = abs(((tick - pointer.moved_at + 2 ** 31) % 2 ** 32) - 2 ** 31) <= OWN_MOVE_SLACK_MS
        return tick if ours else bound_tick
    fx_auto = AutoLoad()
    palette_watch = PaletteWatch()

    def follow_palettes(values, now):
        """Kb's HDR page while HDR is open; with All palettes, Bt and Kb follow a palette clicked in Resolve."""
        lit, sliders = parse_palettes(values)
        new = palette_watch.changed(lit)
        moved = []
        if HDR_BUTTON in lit and (HDR_BUTTON in new or layout.extra_bank == HDR_PAGE):
            if layout.enter_hdr_page(sliders):
                moved.append("HDR page")
        elif HDR_BUTTON not in lit and layout.leave_hdr_page():
            moved.append("left HDR page")
        if layout.preferences.palette_follow == "all":
            for button in sorted(new - {HDR_BUTTON}, key=lambda name: name == PRIMARIES_BUTTON):
                label = palette_tool(button)
                if label and layout.follow_palette(label, now):
                    moved.append(label)
                    break
        if trace:
            log(f"COLOR PALETTES {sorted(lit)} new={sorted(new)} -> {', '.join(moved) or 'stay'}")
    rgb_worker = read_worker = None
    auto_ofx = False

    def show_fx(index, values, status):
        value = values.get("ofx_strength")
        if not isinstance(value, Decimal) or not value.is_finite():
            value = None
        layout.show_hdr_feedback(index, value, status, time.monotonic())
        if trace:
            log(f"OFX STRENGTH: {value if value is not None else status}")

    def forget_fx(now):
        nonlocal fx_bound, ofx_binding
        fx_bound = ofx_binding = None
        fx_auto.navigated(now)
        fx_session.clear()
        if layout.extra_bank == OFX_KNOBS:
            # Clear stale labels and invalidate any inspector read already in flight.
            layout.enter_ofx()
            layout.bind_ofx_slots("Reading FX" if layout.preferences.ofx_auto else "Press OFX Knobs", "", {})

    def bind_ofx(captured, advance=False):
        nonlocal ofx_binding, fx_bound
        if time.monotonic() - captured >= HDR_OPEN_LIFETIME:
            fx_unavailable(time.monotonic())
            return
        ofx_binding = None
        # A re-arm after mouse or keyboard use keeps the page; only a press on a live binding turns it.
        fx_session.request(advance and fx_bound is not None)
        fx_bound = None
        discard_fx_turns()
        # Until the inspector answers, even a saved Blur knob has no verified target.
        layout.bind_ofx_slots("Reading effect", "", {}, retry=remember_fx_turn)
        queue_hdr_open(captured, FX_ARM)

    def remember_fx_turn(captured):
        nonlocal fx_last_turn
        fx_last_turn = captured
        # A focus or panel change may have cancelled the read that put up the waiting title.
        if pending_hdr_open is None and hdr_job is None:
            refresh_ofx(time.monotonic())

    def refresh_ofx(now):
        """Discard the whole gesture and read the visible inspector once, even in manual mode."""
        nonlocal fx_bound, fx_wait_for_rest
        fx_wait_for_rest = True
        fx_bound = None
        discard_fx_turns()
        layout.invalidate_ofx_buttons()
        reading = (hdr_job and isinstance(hdr_job[0], HdrOpen)
                   and hdr_job[0].action in (FX_ARM, FX_REFRESH, FX_AUTO))
        if (layout.extra_bank == OFX_KNOBS and layout.page == "color" and layout.active
                and pending_hdr_open is None and not reading):
            layout.hdr_feedback.clear()
            layout.bind_ofx_slots("Checking effect", "", {}, retry=remember_fx_turn)
            queue_hdr_open(now, FX_REFRESH)

    def fx_unavailable(now):
        nonlocal fx_bound, fx_wait_for_rest
        fx_bound = None
        fx_wait_for_rest = True
        discard_fx_turns()
        layout.hdr_feedback.clear()
        # A fresh physical gesture can restart the read even with no OFX shortcut assigned.
        def retry(captured):
            nonlocal fx_last_turn
            previous, fx_last_turn = fx_last_turn, captured
            if captured > now and (previous is None or captured - previous >= 0.3):
                refresh_ofx(time.monotonic())
        layout.bind_ofx_slots("Turn knob to retry", "", {}, retry=retry)

    def set_ofx_param(index, movement, captured):
        nonlocal fx_last_turn, fx_wait_for_rest
        previous, fx_last_turn = fx_last_turn, captured
        if captured < fx_bound_at or (movement is not None and not math.isfinite(movement)):
            return
        if fx_wait_for_rest and movement is not None and previous is not None and captured - previous < 0.3:
            return  # don't continue the refused gesture on a freshly discovered target
        fx_wait_for_rest = False
        project = active_project
        if (fx_bound is None or fx_bound[:2] != (project, layout.feedback_epoch) or index not in fx_bound[3]
                or not ready or resolve_project() != project):
            refresh_ofx(time.monotonic())
            return
        queue_hdr(index, movement, captured, f"{FX_PARAM}:{index}")

    def set_ofx_switch(index, captured):
        project = active_project
        switch = fx_session.switches.get(index)
        if (captured < fx_bound_at or not switch or not switch.key or not ready
                or fx_bound is None or fx_bound[:2] != (project, layout.feedback_epoch)
                or resolve_project() != project or layout.ofx_button(index) != switch):
            if captured >= fx_bound_at:
                refresh_ofx(time.monotonic())
            return
        # A checkbox can rewrite the inspector. Never carry a pending drag across that change.
        discard_fx_turns()
        queue_hdr(index, None, captured, f"{FX_SWITCH}{index}")

    def ofx_changed(index, shown, now):
        if layout.ofx_listener is not None:
            info = fx_session.changed(index, shown, now, layout.readouts.hold)
            if info is not None:
                layout.ofx_listener(index, info)

    def discard_fx_turns():
        # A turn made under the old labels cannot be replayed against a newly read page.
        for field in tuple(pending_values):
            if field == FX_FIELD or field.startswith(FX_PARAM):
                del pending_values[field]

    def apply_fx_arm(request, binding, reason, now):
        nonlocal fx_bound, fx_bound_at, fx_wait_for_rest
        discard_fx_turns()
        fx_bound = None
        if binding is not None:
            if fx_session.binding and (binding.token, binding.effect) != (
                    fx_session.binding.token, fx_session.binding.effect):
                fx_wait_for_rest = True
            layout.clear_readouts(replacing_fx=True)
            fx_bound_at = now
            slots, title = fx_session.bind(binding, lambda i: layout.configured("Color", "kb", OFX_GROUP, i),
                                           curated=layout.preferences.ofx_curated,
                                           pin_blend=layout.preferences.ofx_blend_last,
                                           assignments=layout.preferences.assignments)
            fx_bound = (request.project, layout.feedback_epoch, binding, {i: p.key for i, (p, _) in slots.items()})
            layout.bind_ofx_slots(*title, {i: (p.key, label) for i, (p, label) in slots.items()},
                                  fx_session.slider_gains, fx_session.switches)
            echo = fx_session.echo_index()
            if not binding.enabled:
                layout.show_hdr_tool_notice("FX off", now)
            elif not slots:
                layout.show_hdr_tool_notice("No knob params", now)
            elif echo and not layout.preferences.labels_only:
                layout.show_hdr_feedback(echo[0], None, echo[1].display, now)
                ofx_changed(echo[0], echo[1].display, now)
        elif leaves_bank(reason):
            fx_session.clear()
            layout.leave_ofx("No FX on node", now)
        else:
            fx_session.echo = None
            fx_unavailable(now)
        if trace:
            log(f"COLOR OFX arm: {binding.effect if binding else reason} "
                f"{[p.key for p in binding.params] if binding else ''}")

    def set_ofx(index, movement, captured):
        if not math.isfinite(movement):
            return
        project = active_project
        if (ofx_binding is None or ofx_binding[:2] != (project, layout.feedback_epoch)
                or not ready or resolve_project() != project):
            show_fx(index, {}, "Re-arm FX")
            return
        queue_hdr(index, movement, captured, FX_FIELD)

    def queue_hdr(index, movement, captured_at, field="hdr_black_offset"):
        if active_project is None or movement is not None and not math.isfinite(movement):
            return
        epoch = layout.feedback_epoch
        request = HdrAdjustment(active_project, epoch, index, movement, captured_at, field,
                                time.monotonic() if field.startswith(FX_PARAM) else None)
        if time.monotonic() >= request.deadline:
            return
        pending_hdr = pending_values.get(field)
        if (pending_hdr and pending_hdr.project == active_project and pending_hdr.epoch == epoch
                and captured_at < pending_hdr.deadline
                and movement is not None):
            if pending_hdr.movement is None:
                return
            request = replace(request, started=pending_hdr.started, queued_at=pending_hdr.queued_at,
                              movement=max(-1000, min(1000, pending_hdr.movement + movement)))
        elif movement is not None:
            request = replace(request, movement=max(-1000, min(1000, movement)))
        pending_values[field] = request
        if movement is not None and not field.startswith(FX_PARAM) and field != FX_FIELD:
            guess = previews.guess(field, request.movement, epoch)
            if guess is not None:
                # Show where the value is heading now; the helper's reading replaces it.
                layout.show_hdr_feedback(index, guess, "", time.monotonic())

    def queue_rgb(field, index, movement, captured_at):
        queue_hdr(index, movement, captured_at, field)

    def hdr_current(request):
        return (layout.active and layout.page == "color" and active_project == request.project
                and layout.feedback_epoch == request.epoch)

    def queue_hdr_open(captured_at, action="hdr-wheels"):
        nonlocal pending_hdr_open
        if active_project is not None and time.monotonic() - captured_at < HDR_OPEN_LIFETIME:
            pending_hdr_open = HdrOpen(active_project, layout.feedback_epoch, captured_at, action)

    def write_hdr(request, binding=None):
        if isinstance(request, HdrOpen):
            if request.action in (FX_AUTO, FX_REFRESH):
                if not hdr_current(request):
                    return None, "busy"
                return fx_params_probe(reader, request.project, request.deadline, rgb_worker)
            if request.action == PALETTE_LOOK:
                if not hdr_current(request) or rgb_worker is None:
                    return {}, "busy"
                return rgb_worker.palettes(request.project)
            if request.action == FX_ARM:
                if not hdr_current(request):
                    return None, "fx_target_changed"
                binding, reason = fx_params_probe(reader, request.project, request.deadline, rgb_worker)
                if reason == "fx_inspector_closed" and hdr_current(request):
                    remaining = request.deadline - time.monotonic()
                    if resolve_action(reader, request.project, "effects", remaining) == "sent" and hdr_current(request):
                        return fx_params_probe(reader, request.project, request.deadline, rgb_worker)
                return binding, reason
            if not hdr_current(request):
                return "HDR unavailable"
            if linux_hdr is not None:
                return linux_hdr.open_palette(request, lambda: hdr_current(request))
            if request.action != "hdr-wheels":
                if request.action == "primaries" and rgb_worker is not None:
                    try:
                        rgb_worker.start()
                    except OSError:
                        pass  # The first adjustment will try again.
                response = resolve_action(reader, request.project, request.action, request.deadline - time.monotonic())
                labels = {"primaries": "RGB Lift Gamma Gain", "circle-window": "Circle Window",
                          "tracker": "Tracker", **TRACKER_ACTIONS}
                return labels.get(request.action, "Ready") if response == "sent" else "Unavailable"
            return open_hdr_palette(reader, request)
        if request.field == FX_FIELD:
            if not hdr_current(request) or binding is None or binding[:2] != (request.project, request.epoch):
                return {}, "Re-arm FX"
            return fx_values(reader, request.project, request.deadline, binding=binding[2:], movement=request.movement)
        if linux_hdr is not None:
            result = linux_hdr.adjust(request, lambda: hdr_current(request))
            if (request.field == "hdr_black_offset" and result[1] in ("Open hdr", "Open HDR", "Unavailable")
                    and layout.preferences.palette_open and hdr_current(request)
                    and request.movement is not None and time.monotonic() < request.deadline):
                # Only open on a missing field. Never retry a gesture that may have been sent.
                opened = linux_hdr.open_palette(HdrOpen(request.project, request.epoch, request.started),
                                                lambda: hdr_current(request))
                if opened == "HDR Wheels open":
                    return None, "Turn again"
            return result
        if not hdr_current(request):
            return None, "Turn again"
        value, status = write_value(request)
        palette = PALETTE_FOR.get(status) if value is None else None
        if palette and layout.preferences.palette_open and rgb_worker is not None and hdr_current(request):
            opening = HdrOpen(request.project, request.epoch, time.monotonic(), palette)
            opened = (open_hdr_palette(reader, opening) == "HDR Wheels open" if palette == "hdr-wheels"
                      else resolve_action(reader, request.project, palette, opening.deadline - time.monotonic()) == "sent")
            if trace:
                log(f"COLOR PALETTE {palette} for {request.field}: {'opened' if opened else 'unavailable'}")
            if opened and hdr_current(request) and time.monotonic() < request.deadline + HDR_OPEN_LIFETIME:
                palette_watch.hint(time.monotonic())
                request = replace(request, started=time.monotonic())
                value, status = write_value(request)
        return value, status

    def write_value(request):
        if rgb_worker is not None and holdable(request.field):
            if request.movement is None:
                rgb_worker.release()  # a press resets: let go of any drag first
            else:
                value, status = hold_write(rgb_worker, request)
                if status != "fallback":
                    return value, status
        if request.field.startswith("hdr:"):
            return None, "Read only"
        return adjust_black_offset(reader, request, rgb_worker)

    playback = assigned_keys = None
    if sys.platform == "win32" and follow_project and not stock:
        playback = layout.playback = PlaybackKeys(resolve_project, lambda: active_project if ready else None)
        assigned_keys = layout.assigned_keys = AssignedKeys(resolve_project, lambda: active_project if ready else None)

        def playback_key(key):
            queued = ready and resolve_project.playback_key(active_project, key)
            if trace:
                log(f"MF TRANSPORT {chr(key)}: {'shortcut queued' if queued else 'using native command'}")
            return queued

        layout.playback_key = playback_key
        layout.send_resolve_key = lambda modifiers, key: bool(
            ready and resolve_project.shortcut(active_project, modifiers, key))
        if reader:
            rgb_worker = RgbWorker(reader)
            # A second helper keeps OLED readouts from waiting behind RGB writes.
            read_worker = RgbWorker(reader)
            layout.set_hdr_black_offset = queue_hdr
            layout.open_hdr_wheels = queue_hdr_open
            layout.resolve_color_action = lambda action, captured: queue_hdr_open(captured, action)
            layout.set_rgb_channel = queue_rgb
            layout.arm_ofx = bind_ofx
            if sys.platform == "win32" and not stock:
                auto_ofx = True
                layout.node_dispatched = forget_fx
                layout.press_hint = lambda now: (fx_auto.hint(now), palette_watch.hint(now))
            layout.set_ofx_param = set_ofx_param
            layout.set_ofx_switch = set_ofx_switch
            layout.set_ofx_strength = set_ofx
    elif linux_transport is not None and host is None:
        if hasattr(linux_transport, "belongs") and not stock:
            from element_linux_input import X11Keys, X11Playback, X11Pointer
            def verified_current():
                return active_project if ready and layout.active and resolve_project() == active_project else None
            keyboard = X11Keys(linux_transport, verified_current)
            assigned_keys = layout.assigned_keys = AssignedKeys(keyboard, verified_current)
            playback = layout.playback = X11Playback(keyboard, verified_current)
            layout.pointer = X11Pointer(linux_transport)

        def script_playback_key(key, captured):
            delivered = time.monotonic() - captured < 0.15 and linux_transport.playback_key(
                active_project, key, resolve_project)
            if trace:
                log(f"MF TRANSPORT {chr(key)}: {'X11 shortcut queued' if delivered else 'unavailable'}")
            return delivered

        layout.script_playback_key = script_playback_key
    if linux_hdr is not None:
        layout.set_hdr_black_offset = queue_hdr
        layout.open_hdr_wheels = queue_hdr_open
        layout.resolve_color_action = lambda action, captured: queue_hdr_open(captured, action)
        layout.set_rgb_channel = queue_rgb

    def poll():
        if host is not None:
            return host.poll()
        return remote is None or remote.poll()

    def next_report(timeout):
        try:
            return workers.input.get(timeout=timeout)
        except Empty:
            return None

    def sync_modules(now):
        current_sessions = workers.sessions()
        was_ripple = layout.ripple
        layout.ripple = "ripple" in workers.devices()
        for name in workers.panel_names:
            previous = module_sessions.get(name)
            current = current_sessions.get(name)
            if previous == current:
                continue
            if color is not None:
                color.clear()
            if name == "tk":
                layout.motion_controls.clear()
                layout.clear_readouts()
                if edit is not None:
                    edit.clear_navigation()
                    if layout.ripple or was_ripple:
                        edit.clear_ripple_motion()
            if previous is not None:
                screens.buttons.pop(name, None)
                layout.module_connection_changed(name, False, now)
                if host is not None:
                    host.set_connected(name, False)
            if current is not None:
                if host is not None:
                    host.set_connected(name, True)
                layout.module_connection_changed(name, True, now)
        module_sessions.clear()
        module_sessions.update(current_sessions)

    def update_session(now):
        nonlocal ready, focus_since, project_since, observed_project, active_project, readback_title
        sync_modules(now)
        if host is not None and host.ready and not ready:
            screens.connected(now)
            if tray:
                tray.status = "Resolve connected"
        ready = host is None or host.ready
        if update_preferences:
            preferences = update_preferences(now)
            before = layout.preferences if auto_ofx else None
            layout.apply_preferences(preferences)
            if before is not None and before != preferences and (
                    before.ofx_curated != preferences.ofx_curated
                    or before.ofx_blend_last != preferences.ofx_blend_last
                    or before.assignments != preferences.assignments):
                forget_fx(now)
            if edit is not None:
                edit.apply_preferences(preferences)
        captures = capture_one is not None and capture_one.update(now, module_sessions)
        if captures:
            active = False
            observed_project = None
        elif resolve_project is None:
            active = ready and foreground_title() == title
        else:
            project = resolve_project() if ready else None
            if project != observed_project:
                observed_project = project
                project_since = now
            active = project is not None and now - project_since >= PROJECT_SETTLE
            if active and project != active_project:
                if active_project is not None and not stock:
                    if auto_ofx:
                        forget_fx(now)
                    if host is not None:
                        host.rows.clear()
                    layout.reset_project()
                active_project = project
                readback_title = project.title
                log(f"Following Resolve project: {readback_title}")
        if edit is not None:
            result = edit.update(readback_title if active else None, now)
            page = edit.page
            if linux_windows and (edit.page_sampled_at is None or now - edit.page_sampled_at > LINUX_PAGE_LIFETIME):
                page = "paused"
            if active and layout.page != page:
                if auto_ofx:
                    forget_fx(now)
                if host is not None:
                    host.rows.clear()
                layout.set_page(page, now)
                if layout.page == "edit":
                    log("Edit panel layout ready.")
            if result and layout.page == "edit":
                layout.show_marker_status(result, now)
            if active and layout.page == "edit":
                layout.show_jog_timecode(edit.jog_timecode)
                layout.set_reframe_selection(edit.view.clip_id, edit.view.clip_name, edit.view.clip_locked)
                layout.set_navigation_filters(edit.filters["cuts"], edit.filters["markers"])
                if edit.reframe_feedback:
                    index, value, message = edit.reframe_feedback
                    layout.show_reframe_feedback(index, value, message, now)
        if active and not layout.active:
            focus_since = time.monotonic()
            screens.focused(now)
        layout.set_active(active, now)
        if tray is not None and linux_windows:
            if active and layout.page == "edit":
                tray.status = "Resolve · Edit"
            elif active and layout.page == "color":
                tray.status = ("Resolve · Color" if color is not None and color.ready
                               else "Waiting for Remote Panel" if remote_panel or waiting_for_color
                               else "Edit only" if script_edit else "Resolve · Color")
            else:
                tray.status = "Paused" if active_project else "Waiting for Resolve"
        if playback:
            playback.poll(active_project if active else None)
            assigned_keys.poll(active_project if active else None)
        if color is not None:
            color.update(readback_title if active and layout.page == "color" else None, edit.view, now)
        layout.advance(now)
        if capture_one is not None:
            screens.override(capture_one.rows(now) if captures else None, now)
            if tray:
                tray.status = capture_one.status_title if captures and capture_one.snapshot else (
                    capture_one.status if captures else "Resolve connected" if ready else "Waiting for Resolve")
        screens.advance(now)
        return active

    next_readback = 0.0
    sample = None
    sample_epoch = sample_time = None
    with (ExitStack() as worker_cleanup, ThreadPoolExecutor(max_workers=1) as sampler,
          ThreadPoolExecutor(max_workers=1) as hdr_writer,
          ThreadPoolExecutor(max_workers=1) as edit_worker, ExitStack() as cleanup):
        for helper in (rgb_worker, read_worker):
            if helper is not None:
                worker_cleanup.callback(helper.close)
        edit = None
        if edit_markers and not stock:
            edit_window = linux_windows[1] if linux_windows else ResolveProjectWindow()

            def focused_edit_window(expected_title):
                project = edit_window()
                return (project is not None and project.title == expected_title
                        and (host is not None or project == active_project))

            def owns_script_target(expected_title):
                from element_linux_focus import only_resolve_process
                project = active_project
                return project is not None and project.title == expected_title and only_resolve_process(project)

            cancel_pending_jog = None
            if sys.platform == "win32":
                from element_windows_edit import WindowsResolveEditor
                editor = WindowsResolveEditor(edit_window, log)
                cleanup.callback(editor.close)
                cancel_pending_jog = editor.cancel_jog
            else:
                editor = ResolveEditor(focused_edit_window, owner=owns_script_target if host is None else None,
                                       color=remote_panel)
            edit = EditSession(edit_worker, editor, log, cancel_pending_jog=cancel_pending_jog)
            if remote is not None:
                color = layout.remote_color = LinuxRemoteColor(layout, remote, log, editor=editor,
                                                               executor=edit_worker, trace=trace)
            layout.mark_edit = edit.request
            layout.jog_edit = edit.scrub
            layout.jump_edit = edit.jump
            layout.reframe_edit = edit.adjust
            layout.filter_edit = edit.cycle_filter
            layout.cancel_jog = edit.cancel_jog
        try:
            while not stopping() and not workers.stop.is_set():
                if linux_windows:
                    # Check desktop focus after waking, once per report or idle tick.
                    timeout = edit.input_wait(time.monotonic(), 0.05) if edit is not None else 0.05
                    if color is not None:
                        timeout = min(timeout, 0.02)
                    report_event = next_report(timeout)
                if not poll():
                    break
                now = time.monotonic()
                active = update_session(now)
                if hdr_job is not None and hdr_job[1].done():
                    request, result = hdr_job
                    hdr_job = None
                    if active and hdr_current(request):
                        if isinstance(request, HdrOpen) and request.action == "linux-fx":
                            binding, palettes = result.result()
                            color.observe_fx(binding, now)
                            color.follow(palettes)
                            if binding and tray is not None and hasattr(tray, "fx_history"):
                                tray.fx_history = tray.fx_history.observed(binding, None)
                        elif isinstance(request, HdrOpen) and request.action in (FX_ARM, FX_REFRESH):
                            binding, reason = result.result()
                            if tray is not None and hasattr(tray, "fx_history"):
                                tray.fx_history = tray.fx_history.observed(binding, reason)
                            if request.action == FX_ARM and binding is None and reason in FX_TRANSIENT:
                                # The panel may still be opening. Never repeat the original click.
                                refresh_ofx(now)
                            else:
                                fx_auto.seen(binding)
                                apply_fx_arm(request, binding, reason, now)
                        elif isinstance(request, HdrOpen) and request.action == FX_AUTO:
                            binding, reason = result.result()
                            if tray is not None and hasattr(tray, "fx_history"):
                                tray.fx_history = tray.fx_history.observed(binding, reason)
                            step = fx_auto.result(binding, reason, layout.extra_bank == OFX_KNOBS)
                            if step == "enter":
                                layout.enter_ofx()
                                apply_fx_arm(replace(request, epoch=layout.feedback_epoch), binding, None, now)
                            elif step == "rebind":
                                apply_fx_arm(request, binding, None, now)  # same effect keeps its page
                            elif step == "leave":
                                apply_fx_arm(request, None, reason, now)
                            elif reason in FX_TRANSIENT:
                                fx_auto.retry_busy(now)
                                if layout.extra_bank == OFX_KNOBS:
                                    fx_unavailable(now)
                            if trace and step:
                                log(f"COLOR OFX auto: {step} {binding.effect if binding else reason}")
                        elif isinstance(request, HdrOpen) and request.action == PALETTE_LOOK:
                            values, reason = result.result()
                            if values:
                                follow_palettes(values, now)
                            elif trace:
                                log(f"COLOR PALETTES: {reason}")
                        elif isinstance(request, HoldRelease):
                            values, reason = result.result()
                            value = values.get(request.field)
                            if isinstance(value, Decimal) and value.is_finite():
                                value = previews.confirmed(request.field, 0, value, layout.feedback_epoch)
                                layout.show_hdr_feedback(request.index, value, "", now)
                            if trace:
                                log(f"COLOR HOLD released {request.field}: {value if value is not None else reason}")
                        elif isinstance(request, HdrOpen):
                            status = result.result()
                            layout.show_hdr_tool_notice(status, now)
                            if trace:
                                log(f"COLOR TOOL {request.action}: {status}")
                        else:
                            value, status = result.result()
                            if request.field.startswith("linuxfx:") and request.index >= 12:
                                layout.show_hdr_tool_notice(status, now)
                                continue
                            if request.field.startswith("linuxfx:") and value is not None and layout.ofx_listener:
                                info = color.fx.changed(request.index, format(value, "f"), now, layout.readouts.hold)
                                if info:
                                    layout.ofx_listener(request.index, info)
                            value = previews.confirmed(request.field, request.movement, value, layout.feedback_epoch)
                            layout.show_hdr_feedback(request.index, value, status, now)
                            if trace:
                                log(f"COLOR VALUE {request.field}: {value if value is not None else status}")
                if pending_hdr_open is not None:
                    if not active or not hdr_current(pending_hdr_open):
                        pending_hdr_open = None
                    elif now >= pending_hdr_open.deadline:
                        if pending_hdr_open.action in (FX_ARM, FX_REFRESH):
                            fx_unavailable(now)
                        pending_hdr_open = None
                    elif hdr_job is None:
                        hdr_job = pending_hdr_open, hdr_writer.submit(write_hdr, pending_hdr_open)
                        pending_hdr_open = None
                if held is not None and hdr_job is None and held.field not in pending_values and (
                        now - held_at >= HOLD_IDLE or not active or not hdr_current(held)):
                    hdr_job = held, hdr_writer.submit(rgb_worker.release)
                    held = None
                for field, request in tuple(pending_values.items()):
                    # Reports waiting behind a synchronous drag arrive already older than the
                    # batch interval. Collect them together, keeping the original expiry time.
                    age = now - (request.queued_at if request.queued_at is not None else request.started)
                    holds = rgb_worker is not None and linux_hdr is None and holdable(field)
                    batch_time = (HDR_BATCH_TIME if not holds and (field in ("hdr_black_offset", FX_FIELD)
                                                                   or field.startswith(FX_PARAM))
                                  else RGB_BATCH_TIME)
                    if not active or not hdr_current(request) or now >= request.deadline:
                        del pending_values[field]
                    elif hdr_job is None and (request.movement is None or age >= batch_time):
                        del pending_values[field]
                        limit = MAX_FX_WRITE_STEPS if field.startswith(FX_PARAM) else MAX_WRITE_STEPS
                        if request.movement is not None and abs(request.movement) > limit and not holds:
                            # Send what one drag can carry now and keep the rest for the next write.
                            step = math.copysign(limit, request.movement)
                            if field.startswith(FX_PARAM):
                                pending_values[field] = replace(request, movement=request.movement - step, queued_at=now)
                            else:
                                pending_values[field] = replace(request, movement=request.movement - step, started=now)
                            request = replace(request, movement=step)
                        if field.startswith(FX_PARAM):
                            # Like Strength: synchronous, so no node switch is dispatched mid-write.
                            values, reason, change, tick = {}, "fx_target_changed", None, None
                            button = field.startswith(FX_SWITCH)
                            if fx_bound is not None and fx_bound[:2] == (request.project, request.epoch):
                                binding = fx_bound[2]
                                if button:
                                    switch = fx_session.switches.get(request.index)
                                    if (switch and switch.key and layout.ofx_buttons_current
                                            and layout.ofx_button(request.index) == switch):
                                        key, change, reason = switch.key, "toggle", None
                                else:
                                    key = fx_bound[3][request.index]
                                    change, reason = fx_session.change(request.index, request.movement, request.started)
                                if change is not None:
                                    tick = own_pointer_tick(binding.tick)
                                    if tick != binding.tick:
                                        # Only the Mf cursor moved since: keep the effect bound.
                                        binding = replace(binding, tick=tick)
                                        fx_bound = (*fx_bound[:2], binding, fx_bound[3])
                                        fx_auto.own_input(tick)
                                    values, reason = fx_param_adjust(reader, request.project, request.deadline,
                                                                     binding, key, change, rgb_worker)
                                tick = values.get("fx_input_tick")
                                fx_auto.own_input(tick)
                                if tick:
                                    fx_bound = (*fx_bound[:2], replace(binding, tick=int(tick)), fx_bound[3])
                                    if button:
                                        fx_session.echo = key
                                    if button or fx_session.rereads_after(request.index):
                                        # A mode switch may replace even the next row in this same USB report.
                                        fx_bound = None
                                        queue_hdr_open(now, FX_ARM)
                                elif reason in FX_TRANSIENT or reason == "fx_param_missing":
                                    refresh_ofx(time.monotonic())
                                elif button:
                                    fx_bound = None
                            value = values.get("ofx_value")
                            if button:
                                if not tick and hdr_current(request) and not layout.ofx_retry:
                                    layout.show_hdr_tool_notice(status_text(reason), now)
                            elif change is None and reason is None:
                                # A dropdown: a press shows the current option, a short turn gathers steps.
                                param = fx_session.slots.get(request.index, (None, ""))[0]
                                if request.movement is None and param is not None and hdr_current(request):
                                    layout.show_hdr_feedback(request.index, None, param.display, now)
                            elif hdr_current(request) and fx_bound is not None and not (tick and fx_session.echo):
                                layout.show_hdr_feedback(request.index, value if isinstance(value, Decimal) else None,
                                                         status_text(reason), now)
                                if isinstance(value, Decimal) and tick:
                                    ofx_changed(request.index, format(value, "f"), now)
                            if trace:
                                log(f"COLOR OFX {field}: {value if value is not None else reason}")
                            if fx_bound is None:
                                layout.invalidate_ofx_buttons()
                                discard_fx_turns()
                                break  # pending_values was snapshotted before the mode/target changed
                            if not tick:
                                # Discrete controls and refused writes must not replay a long drag's remainder.
                                pending_values.pop(field, None)
                        elif field == FX_FIELD:
                            # Don't dispatch a native node or clip switch during a guarded FX write.
                            values, status = write_hdr(request, ofx_binding)
                            next_tick = values.get("fx_input_tick")
                            ofx_binding = (*ofx_binding[:3], int(next_tick)) if next_tick and ofx_binding else None
                            if hdr_current(request):
                                show_fx(request.index, values, status)
                            if trace:
                                log(f"COLOR OFX Strength: {values.get(FX_FIELD, status)}")
                        else:
                            hdr_job = request, hdr_writer.submit(write_hdr, request)
                            if holds and request.movement is not None:
                                held, held_at = HoldRelease(request.project, request.epoch, request.index, field), now
                            elif holds:
                                held = None  # a reset press lets go inside the write
                            rest = pending_values.get(field)
                            previews.sent(field, request.movement, rest.movement if rest else 0)
                if (active and color is not None and hasattr(linux_hdr, "probe") and hdr_job is None
                        and pending_hdr_open is None and not pending_values and "kb" in layout.connected
                        and layout.page == "color" and color.scan_due(now)):
                    scan = HdrOpen(active_project, layout.feedback_epoch, now, "linux-fx")
                    hdr_job = scan, hdr_writer.submit(linux_hdr.probe, scan, lambda s=scan: hdr_current(s),
                                                      layout.preferences.ofx_auto or color.fx_bank is not None,
                                                      layout.preferences.palette_follow)
                if (auto_ofx and active and layout.preferences.ofx_auto and hdr_job is None
                        and pending_hdr_open is None and not pending_values and layout.page == "color"
                        and not layout.mf_pending and held is None
                        and {"kb", "bt"} <= layout.connected and layout.offset_hop is None
                        and not layout.is_transitioning(now)):
                    tick, idle = last_input()
                    if fx_auto.due(now, tick, idle):
                        pending_hdr_open = HdrOpen(active_project, layout.feedback_epoch, now, FX_AUTO)
                if (auto_ofx and active and layout.preferences.palette_follow != "off" and hdr_job is None
                        and pending_hdr_open is None and not pending_values and held is None
                        and layout.page == "color" and {"kb", "bt"} <= layout.connected
                        and layout.offset_hop is None and not layout.is_transitioning(now)):
                    tick, idle = last_input()
                    if palette_watch.due(now, tick, idle):
                        pending_hdr_open = HdrOpen(active_project, layout.feedback_epoch, now, PALETTE_LOOK)
                if sample is not None and sample.done():
                    if active and sample_epoch == layout.feedback_epoch:
                        values = sample.result()
                        layout.readouts.update(values, sample_time)
                        if trace and values:
                            log("VALUES " + " ".join(f"{field}={value:f}" for field, value in values.items()))
                    sample = None
                if getattr(getattr(layout, "preferences", None), "labels_only", False):
                    # Labels only: no readout samples at all, and the readout helper doesn't stay running.
                    if sample is None and read_worker is not None and read_worker.process is not None:
                        read_worker.close()
                # Knob writes report their own value; readout samples wait so both don't query Resolve at once.
                elif (reader and active and sample is None and now >= next_readback
                        and hdr_job is None and not pending_values and held is None
                        and not (palette_watch.lit and HDR_BUTTON in palette_watch.lit)):
                    # (Primaries readouts can't be read while HDR has the palette slot.)
                    fields = layout.readouts.pending(now)
                    if fields:
                        sample_epoch, sample_time = layout.feedback_epoch, now
                        sample = sampler.submit(read_control_values, reader, readback_title, fields, read_worker)
                        next_readback = now + (READBACK_INTERVAL if read_worker is None else WORKER_READBACK_INTERVAL)
                if not linux_windows:
                    report_event = next_report(0.01)
                    if report_event is not None:
                        if (tray is not None and tray.hub_handoff is not None) or not poll():
                            break
                        update_session(time.monotonic())
                if report_event is None:
                    if playback:
                        playback.repeat(time.monotonic())
                    continue
                timestamp, name, report = report_event
                now = time.monotonic()
                if not workers.report_is_current(timestamp, name, module_sessions):
                    continue
                if input_filter is not None:
                    report = input_filter(name, report, module_sessions[name], now - timestamp)
                    if report is None:
                        break
                if capture_one is not None and capture_one.focus is not None:
                    layout.release_mouse()
                    capture_one.input(name, report, timestamp, now)
                    # Keep only the physical button baseline for Resolve's next foreground session.
                    layout.buttons[name] = report["buttons"]
                    continue
                timely = now - timestamp <= INPUT_LIFETIME
                fresh = timely and (not layout.active or timestamp >= focus_since)
                if (edit is not None and layout.page == "edit" and name == "mf"
                        and len(report["deltas"]) >= 3 and report["deltas"][2]):
                    fresh = fresh and now - timestamp <= JOG_LIFETIME
                if edit is not None and layout.page == "edit" and name == "tk":
                    lifetime = REFRAME_LIFETIME if layout.tk_preset else JUMP_LIFETIME
                    fresh = fresh and now - timestamp <= lifetime
                if edit is not None and layout.page == "edit" and name == "kb":
                    fresh = fresh and now - timestamp <= REFRAME_LIFETIME
                settings = getattr(tray, "settings_window", None) if tray is not None else None
                if settings is not None and timely and settings.wants_presses():
                    layout.release_mouse()
                    if playback:
                        playback.clear()
                        assigned_keys.clear()
                    # Settings is open on Assignments: a press selects that control there instead of acting.
                    pressed = report["buttons"] & ~layout.buttons.get(name, 0)
                    for bit in range(32):
                        if pressed >> bit & 1:
                            settings.panel_pressed(name, bit)
                    layout.buttons[name] = report["buttons"]
                    continue
                screens.report(name, report, now, timely)
                if trace and (any(report["deltas"]) or report["buttons"] != layout.buttons.get(name, 0)):
                    state = "paused" if not layout.active else "active" if fresh else "stale"
                    log(f"INPUT {name} {report['buttons']:#x} {report['deltas']} {state}")
                layout.input(name, report, now, fresh, captured_at=timestamp)
                if playback and playback.repeat_key is not None and workers.input.empty():
                    playback.repeat(time.monotonic())
        finally:
            layout.release_mouse()
            if playback:
                playback.clear()
                assigned_keys.clear()
            if host is None or host.ready:
                try:
                    layout.set_active(False, time.monotonic())
                except OSError:
                    pass
            workers.drain()


def stop_condition(args):
    deadline = None if args.seconds is None else time.monotonic() + args.seconds

    def stopping():
        return ((deadline is not None and time.monotonic() >= deadline)
                or (args.stop_file is not None and args.stop_file.exists()))

    return stopping


def run_bridge(args, reader, *, tray=None, should_stop=None, listener_factory=None,
               workers_factory=PanelWorkers, linux_windows=None, script_edit=False, remote_port=None,
               play_intro=True):
    if (script_edit or remote_port is not None) and not linux_windows:
        raise ValueError("The Linux preview requires verified desktop focus")
    if remote_port is not None:
        from element_linux_remote import open_listener as open_remote_listener
        listener_factory = listener_factory or partial(open_remote_listener, remote_port)
    should_stop = should_stop or stop_condition(args)
    path = getattr(args, "settings_file", None) or settings_path()
    preferences = tray.preferences() if tray else load_preferences(path)
    preferences = replace(
        preferences,
        mf_color_offset=preferences.mf_color_offset if args.mf_color_offset is None else args.mf_color_offset,
        offset_speed=preferences.offset_speed if args.offset_speed is None else float(args.offset_speed),
    )
    capture_mode = "stock" if getattr(args, "capture_one_stock", False) else (
        "bridge" if getattr(args, "capture_one", False) else preferences.capture_mode)
    if args.stock_layout or linux_windows:
        capture_mode = "off"

    def stopping():
        return should_stop() or (tray is not None and tray.hub_handoff is not None)

    with ExitStack() as resources:
        linux_transport = None
        linux_hdr = None
        if sys.platform.startswith("linux") and linux_windows and (script_edit or remote_port is not None):
            try:
                from element_linux_transport import X11Transport
                linux_transport = X11Transport()
            except (ImportError, OSError) as exc:
                if args.trace:
                    log(f"Mf transport unavailable: {exc}")
            else:
                resources.callback(linux_transport.close)
            if remote_port is not None:
                from element_linux_palette import LinuxColor
                linux_hdr = LinuxColor()
                resources.callback(linux_hdr.close)
        listener = None if script_edit else (listener_factory or open_listener)()
        if listener is not None:
            resources.enter_context(listener)
        elif not script_edit:
            return 0
        if should_stop():
            return 0
        if tray:
            tray.preferences = lambda: preferences
        if listener is not None and (not args.stock_layout or tray):
            listener.settimeout(0.05)
        capture_one = None
        stock_hub = None
        if capture_mode == "stock":
            from element_capture_one_stock import CaptureOneStock
            from tangent_managed import CaptureOneHub
            stock_hub = resources.enter_context(CaptureOneHub(listener, log=log))
            capture_one = CaptureOneStock(stock_hub, layout=args.capture_one_layout)
        elif capture_mode == "bridge":
            from element_capture_one import CaptureOneSession
            capture_worker = resources.enter_context(ThreadPoolExecutor(max_workers=1))
            capture_one = CaptureOneSession(capture_worker, layout=args.capture_one_layout)
            listener.settimeout(0.01)
        options = {}
        if getattr(args, "display_preview", False):
            options["open_panel"] = partial(ElementPanel, auto_ripple=True,
                                            write_interval_ms=args.display_pause, partial_rows=args.display_partial)
        workers = resources.enter_context(workers_factory(log=log, **options))
        screens = PanelScreens(workers.display, workers.panel_names,
                               enabled=not args.stock_layout and preferences.screensaver,
                               trace=log if args.trace else None,
                               prioritize_live=not args.stock_layout,
                               animate=partial(workers.display, partial=True),
                               define_glyph=getattr(workers, "glyph", None))
        screens.apply_preferences(preferences, time.monotonic())
        if capture_one is not None:
            capture_one.apply_preferences(preferences, time.monotonic())
        preferences_unsaved = False
        applied_preferences = None
        active_devices = None
        routed_preferences = preferences
        warp_masks = {}
        warp_buttons = {}

        def apply_preferences(changes, now):
            nonlocal preferences, preferences_unsaved
            updated = apply_changes(preferences, changes)
            if updated == preferences and not preferences_unsaved:
                return True
            screens.apply_preferences(updated, now)
            if updated.screensaver != preferences.screensaver:
                screens.set_enabled(not args.stock_layout and updated.screensaver, now)
            preferences = updated
            try:
                save_preferences(path, preferences)
            except OSError as error:
                preferences_unsaved = True
                log(f"Could not save settings. {error}")
                return False
            preferences_unsaved = False
            return True

        def toggle_screensaver(now):
            enabled = not preferences.screensaver
            message = "Screensaver on" if enabled else "Screensaver off"
            if not apply_preferences({"screensaver": enabled}, now):
                message += " (this session)"
            log(message)
            return message

        def update_preferences(now):
            nonlocal applied_preferences, active_devices, routed_preferences, warp_masks
            if tray:
                while True:
                    try:
                        name, value = tray.commands.get_nowait()
                    except Empty:
                        break
                    if name == "preferences":
                        changes, completed = value
                        saved = apply_preferences(changes, now)
                        completed(preferences, saved)
                    elif name == "brand_preview":
                        # Settings' Test button: the name as typed, before it is saved.
                        options, replay = value
                        screens.preview_brand(options, now, replay)
                    else:
                        apply_preferences({name: value}, now)
            devices = workers.devices()
            if devices != active_devices or preferences != applied_preferences:
                active_devices, applied_preferences = devices, preferences
                routed_preferences = trackball_preferences(preferences, devices)
                if tray:
                    tray.devices = devices
                    if not args.stock_layout and not linux_windows:
                        warp_masks = warp_button_masks(preferences.assignments)
                if capture_one is not None:
                    capture_one.apply_preferences(routed_preferences, now, ripple="ripple" in devices)
            return routed_preferences

        calibration_held = {}

        def filter_panel_input(name, report, session, age):
            current = report["buttons"]
            previous_session, previous = warp_buttons.get(name, (None, 0))
            warp_buttons[name] = session, current
            panel = "ripple" if name == "tk" and "ripple" in active_devices else name
            settings = getattr(tray, "settings_window", None)
            calibration = getattr(settings, "calibration", None)
            captured = time.monotonic() - age
            if calibration is not None or captured <= getattr(settings, "calibration_end", 0):
                if calibration is not None and 0 <= age <= 0.25:
                    calibration.feed(panel, report, session, captured)
                calibration_held[name] = session, current
                # A None return means handoff to Hub. Send a neutral report
                # instead, including releases for buttons held before opening.
                return {**report, "buttons": 0, "deltas": (0,) * len(report["deltas"])}
            if name in calibration_held:
                old_session, held = calibration_held.pop(name)
                if old_session == session and held & current:
                    calibration_held[name] = session, held & current
                    current &= ~held
                    report = {**report, "buttons": current}
            mask = warp_masks.get(panel, 0)
            if not current & mask:
                return report
            if previous_session != session:
                previous = 0  # The worker already suppressed buttons held at USB connect.
            if current & mask & ~previous and age <= WARP_BUTTON_LIFETIME and tray.request_hub_handoff():
                return None
            return {**report, "buttons": current & ~mask}

        input_filter = filter_panel_input if tray and not args.stock_layout else None
        screens.waiting(time.monotonic(), play_intro=play_intro)

        def serve_local_edit(stop, *, waiting_for_color=False):
            serve(None, workers, screens, None, None, preferences.offset_speed, False, args.trace, stop,
                  toggle_screensaver, follow_project=True, edit_markers=True,
                  update_preferences=update_preferences, linux_windows=linux_windows, script_edit=True,
                  waiting_for_color=waiting_for_color, linux_transport=linux_transport,
                  tray=tray, input_filter=input_filter)

        if script_edit:
            log("Edit via Local scripting. Open an Edit timeline in Resolve Studio.")
            serve_local_edit(stopping)
            return 0
        if remote_port is not None:
            from element_linux_focus import windows_for_peer

            log(f"Edit uses Local scripting. Color Remote Panel listens on 127.0.0.1:{remote_port}.")
            listener.setblocking(False)
            pending = None

            def accepted_remote_or_stopping():
                nonlocal pending
                if stopping():
                    return True
                try:
                    connection, _ = listener.accept()
                except BlockingIOError:
                    return False
                try:
                    windows = windows_for_peer(connection, linux_windows)
                except OSError:
                    windows = None
                if windows is None:
                    connection.close()
                    log("Ignoring connection. Its owner could not be verified as local Resolve.")
                    return False
                pending = connection, windows
                return True

            try:
                while not stopping() and not workers.stop.is_set():
                    serve_local_edit(accepted_remote_or_stopping, waiting_for_color=True)
                    if pending is None:
                        break
                    connection, windows = pending
                    pending = None
                    with connection:
                        if stopping():
                            break
                        log("Remote Panel connected to a verified Resolve process.")
                        try:
                            serve(connection, workers, screens, None, None, preferences.offset_speed, False,
                                  args.trace, stopping, toggle_screensaver, follow_project=True,
                                  edit_markers=True, update_preferences=update_preferences, linux_windows=windows,
                                  remote_panel=True, linux_transport=linux_transport, linux_hdr=linux_hdr,
                                  tray=tray, input_filter=input_filter)
                        except (OSError, ValueError) as error:
                            log(f"Remote Panel session ended: {error}")
                    if not stopping():
                        log("Remote Panel disconnected. Edit remains available through Local scripting.")
            finally:
                if pending is not None:
                    pending[0].close()
            return 0
        log("LISTEN 127.0.0.1:64246. Waiting for Resolve or Capture One." if stock_hub
            else "LISTEN 127.0.0.1:64246. Waiting for Resolve.")
        if tray:
            tray.hub_handoff = None
            tray.ready = True
        while not stopping() and not workers.stop.is_set():
            now = time.monotonic()
            update_preferences(now)
            sessions = workers.sessions()
            if capture_one is not None and capture_one.update(now, sessions):
                for _ in range(workers.input.maxsize):
                    try:
                        timestamp, name, report = workers.input.get_nowait()
                    except Empty:
                        break
                    if workers.report_is_current(timestamp, name, sessions):
                        if input_filter is not None:
                            report = input_filter(name, report, sessions[name], time.monotonic() - timestamp)
                            if report is None:
                                break
                        capture_one.input(name, report, timestamp, now)
                screens.override(capture_one.rows(now), now)
                if tray:
                    tray.status = capture_one.status_title if capture_one.snapshot else capture_one.status
            else:
                screens.override(None, now)
                workers.drain(screens, lifetime=INPUT_LIFETIME, input_filter=input_filter)
                if tray:
                    tray.status = "Waiting for Resolve or Capture One" if stock_hub else "Waiting for Resolve"
            if stopping():
                break
            screens.advance(now)
            if stock_hub:
                connection = stock_hub.take_resolve()
                if connection is None:
                    workers.stop.wait(0.01)
                    continue
                stock_hub.resolve_active = True
            else:
                try:
                    connection, _ = listener.accept()
                except socket.timeout:
                    continue
            with connection:
                try:
                    windows = None
                    if linux_windows:
                        from element_linux_focus import windows_for_peer
                        windows = windows_for_peer(connection, linux_windows)
                        if windows is None:
                            log("Ignoring connection. Its owner could not be verified as local Resolve.")
                            continue
                    serve(connection, workers, screens, reader, args.window_title, preferences.offset_speed,
                          args.stock_layout, args.trace, stopping,
                          toggle_screensaver if not args.stock_layout else None,
                          follow_project=args.follow_project, mf_color_offset=preferences.mf_color_offset,
                          edit_markers=True, update_preferences=update_preferences, tray=tray,
                          capture_one=capture_one, announced=stock_hub is not None, linux_windows=windows,
                          input_filter=input_filter)
                except (OSError, ValueError) as error:
                    log(f"Resolve session ended: {error}")
                finally:
                    if stock_hub:
                        stock_hub.resolve_active = False
            if not stopping():
                if tray:
                    tray.status = "Waiting for Resolve"
                screens.waiting(time.monotonic())
    return 0


def run_tray_session(args, reader, tray_factory):
    path = args.settings_file or settings_path()
    stop = stop_condition(args)
    with tray_factory(lambda: load_preferences(path), stock=args.stock_layout) as tray:
        log(f"{APP_NAME} tray ready. Python {sys.version.split()[0]}")

        def exiting():
            return tray.exiting.is_set() or stop()

        def acquire_listener():
            while not exiting():
                try:
                    return open_listener()
                except OSError as error:
                    # WinSock can report WSAEACCES when an exclusive listener owns the port.
                    if error.errno != errno.EADDRINUSE and getattr(error, "winerror", None) not in (10013, 10048):
                        raise
                    tray.status = "Connection busy. Close Tangent Hub or the other copy of Nudge."
                    tray.exiting.wait(0.25)
            return None

        first_launch = True
        while not exiting():
            run_bridge(args, reader, tray=tray, should_stop=exiting, listener_factory=acquire_listener,
                       play_intro=first_launch)
            first_launch = False
            hub = tray.hub_handoff
            if exiting() or hub is None:
                break

            # The bridge has closed its Resolve session, listener and USB handles.
            tray.devices = frozenset()
            tray.status = "Starting Tangent Hub"
            try:
                process = subprocess.Popen([str(hub)], cwd=hub.parent, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as error:
                tray.handoff_error = "Tangent Hub could not start"
                log(f"{tray.handoff_error}. {error}")
            else:
                tray.status = "Tangent Hub active. Quit it to resume Nudge."
                while not exiting() and process.poll() is None:
                    tray.exiting.wait(0.25)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    project = parser.add_mutually_exclusive_group(required=True)
    project.add_argument("--window-title", help="Exact title of the foreground Resolve project")
    project.add_argument("--follow-project", action="store_true", help="Follow projects in the foreground Resolve window")
    parser.add_argument("--reader", type=Path, help="Override the default Release build of ResolveOffsetFeedback.exe")
    parser.add_argument("--offset-speed", type=parse_speed, help=f"Override saved Offset speed (default {DEFAULT_OFFSET_SPEED:g})")
    parser.add_argument("--mf-color-offset", action=argparse.BooleanOptionalAction, help="Override saved Mf ball mapping")
    parser.add_argument("--stock-layout", action="store_true", help="Pass through the native controls and OLEDs")
    capture_mode = parser.add_mutually_exclusive_group()
    capture_mode.add_argument("--capture-one-stock", action="store_true",
                              help="Use the Tangent connection in a normal Capture One launch")
    capture_mode.add_argument("--capture-one", action="store_true",
                              help="Use the Spektrafilm-hosted Capture One bridge")
    parser.add_argument("--capture-one-layout", type=Path, help="Override the Capture One Kb banks from JSON")
    parser.add_argument("--tray", action="store_true", help=f"Show the {APP_NAME} notification-area icon")
    parser.add_argument("--trace", action="store_true", help="Print OLED activity, raw motion and verified values")
    parser.add_argument("--display-preview", action="store_true", help="Enable experimental OLED write options")
    parser.add_argument("--display-pause", type=int, choices=DISPLAY_INTERVALS_MS, default=DISPLAY_INTERVALS_MS[0],
                        help="Pause after each OLED row in the display preview. 0 lets the panel set the pace")
    parser.add_argument("--display-partial", action="store_true", help="Test changed-character writes in the display preview")
    parser.add_argument("--settings-file", type=Path, help="Use a separate Nudge preferences file")
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--seconds", type=float, help="Exit after this many seconds")
    args = parser.parse_args(argv)
    if not args.capture_one_stock and os.environ.get("PANEL_BEATER_CAPTURE_ONE") == "1":
        args.capture_one = True
    if sys.platform != "win32":
        parser.error(f"{APP_NAME} requires Windows HID")
    if args.mf_color_offset and args.stock_layout:
        parser.error(f"--mf-color-offset requires the {APP_NAME} layout")
    if args.stock_layout and args.capture_one_stock:
        parser.error(f"--capture-one-stock requires the {APP_NAME} layout")
    if args.seconds is not None and not 0 < args.seconds <= 3600:
        parser.error("--seconds must be greater than zero and at most 3600")
    if not args.display_preview and (args.display_partial or args.display_pause != DISPLAY_INTERVALS_MS[0]):
        parser.error("Choose --display-preview to change the OLED write mode")
    if args.stop_file and args.stop_file.exists():
        parser.error("Remove the existing stop marker before starting")
    reader_path = None if args.stock_layout else args.reader or DEFAULT_READER
    if args.tray:
        from element_tray import Tray, show_error
        try:
            if reader_path and not reader_path.is_file():
                raise OSError(f"{APP_NAME} could not find its Resolve feedback helper.")
            path = (args.settings_file or settings_path()).with_name("panel-beater.log")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as status, redirect_stdout(status), redirect_stderr(status):
                factory = partial(Tray, catalogue_path=path.with_name("ofx-layouts.json"))
                return run_tray_session(args, str(reader_path.resolve()) if reader_path else None, factory)
        except (OSError, ValueError) as error:
            show_error(error)
            return 1
    if reader_path and not reader_path.is_file():
        parser.error("Build the Offset feedback helper in Release or supply its executable with --reader")
    try:
        return run_bridge(args, str(reader_path.resolve()) if reader_path else None)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

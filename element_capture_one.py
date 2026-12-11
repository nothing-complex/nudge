"""Foreground Capture One banks using the existing Element hardware workers."""

import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
import json
import math
from pathlib import Path
import struct
import time

from element_focus import CAPTURE_ONE_VERSIONS, CaptureOneForeground
from element_hid import bind
from element_layout import grid, line
from element_motion import MotionControls
from element_assignments import DIALS, OFF, groups, selected
from element_settings import Preferences, value_hold


PROTOCOL = 1
MAX_FRAME = 16384
INPUT_AGE = 0.18
POLL_INTERVAL = 0.10
READOUT_SECONDS = 4
FRAME_LENGTH = struct.Struct("<I")
HEADINGS = ("Exposure", "3-Way", "Skin Tone", "Geometry")

EXPOSURE = ("exposure", "contrast", "brightness", "temperature", "tint", "saturation",
            "hdr.high", "hdr.shadow", "hdr.white", "clarity", "structure", "hdr.black")
SKIN = ("skin.hue", "skin.sat", "skin.light", "skin.uniform_h", "skin.uniform_s", "skin.uniform_l",
        "skin.smooth", "skin.hue_low", "skin.hue_high", "skin.reference_h", "skin.reference_s", "skin.reference_l")
REFERENCE = ("skin.reference_h", "skin.reference_s", "skin.reference_l")
PICKER = ("skin.aim_x", "skin.aim_y")
GEOMETRY = ("angle", "keystone.v", "keystone.h", "keystone.amount", "keystone.aspect", "dehaze",
            "curve.x", "curve.y")
THREE_WAY = ("shadow.x", "shadow.y", "shadow.l", "mid.x", "mid.y", "mid.l", "high.x", "high.y", "high.l")
TK_RESETS = {1: THREE_WAY[0:2], 2: THREE_WAY[2:3], 3: THREE_WAY[3:5],
             4: THREE_WAY[5:6], 5: THREE_WAY[6:8], 6: THREE_WAY[8:9]}
KNOWN = frozenset((*EXPOSURE, *SKIN, *GEOMETRY, *THREE_WAY, "master.x", "master.y"))
FILM_FIRST = (
    "film.film-exposure", "film.print-exposure", "film.Strength", "film.film-gamma",
    "film.film-push-pull", "film.print-gamma", "film.cyan-filter", "film.magenta-filter",
    "film.yellow-filter", "film.halation-amount", "film.scatter-amount", "film.grain-amount",
)
LABELS = {
    "temperature": "Temp", "brightness": "Bright", "saturation": "Sat",
    "hdr.high": "High HDR", "hdr.shadow": "Shadow HDR", "hdr.white": "Whites", "hdr.black": "Blacks",
    "skin.hue": "Hue Amt", "skin.sat": "Sat Amt", "skin.light": "Light Amt", "skin.smooth": "Smooth",
    "skin.uniform_h": "Hue Unity", "skin.uniform_s": "Sat Unity", "skin.uniform_l": "Lum Unity",
    "skin.reference_h": "Ref Hue", "skin.reference_s": "Ref Sat", "skin.reference_l": "Ref Light",
    "skin.hue_low": "Hue Low", "skin.hue_high": "Hue High", "skin.aim_x": "Aim X", "skin.aim_y": "Aim Y",
    "curve.x": "Curve In", "curve.y": "Curve Out",
    "keystone.v": "Key Vert", "keystone.h": "Key Horiz",
    "keystone.aspect": "Key Aspect", "keystone.amount": "Key Amount",
    "film.film-exposure": "Film Exp", "film.print-exposure": "Print Exp", "film.film-gamma": "Film Gamma",
    "film.print-gamma": "Print Gam", "film.film-push-pull": "Push Pull",
    "film.halation-amount": "Halation", "film.scatter-amount": "Scatter",
}
ACTION_BUTTONS = {5: ("skin.open", "Skin Tab"), 6: ("skin.pick", "Pick Skin"),
                  7: ("skin.preview", "Show Range"), 9: ("dehaze.pick", "Shadow Pick")}
SKIN_BUTTONS = {0: ("skin.sample", "Sample"), 1: ("skin.cancel", "Cancel Aim")}
HISTORY_BUTTONS = {6: ("undo", "Undo"), 7: ("redo", "Redo")}


def label(control):
    return LABELS.get(control, control.removeprefix("film.").replace("-", " ").title())[:10]


def mapped_slots(path, defaults=None, allowed=KNOWN):
    banks = dict(zip(HEADINGS, (EXPOSURE, EXPOSURE, SKIN, GEOMETRY))) if defaults is None else defaults.copy()
    if path is None:
        return banks
    custom = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(custom, dict):
        raise ValueError("Capture One layout must be a JSON object keyed by bank.")
    for bank, slots in custom.items():
        if (bank not in banks or not isinstance(slots, list) or len(slots) > 12
                or any(item is not None and (not isinstance(item, str) or item not in allowed) for item in slots)):
            raise ValueError(f"Invalid Capture One Kb layout for {bank}.")
        banks[bank] = tuple(slots)
    return banks


class CaptureOnePipe:
    def __init__(self):
        import _winapi

        self.api = _winapi
        self.server_pid = bind(ct.WinDLL("kernel32", use_last_error=True),
                               "GetNamedPipeServerProcessId", wt.BOOL, wt.HANDLE, ct.POINTER(wt.ULONG))

    def __call__(self, process_id, request):
        api = self.api
        path = rf"\\.\pipe\PanelBeater.CaptureOne.v1.{process_id}"
        handle = api.CreateFile(path, 0xC0000000, 0, 0, 3, api.FILE_FLAG_OVERLAPPED, 0)
        deadline = time.monotonic() + 0.28
        try:
            pid = wt.ULONG()
            if not self.server_pid(handle, ct.byref(pid)) or pid.value != process_id:
                raise ValueError("Capture One bridge process does not match")
            payload = json.dumps(request, allow_nan=False, separators=(",", ":")).encode()
            if len(payload) > MAX_FRAME:
                raise ValueError("Capture One bridge request is too large")
            frame = FRAME_LENGTH.pack(len(payload)) + payload
            operation, _ = api.WriteFile(handle, frame, True)
            if self.finish(operation, deadline) != len(frame):
                raise OSError("Incomplete Capture One bridge write")
            length, = FRAME_LENGTH.unpack(self.read(handle, FRAME_LENGTH.size, deadline))
            if not 2 <= length <= MAX_FRAME:
                raise ValueError("Invalid Capture One bridge frame")
            result = json.loads(self.read(handle, length, deadline))
            operation, _ = api.WriteFile(handle, b"\x01", True)
            self.finish(operation, deadline)
            return result
        finally:
            api.CloseHandle(handle)

    def finish(self, operation, deadline):
        api = self.api
        remaining = max(0, math.ceil((deadline - time.monotonic()) * 1000))
        if api.WaitForSingleObject(operation.event, remaining) != api.WAIT_OBJECT_0:
            operation.cancel()
            operation.GetOverlappedResult(True)
            raise TimeoutError("Capture One bridge timed out")
        count, error = operation.GetOverlappedResult(True)
        if error:
            raise OSError(error, "Capture One bridge transfer failed")
        return count

    def read(self, handle, count, deadline):
        chunks = bytearray()
        while len(chunks) < count:
            operation, _ = self.api.ReadFile(handle, count - len(chunks), True)
            if not self.finish(operation, deadline):
                raise OSError("Capture One bridge disconnected")
            chunks.extend(operation.getbuffer())
        return chunks


@dataclass(frozen=True)
class Snapshot:
    route: str
    token: str
    values: dict
    resets: frozenset
    actions: frozenset

    @staticmethod
    def parse(result):
        if (not isinstance(result, dict) or result.get("version") != PROTOCOL or result.get("status") != "ok"
                or result.get("route") not in ("capture-one", "film")
                or not isinstance(result.get("context"), str) or len(result["context"]) != 32
                or not isinstance(result.get("controls"), dict) or not isinstance(result.get("actions"), list)):
            return None
        controls = {
            key: field for key, field in result["controls"].items()
            if isinstance(field, dict) and isinstance(field.get("value"), (int, float))
            and abs(field["value"]) <= 1e12 and math.isfinite(field["value"])
            and (key in KNOWN or key in PICKER or key.startswith("film."))
        }
        return Snapshot(result["route"], result["context"],
                        {key: field["value"] for key, field in controls.items()},
                        frozenset(key for key, field in controls.items() if field.get("canReset") is True),
                        frozenset(item for item in result["actions"] if isinstance(item, str)))


class CaptureOneLayout:
    customize = False
    tool_buttons = ACTION_BUTTONS
    mf_buttons = HISTORY_BUTTONS
    skin_buttons = SKIN_BUTTONS
    skin_axes = (
        (*PICKER, None),
        REFERENCE,
    )
    status_title = "Capture One"

    def __init__(self, banks, foreground):
        self.foreground = foreground if foreground is not None else CaptureOneForeground()
        self.banks = banks
        self.focus = None
        self.snapshot = None
        self.bank = "Exposure"
        self.film_page = 0
        self.film_order = list(FILM_FIRST)
        self.pending = []
        self.feedback = {}
        self.buttons = {}
        self.sessions = {}
        self.generation = 0
        self.fresh_since = 0
        self.status = "Waiting for bridge"
        self.motion_controls = MotionControls("capture")
        self.feedback_hold = READOUT_SECONDS
        self.fine_multiplier = Preferences().capture_fine
        self.assignments = {}
        self.wheel_panel = "tk"

    def apply_preferences(self, preferences, now, *, ripple=False):
        wheel_panel = "ripple" if ripple else "tk"
        assignments = preferences.assignments if self.customize else {}
        changed_motion = self.motion_controls.apply_preferences(preferences)
        if (changed_motion or self.fine_multiplier != preferences.capture_fine
                or self.assignments != assignments or self.wheel_panel != wheel_panel):
            self.clear(now)
        if self.feedback_hold != value_hold(preferences):
            self.feedback.clear()
        self.feedback_hold = value_hold(preferences)
        self.fine_multiplier = preferences.capture_fine
        self.assignments = assignments
        self.wheel_panel = wheel_panel

    def clear(self, now):
        self.generation += 1
        self.fresh_since = now
        self.pending.clear()
        self.feedback.clear()
        self.buttons.clear()
        self.motion_controls.clear()

    def film_controls(self):
        if not self.snapshot or self.snapshot.route != "film":
            return ()
        return self.film_order

    def knobs(self):
        if self.snapshot and self.snapshot.route == "film":
            film_controls = self.film_controls()
            page = min(self.film_page, (len(film_controls) - 1) // 12)
            return film_controls[page * 12:page * 12 + 12]
        if self.has_custom("kb", self.bank):
            defaults = tuple(self.banks[self.bank])
            return self.remap("kb", self.bank, defaults + (None,) * (12 - len(defaults)))
        return self.banks[self.bank]

    def has_custom(self, panel, group):
        return self.assignments and any(
            self.assignment(panel, group, index) for index in groups()["Capture One", panel, group].slots)

    def assignment(self, panel, group, index):
        return selected(self.assignments, "Capture One", panel, group, index)

    def remap(self, panel, group, controls):
        return tuple(None if action == OFF else action or original
                     for index, original in enumerate(controls)
                     for action in (self.assignment(panel, group, index),))

    def wheel_controls(self):
        return self.remap(self.wheel_panel, "Dials" if self.wheel_panel == "ripple" else "Rings", THREE_WAY)

    def button_actions(self, panel, defaults):
        if not self.has_custom(panel, "Buttons"):
            return defaults
        group = groups()["Capture One", panel, "Buttons"]
        return {index: (action, group.name(action)) for index in group.slots
                if (action := group.configured(self.assignments, index)) != OFF}

    def queue(self, timestamp, key, delta=0, reset=False):
        if not self.snapshot or key is None:
            return
        snap = self.snapshot
        if reset and key not in snap.resets and key not in snap.actions:
            return
        if not reset and key not in snap.values:
            return
        if delta and self.pending:
            when, last = self.pending[-1]
            if last["id"] == key and not last["reset"] and timestamp - when <= INPUT_AGE:
                last["delta"] = max(-128, min(128, last["delta"] + delta))
                return
        if len(self.pending) < 12:
            self.pending.append((timestamp, {"id": key, "delta": max(-128, min(128, delta)), "reset": reset}))

    def input(self, name, report, timestamp, now):
        if not self.focus or timestamp < self.fresh_since or now - timestamp > INPUT_AGE:
            return
        buttons = report["buttons"]
        pressed = buttons & ~self.buttons.get(name, buttons)
        self.buttons[name] = buttons
        film = self.snapshot and self.snapshot.route == "film"
        if name == "bt" and not film:
            banks = {i: ("bank:" + name, name) for i, name in enumerate(self.banks)}
            for index, (action, _) in self.button_actions("bt", {**banks, **self.tool_buttons}).items():
                if not action.startswith("bank:"):
                    continue
                if pressed & (1 << index):
                    self.bank = action[5:]
                    self.clear(now)
                    return
        if not self.snapshot:
            return
        if (name == "kb" and film and pressed & ((1 << 12) | (1 << 13))):
            step = -1 if pressed & (1 << 12) else 1
            self.film_page = (self.film_page + step) % ((len(self.film_controls()) + 11) // 12)
            self.clear(now)
            return
        if name == "kb":
            controls = self.knobs()
        elif name == "tk" and not film:
            controls = self.wheel_controls()
        elif name == "mf" and not film:
            controls = ("master.x", "master.y", "exposure") if self.bank == "3-Way" else (None, None, "exposure")
            if self.bank == "Skin Tone":
                controls = self.skin_axes[0 if "skin.sample" in self.snapshot.actions else 1]
            controls = self.remap("mf", self.bank + " ring", controls)
        else:
            controls = ()
        fine = name == "kb" and not film and buttons & (1 << 12)
        for index, (key, delta) in enumerate(zip(controls, report["deltas"])):
            if delta:
                delta = self.motion_controls.move(name, index, delta, timestamp)
                if delta:
                    self.queue(timestamp, key, delta * self.fine_multiplier if fine else delta)
        if name == "kb":
            for index, key in enumerate(controls):
                if pressed & (1 << index):
                    self.queue(timestamp, key, reset=True)
        if name == "tk" and not film:
            for index, keys in TK_RESETS.items():
                if pressed & (1 << index):
                    target = self.assignment(self.wheel_panel, "Reset buttons", index)
                    if target == OFF:
                        continue
                    if target:
                        keys = TK_RESETS[int(target)]
                    destinations = dict(zip(THREE_WAY, controls))
                    for key in keys:
                        self.queue(timestamp, destinations[key], reset=True)
        if name == "bt" and not film:
            for index, (key, _) in self.button_actions("bt", self.tool_buttons).items():
                if pressed & (1 << index):
                    if key != "skin.pick" or self.bank == "Skin Tone":
                        self.queue(timestamp, key, reset=True)
        if name == "mf":
            actions = self.button_actions("mf", self.mf_buttons).copy()
            if self.bank == "Skin Tone" and not film:
                actions.update(self.skin_buttons)
            for index, (key, _) in actions.items():
                if pressed & (1 << index) and (key != "skin.pick" or self.bank == "Skin Tone"):
                    self.queue(timestamp, key, reset=True)

    def control_label(self, key):
        return label(key)

    def rows(self, now):
        snap = self.snapshot
        if not snap:
            return {(name, display, row): line(text)
                    for name, display in (("bt", 0), ("kb", 0), ("tk", 0), ("mf", 0), ("mf", 1))
                    for row, text in enumerate((self.status_title, self.status))}

        def face(key):
            if key not in snap.values:
                return self.control_label(key)[:9] + "*" if key else ""
            return f"{snap.values[key]:.6g}" if self.feedback.get(key, 0) > now else self.control_label(key)

        film = snap.route == "film"
        controls = self.knobs()
        heading = "Spektrafilm" if film else self.bank
        bt_labels = [None] * 12
        if not film:
            banks = {i: ("bank:" + name, name) for i, name in enumerate(self.banks)}
            for index, (key, title) in self.button_actions("bt", {**banks, **self.tool_buttons}).items():
                available = key.startswith("bank:") or (key in snap.actions and (
                    key != "skin.pick" or self.bank == "Skin Tone"))
                bt_labels[index] = title.removeprefix("Bank · ") if available else title[:9] + "*"
        rows = {("bt", 0, 0): line(self.status_title + " / " + heading),
                ("kb", 0, 0): line(heading + (" | A/B pages" if film else " | * unavailable"))}
        mf_labels = [None] * 12
        for index, (key, title) in self.button_actions("mf", self.mf_buttons).items():
            mf_labels[index] = title if key in snap.actions else title + "*"
        if self.bank == "Skin Tone" and not film and "skin.sample" in snap.actions:
            for index, (_, title) in self.skin_buttons.items():
                mf_labels[index] = title
        rows.update({("mf", 0, index): value for index, value in enumerate(grid(mf_labels), 1)})
        rows.update({("bt", 0, index): value for index, value in enumerate(grid(bt_labels), 1)})
        rows.update({("kb", 0, index): value for index, value in enumerate(grid([face(key) for key in controls]), 1)})
        if film:
            rows["mf", 0, 0] = line("Spektrafilm")
            rows["mf", 1, 0] = line("Use Kb to adjust")
            rows["tk", 0, 0] = line("Spektrafilm")
            return rows
        rows["tk", 0, 0] = line("Lift       Gamma      Gain")
        rows["tk", 0, 1] = next(grid(("Shadows", "Midtones", "Highlights")))
        controls = self.wheel_controls()
        for index, keys in enumerate((controls[::3], controls[1::3], controls[2::3]), 2):
            rows["tk", 0, index] = next(grid(tuple(face(key) for key in keys)))
        if self.bank == "3-Way":
            rows["mf", 1, 0] = line("Master / Exposure")
            rows["mf", 1, 1] = next(grid(tuple(face(key) for key in ("master.x", "master.y", "exposure"))))
        elif self.bank == "Skin Tone":
            if "skin.sample" in snap.actions:
                rows["mf", 0, 0] = line("Skin Tone / Viewer picker")
                rows["mf", 1, 0] = line("Roll ball to aim")
                rows["mf", 1, 1] = next(grid(tuple(face(key) for key in PICKER)))
            else:
                rows.update(self.reference_rows(face))
        else:
            rows["mf", 1, 0] = line("Exposure " + face("exposure"))
        if target := self.assignment("mf", self.bank + " ring", 2):
            rows["mf", 1, 0] = line("Ring disabled" if target == OFF else "Ring: " + self.control_label(target))
            rows["mf", 1, 2] = line("" if target == OFF else face(target))
        return rows

    def reference_rows(self, face):
        return {("mf", 1, 0): line("Skin Reference"),
                ("mf", 1, 1): next(grid(tuple(face(key) for key in REFERENCE))),
                ("mf", 0, 0): line("Open Color Editor > Skin Tone" if not any(key in self.snapshot.values for key in SKIN)
                                   else "Adjust sampled range")}


class CaptureOneSession(CaptureOneLayout):
    def __init__(self, executor, *, layout=None, foreground=None, transport=None):
        super().__init__(mapped_slots(layout), foreground)
        self.executor = executor
        self.transport = transport if transport is not None else CaptureOnePipe()
        self.next_poll = 0
        self.job = None
        self.sent = ()

    def update(self, now, sessions):
        focus = self.foreground()
        if focus != self.focus:
            self.focus, self.snapshot = focus, None
            self.status = ("Unsupported Capture One build" if focus is not None
                           and focus.version not in CAPTURE_ONE_VERSIONS else "Waiting for bridge")
            self.clear(now)
            self.next_poll = now
        if sessions != self.sessions:
            self.sessions = sessions.copy()
            self.clear(now)
        if self.job and self.job.done():
            self.finish(now)
        if (focus is not None and focus.version in CAPTURE_ONE_VERSIONS
                and self.job is None and (self.pending or now >= self.next_poll)):
            changes = [(timestamp, change) for timestamp, change in self.pending if now - timestamp <= INPUT_AGE][:12]
            self.pending.clear()
            request = {"version": PROTOCOL, "operation": "snapshot"}
            if changes and self.snapshot:
                remaining = INPUT_AGE - (now - min(timestamp for timestamp, _ in changes))
                request.update(operation="apply", context=self.snapshot.token,
                               changes=[change for _, change in changes],
                               expiresAt=time.time_ns() // 1_000_000 + int(remaining * 1000))
            self.sent = self.generation, self.focus, self.snapshot, tuple(change["id"] for _, change in changes)
            self.job = self.executor.submit(self.transport, focus.process_id, request)
            self.next_poll = now + POLL_INTERVAL
        return self.focus is not None

    def finish(self, now):
        generation, focus, previous, requested = self.sent
        try:
            reply = self.job.result()
        except (OSError, ValueError, TypeError):
            reply = None
        self.job = None
        if focus != self.focus or generation != self.generation:
            return
        current = Snapshot.parse(reply)
        if current and current.route == "film":
            self.film_order.extend(sorted(set(current.values) - set(self.film_order)))
        if not current:
            status = reply.get("status") if isinstance(reply, dict) else None
            self.status = {"no-target": "Select one editable image", "target-changed": "Target changed"}.get(
                status, "Bridge unavailable")
            if self.snapshot:
                self.clear(now)
        elif (not previous or current.token != previous.token or current.route != previous.route
              or current.route == "film" and current.values.keys() != previous.values.keys()):
            self.clear(now)
        else:
            applied = reply.get("applied", [])
            for key in requested:
                if key in current.values and isinstance(applied, list) and key in applied:
                    self.feedback[key] = now + self.feedback_hold
        self.snapshot = current

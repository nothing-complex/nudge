"""Native Resolve Remote Panel controls for Linux."""

from dataclasses import dataclass
from decimal import Decimal
import math
import select
import socket
import struct

from element_assignments import CIRCLE_WINDOW, DIALS, HDR_WHEELS, OFF, RESET_BUTTONS, HDR_BLACK_OFFSET, RGB_GROUP, RGB_LABELS, RGB_LGG, TRACKER, TRACKER_ACTIONS
from element_assignments import NATIVE_MF_RING, OFX_KNOBS, OFX_GROUP
from element_ofx import FxSession, TOGGLE, OPTION
from element_keys import resolve_key, make_custom
from element_edit import API_ERRORS, JOG_GESTURE_GAP, JOG_RING_LIFETIME, JogGesture, frame_timecode, timeline_clock
from element_layout import (
    BLANK, BT_A, BT_B, BT_LAST_TOOL, KB_A, KB_A_TAP_SECONDS, KB_B, ROW_BYTES, TK_A, TK_B, TOOLS, grid, line,
)
from element_workflow import BT_NODE_NAVIGATION, MENU_A, MENU_B, MF_BANK_NAMES, MF_NATIVE_KEYS, MF_SOFTKEYS
from element_settings import value_hold


PORT = 20323
HEADER = struct.Struct("<HHHHI")
STATE_FIELD = struct.Struct("<IBf")
# Resolve can append panel metadata to the value table. A full update
# observed in Studio advertised 73,050 bytes.
MAX_BODY = 1_048_576
MAX_INPUT_AGE = 0.15
LIFT_RING = 0x1310
STATUS = 0x000A
DATA = 0x0400
PRESS = 3
TURN = 4
BALL = 5
RESET = 6
MODE_RESPONSE_TIMEOUT = 1.5


@dataclass(frozen=True)
class Knob:
    label: str
    address: int
    fields: tuple[int, ...]
    reset_command: int = PRESS
    visual: str = ""


def visible(label, field):
    return Knob(label, 0, (), visual=field)


def fields(palette, names):
    return tuple(visible(name, f"{palette}:{i}") for i, name in enumerate(names))


WHEELS = (
    Knob("Lift", LIFT_RING, (4,)),
    Knob("Gamma", 0x1311, (8,)),
    Knob("Gain", 0x1312, (12,)),
)
WHEEL_COLORS = ((1, 2, 3), (5, 6, 7), (9, 10, 11))
LOG_COLORS = ((25, 26, 27), (28, 29, 30), (31, 32, 33))
LOG_WHEELS = tuple(Knob(label, wheel.address, fields) for label, wheel, fields in zip(
    ("Shadow", "Midtone", "Highlight"), WHEELS, LOG_COLORS))
OFFSET = Knob("Offset", 0x5155, (13, 14, 15), RESET)
RGB_OFFSET = (Knob("R Offset", 0x01E8, (13,)), Knob("G Offset", 0x01E9, (14,)), Knob("B Offset", 0x01EA, (15,)))
RGB_CHANNELS = {name: Knob(label, 0x01DB + field, (field,))
                for (name, label), field in zip(RGB_LABELS.items(), sum(WHEEL_COLORS, ()), strict=True)}
FIELD_NAMES = {knob.fields[0]: name for name, knob in RGB_CHANNELS.items()}
FIELD_NAMES.update({4: "lift_y", 8: "gamma_y", 12: "gain_y", 13: "offset_r", 14: "offset_g", 15: "offset_b",
                    17: "temperature", 18: "tint", 19: "contrast", 20: "pivot", 21: "mid_detail",
                    22: "color_boost", 23: "shadows", 24: "highlights"})

# Use Resolve's standard keyboard shortcuts on the foreground project only.
KEY_ACTIONS = {
    "Undo": (1, "Z"), "Redo": (5, "Z"), "Save": (1, "S"), "Add Serial": (2, "S"),
    "Add Par.": (2, "P"), "Add Layer": (2, "L"), "En/Dis All": (2, "D"),
    "Prev Node": (6, 186), "Next Node": (6, 222), "Base Mem": (4, 36), "Play Still": (3, "F"),
    "Track Back": (2, "T"), "Track Stop": (3, "T"), "Track Fwd": (1, "T"),
    "Node OnOff": (1, "D"), "Loop": (1, 191), "First Frm": (0, 36), "Last Frame": (0, 35),
}


SUBMENUS = {
    "Nodes": ("Prev Node", "Next Node", "Node OnOff", "Add Serial", "Add Par.", "Add Layer",
              "key:outside-node", "En/Dis All", "Base Mem", "Undo", "Redo", "Save"),
    "Gallery": ("Grab Still", "Play Still", "key:split-screen", "key:highlight", "key:cinema-viewer", "key:bypass"),
    "Version": ("key:previous-version", "key:next-version", "Save", "Undo", "Redo", "key:bypass"),
}


def shortcut_action(label):
    mask, key = KEY_ACTIONS[label]
    return make_custom(mask, ord(key) if isinstance(key, str) else key, label)


PRIMARY_A = (
    Knob("Contrast", 0x1151, (19,), RESET), Knob("Pivot", 0x1161, (20,), RESET),
    visible("Saturation", "saturation"), visible("Hue", "hue"), visible("Luma Mix", "luma_mix"), OFFSET,
    Knob("Lift Y", 0x01DF, (4,)), Knob("Gamma Y", 0x01E3, (8,)), Knob("Gain Y", 0x01E7, (12,)),
    *RGB_OFFSET,
)
PRIMARY_B = (
    Knob("Highlights", 0x01D6, (24,)), Knob("Col Boost", 0x01D8, (22,)), Knob("Temp", 0x01DA, (17,)),
    Knob("Shadows", 0x01D7, (23,)), Knob("Mid Detail", 0x01D9, (21,)), Knob("Tint", 0x01DB, (18,)),
)
INPUT_SIZING = (
    Knob("Pan", 0x710B, (140,), RESET), Knob("Tilt", 0x710C, (141,), RESET),
    Knob("Zoom", 0x710D, (142,), RESET), Knob("Rotate", 0x710E, (143,), RESET),
    visible("Width", "sizing:1"), visible("Height", "sizing:3"), Knob("Pitch", 0x813A, (146,), RESET),
    visible("Yaw", "sizing:7"),
)
LOG_BANK = (
    Knob("Shadow", 0x5152, LOG_COLORS[0], RESET), Knob("Midtone", 0x5153, LOG_COLORS[1], RESET),
    Knob("Highlight", 0x5154, LOG_COLORS[2], RESET),
    Knob("Low Range", 0x614E, (34,), RESET), Knob("High Range", 0x614D, (35,), RESET), OFFSET,
)
BANKS = {"Primary A": PRIMARY_A, "Primary B": PRIMARY_B, "Sizing": INPUT_SIZING, "Log": LOG_BANK}
BANKS.update({
    "Windows": fields("windows", ("Size", "Aspect", "Pan", "Tilt", "Rotate", "Opacity",
                                  "Soft 1", "Soft 2", "Soft 3", "Soft 4", "Inside", "Outside")),
    "Qualifier": fields("qualifier", ("H Center", "H Width", "H Soft", "H Sym", "Sat Low", "Sat High",
                                      "S L.Soft", "S H.Soft", "Lum Low", "Lum High", "L L.Soft", "L H.Soft")),
    "Blur": fields("blur", tuple(c + " " + name for name in ("Radius", "H/V", "Scale") for c in "RGB")),
    "Key": fields("key", ("In Gain", "In Offset", "Blur R", "Blur H/V", "Out Gain", "Out Offset", "Qual Gain", "Qual Ofs")),
    "Curves": fields("curves", ("Y", "Red", "Green", "Blue", "Low", "Low Soft", "High", "High Soft")),
    "HDR Wheels": tuple(visible(name, "hdr:slider" + field) for name, field in (
        ("Temp", "Temperature"), ("Tint", "Tint"), ("Hue", "Hue"), ("Contrast", "Contrast"),
        ("Pivot", "Pivot"), ("Mid Detail", "MidDetail"), ("Black Ofs", "BlackOffset"))),
})
BANKS["HSL Fine"] = BANKS["Qualifier"]
for side, base in (("High", 6), ("Low", 4)):
    BANKS[side + " Clip"] = (
        *(visible(c + " Clip", f"curves:{base}:{c}") for c in "RGB"),
        visible(side + " Clip", f"curves:{base}"), None, None,
        None, None, visible(side + " Soft", f"curves:{base+1}"),
        *(visible(c + " Soft", f"curves:{base+1}:{c}") for c in "RGB"),
    )
TOOL_BANKS = tuple(name for name in BANKS if not name.startswith("Primary"))
GRADING_FIELDS = frozenset(field for bank in BANKS.values() for knob in bank if knob for field in knob.fields)
WHEEL_MODES = {"Primary": (WHEELS, WHEEL_COLORS), "Log": (LOG_WHEELS, LOG_COLORS)}
FILM_WHEELS = (PRIMARY_A[0], PRIMARY_A[1], OFFSET)
MODE_BUTTONS = {"Primary": 0x02D1, "Log": 0x02D8}
TIMELINE_ACTIONS = {"Prev Frame": "prev", "Next Frame": "next", "Grab Still": "still"}


def color_timeline_command(editor, title, view, action, allowed):
    try:
        current, timeline = editor.read(title)
        if current != view or not timeline or not allowed() or not editor.can_write(title):
            return False
        if action == "still":
            return bool(timeline.GrabStill())
        clock = timeline_clock(timeline)
        length = timeline.GetEndFrame() - timeline.GetStartFrame() - 1
        if length < 0 or not allowed() or not editor.can_write(title) or editor.resolve.GetCurrentPage() != "color":
            return False
        steps = action if type(action) is int else (-1 if action == "prev" else 1)
        offset = max(0, min(clock.offset + steps, length))
        return timeline.SetCurrentTimecode(frame_timecode(clock.start + offset, clock.rate, clock.drop)) is True
    except API_ERRORS:
        return False


def frame(command, target, body):
    return HEADER.pack(0, command, target, 0, len(body)) + body


def open_listener(port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", port))
        listener.listen(4)
        listener.settimeout(0.05)
        return listener
    except BaseException:
        listener.close()
        raise


def state_values(body):
    # Resolve sends both incremental values and a full state block. The latter
    # can include other data after the fixed-width value table.
    if len(body) < 9 or body[:4] != b"\x01\0\0\0" or body[4] not in (0x00, 0x22, 0x24):
        return {}
    size = int.from_bytes(body[5:9], "little")
    if size > len(body) - 9 or size % STATE_FIELD.size:
        return {}
    return {field: value for field, flags, value in STATE_FIELD.iter_unpack(body[9:9 + size])
            if flags <= 3 and math.isfinite(value)}


class RemotePanel:
    """Consume native state and send a relative turn without naming a target."""

    def __init__(self, connection):
        self.connection = connection
        self.connection.settimeout(0.1)
        self.buffer = bytearray()
        self.alive = True
        self.pending_values = {}
        self.request_state()

    def request_state(self):
        self.connection.sendall(frame(DATA, 0, struct.pack("<II", 1, 1)))

    def take_values(self):
        values, self.pending_values = self.pending_values, {}
        return values

    def turn(self, address, counts):
        self.turn_many(((address, counts),))

    def turn_many(self, steps):
        body = b"".join(frame(TURN, address, struct.pack("<h", counts)) for address, counts in steps if counts)
        if body:
            self.connection.sendall(body)

    def ball(self, index, dx, dy):
        if dx or dy:
            self.connection.sendall(frame(BALL, 0x1300 + index, struct.pack("<hh", dx, dy)))

    def press(self, address):
        self.connection.sendall(frame(PRESS, address, b"\x01\0"))

    def select_mode(self, mode):
        self.press(0x02A5)
        self.press(MODE_BUTTONS[mode])
        self.request_state()

    def reset(self, address):
        self.connection.sendall(frame(RESET, address, b"\x01\0"))

    def poll(self):
        for _ in range(16):
            if not self.alive or not select.select([self.connection], [], [], 0)[0]:
                break
            data = self.connection.recv(8192)
            if not data:
                self.alive = False
                self.pending_values.clear()
                break
            self.buffer.extend(data)
            while len(self.buffer) >= HEADER.size:
                source, command, target, reserved, size = HEADER.unpack_from(self.buffer)
                if size > MAX_BODY:
                    raise ValueError(f"Invalid Remote Panel frame size {size} "
                                     f"(source={source:#06x} command={command:#06x} "
                                     f"target={target:#06x} reserved={reserved:#06x})")
                end = HEADER.size + size
                if len(self.buffer) < end:
                    break
                body = bytes(self.buffer[HEADER.size:end])
                del self.buffer[:end]
                if not reserved:
                    self.handle(source, command, target, body)
        return self.alive

    def handle(self, source, command, target, body):
        if command == STATUS and target in (0x0FFF, 0x1FFF, 0x2FFF) and len(body) == 8:
            # The legacy main (trackball) module is present. Both side modules
            # are absent and no panel image pages are provided.
            status = 0 if target == 0x1FFF else 1
            self.connection.sendall(frame(STATUS, 0x3000, struct.pack("<4H", status, 0, 0, 0)))
        elif (source, command, target) == (4, DATA, 0x4FFF):
            self.pending_values.update(state_values(body))


class LinuxRemoteColor:
    def __init__(self, layout, panel, log, *, editor=None, executor=None, trace=False):
        self.layout, self.panel, self.log = layout, panel, log
        self.editor, self.executor = editor, executor
        self.trace = trace
        self.context = self.view = self.timeline_job = None
        self.jog = self.pending_jog = None
        self.timeline_generation = 0
        self.since = 0.0
        self.submenu = None
        self.fx = FxSession()
        self.palettes = None
        self.return_bank = "Primary A"
        self.fx_due = 0.0
        self.fx_seen = None
        self.fx_bank = None
        self.fx_since = 0.0
        self.bank = "Primary A"
        self.project_id = self.last_tool = None
        self.mode = self.requested_mode = None
        self.confirmed_mode = None
        self.mode_deadline = 0.0
        self.a_pressed = None
        self.ready = False
        self.visible = set()
        self.readouts = {}
        self.until = 0.0
        self.fractions = {}
        self.offset_directions = {}
        self.spreads = {}
        self.source = "kb"
        self.values = {}
        self.preferences = layout.preferences

    def clear_motion(self):
        self.layout.clear_readouts()
        self.offset_directions.clear()
        self.fractions.clear()
        self.spreads.clear()
        self.visible.clear()
        self.readouts.clear()
        self.layout.motion_controls.clear()

    def clear(self):
        self.clear_motion()
        self.values.clear()
        self.submenu = None
        self.palettes = None
        self.fx.clear()
        self.fx_bank = self.fx_seen = None
        self.context = None
        self.view = None
        self.cancel_timeline()
        self.ready = False
        self.a_pressed = None
        self.mode = self.requested_mode = None
        self.visible.clear()
        self.readouts.clear()
        self.until = 0.0
        self.layout.clear_readouts()

    def cancel_timeline(self):
        self.jog = self.pending_jog = None
        self.timeline_generation += 1
        if self.timeline_job is not None:
            self.timeline_job.cancel()

    def module_changed(self):
        # A fresh module should not inherit the previous device's feedback.
        self.clear()

    def refresh(self):
        for panel in ("bt", "mf", "kb", "tk"):
            self.layout.paint(panel, 0, 0)
        for panel, display, rows in (
            ("bt", 0, range(1, 5)), ("kb", 0, range(1, 5)), ("tk", 0, range(1, 5)),
            ("mf", 0, range(1, 5)), ("mf", 1, range(5)),
        ):
            for row in rows:
                self.layout.paint(panel, display, row)

    def update(self, title, view, now):
        if self.preferences != self.layout.preferences:
            self.cancel_timeline()
            self.clear_motion()
            self.preferences = self.layout.preferences
            self.fx_seen = None
            self.fx_bank = None
            self.fx.clear()
            self.fx_due = now
            self.refresh()
        values = self.panel.take_values()
        mode = ("Log" if all(channels[0] in values for channels in LOG_COLORS) else
                "Primary" if all(wheel.fields[0] in values for wheel in WHEELS) else None)
        if mode:
            self.confirmed_mode = mode
        context = (title, view.project_id, view.timeline_id, view.clip_id) if (
            title and view and view.page == "color" and view.clip_id) else None
        redraw = False
        if context != self.context:
            self.clear()
            self.context = context
            self.since = now
            if context:
                if self.project_id != view.project_id:
                    self.project_id = view.project_id
                    self.last_tool = None
                    self.bank = "Primary A"
                # Resolve can suppress an identical state packet after a focus or
                # page change. Remember the mode for this connection only. A new
                # target never inherits adjustment values from the old target.
                self.mode = self.confirmed_mode
                self.panel.request_state()
            values = {}
            redraw = True
        if not context:
            if redraw:
                self.refresh()
            return
        self.view = view
        if self.pending_jog and (self.timeline_job is None or self.timeline_job.done()):
            steps, captured = self.pending_jog
            self.pending_jog = None
            if now - captured < JOG_RING_LIFETIME:
                self.run_shortcut(steps, captured)
        if mode and mode != self.mode:
            self.clear_motion()
            self.values.clear()
            self.mode = mode
            redraw = True
        if self.requested_mode and (mode == self.requested_mode or now >= self.mode_deadline):
            self.requested_mode = None
            redraw = True
        if not self.ready and (self.mode is not None or GRADING_FIELDS.intersection(values)):
            self.ready = redraw = True
            if self.log:
                self.log("Remote Panel Color ready. Use the wheels on the selected node.")
        self.values.update(values)
        listener = self.layout.readouts.listener
        if listener and self.spreads:
            named = {FIELD_NAMES[i]: Decimal(str(round(value, 6))) for i, value in self.values.items() if i in FIELD_NAMES}
            for panel, fields in tuple(self.spreads.items()):
                if values.keys() & set(fields) and all(f in FIELD_NAMES and f in self.values for f in fields):
                    listener(panel, tuple(FIELD_NAMES[f] for f in fields), named)
                    del self.spreads[panel]
        confirmed = {field: values[field] for field in self.visible.intersection(values)}
        if confirmed:
            self.readouts.update(confirmed)
            self.until = now + value_hold(self.layout.preferences)
            redraw = True
            if self.log and self.trace:
                details = ", ".join(f"{field}={value:.4f}" for field, value in confirmed.items())
                self.log(f"Remote Panel values {details}")
        if self.visible and now >= self.until:
            self.spreads.clear()
            self.visible.clear()
            self.readouts.clear()
            redraw = True
        if redraw:
            self.refresh()

    def scan_due(self, now):
        if (not self.ready or self.context is None or now < self.fx_due or
                not (self.layout.preferences.ofx_auto or self.fx_bank is not None
                     or self.layout.preferences.palette_follow != "off")):
            return False
        self.fx_due = now + .45
        return True

    def follow(self, palettes):
        previous, self.palettes = self.palettes, palettes
        if not palettes or self.fx_bank or self.preferences.palette_follow == "off":
            return
        added = palettes - (previous or frozenset())
        bank = self.bank
        if "HDR Wheels" in added:
            if bank == RGB_GROUP and any(self.hdr_knob(i) for i in range(12)):
                return
            bank = "HDR Wheels"
        elif "Primary A" in added and bank == "HDR Wheels":
            bank = self.return_bank
        elif previous and self.preferences.palette_follow == "all":
            for tool in ("Windows", "Qualifier", "Curves", "Sizing", "Blur", "Key", "Primary A"):
                if tool in added:
                    if tool == "Curves" and self.bank in ("High Clip", "Low Clip"):
                        return
                    if tool == "Primary A" and self.bank in (RGB_GROUP, "Primary B"):
                        return
                    bank = tool
                    break
        if bank != self.bank:
            self.clear_motion()
            if bank == "HDR Wheels":
                self.return_bank = self.bank
            self.bank = bank
            self.refresh()

    def observe_fx(self, binding, now):
        # Manual bank selection wins until the visible effect or selected node changes.
        token = binding.token if binding else None
        if token == self.fx_seen and (not self.fx_bank or self.fx.binding is not None or not binding):
            if binding and self.fx_bank and binding != self.fx.binding:
                self.fx.bind(binding, lambda i: self.layout.configured("Color", "kb", OFX_GROUP, i),
                             curated=self.preferences.ofx_curated, pin_blend=self.preferences.ofx_blend_last,
                             assignments=self.preferences.assignments)
                self.refresh()
            return
        self.fx_seen = token
        if binding is None:
            if self.fx_bank:
                self.clear_motion()
                self.fx_bank = None
                self.fx.clear()
                self.refresh()
            return
        if not (self.preferences.ofx_auto or self.fx_bank):
            return
        self.clear_motion()
        self.fx.bind(binding, lambda i: self.layout.configured("Color", "kb", OFX_GROUP, i),
                     curated=self.preferences.ofx_curated, pin_blend=self.preferences.ofx_blend_last,
                     assignments=self.preferences.assignments)
        self.fx_bank = binding.effect
        self.fx_since = now
        self.refresh()

    def enqueue(self, action, amount, captured):
        bank = {"a": "Primary A", "b": "Primary B", "Primary A": "Primary A", "Primary B": "Primary B",
                RGB_GROUP: RGB_GROUP, "Sizing": "Sizing", "Log": "Log"}.get(action)
        if action in TOOL_BANKS:
            bank = action
        if not self.ready or bank is None:
            return
        if self.fx_bank:
            self.fx_bank = None
            self.clear_motion()
            self.refresh()
        if bank in TOOL_BANKS or bank == RGB_GROUP:
            self.last_tool = bank
        mode = bank if bank == "Log" else "Primary" if bank.startswith("Primary") or bank == RGB_GROUP else None
        if mode is not None and (mode != self.mode or self.requested_mode is not None):
            self.panel.take_values()
            self.confirmed_mode = None
            self.visible.clear()
            self.readouts.clear()
            self.requested_mode = mode
            self.mode_deadline = captured + MODE_RESPONSE_TIMEOUT
            self.panel.select_mode(mode)
        if bank != self.bank or self.requested_mode is not None:
            self.clear_motion()
            if bank == "HDR Wheels" and self.bank != bank:
                self.return_bank = self.bank
            self.bank = bank
            self.refresh()
        opener = self.layout.resolve_color_action
        if opener and bank != "Log":
            opener("Primary A" if mode == "Primary" else bank, captured)

    def tool_action(self, index):
        if self.submenu:
            items = SUBMENUS[self.submenu]
            return items[index] if index < len(items) else ""
        if self.layout.tracker_keys:
            return tuple(TRACKER_ACTIONS)[index] if index < len(TRACKER_ACTIONS) else ""
        return self.layout.configured("Color", "bt", "Keys" if self.layout.tool_keys else "Tools", index)

    def fx_switch(self, index):
        if self.fx_bank and not (self.submenu or self.layout.tool_keys or self.layout.tracker_keys):
            return self.fx.switches.get(index)
        return None

    def tool(self, index):
        if switch := self.fx_switch(index):
            return switch.display(self.preferences.labels_only)
        action = self.tool_action(index)
        if self.submenu and (action in KEY_ACTIONS or action in TIMELINE_ACTIONS):
            return action
        if action in BT_NODE_NAVIGATION:
            return BT_NODE_NAVIGATION[action].label
        if action in TRACKER_ACTIONS:
            return TRACKER_ACTIONS[action]
        if action == OFX_KNOBS:
            return "OFX Knobs"
        if action == CIRCLE_WINDOW:
            return "Circle"
        if action in ("high-clip", "low-clip"):
            return "High Clip" if action == "high-clip" else "Low Clip"
        if action == TRACKER:
            return "Tracker"
        if key := resolve_key(action):
            return key[0]
        if action == RGB_LGG:
            return RGB_GROUP
        if action == HDR_WHEELS:
            return "HDR Wheels"
        if action in ("primary-a", "primary-b"):
            return "Primary A" if action == "primary-a" else "Primary B"
        if not action.isdecimal():
            return ""
        slot = int(action)
        tool = TOOLS[slot].label
        if slot == BT_LAST_TOOL and self.last_tool:
            return "Last Tool"
        return tool if tool in TOOL_BANKS or tool in SUBMENUS else ""

    def tool_modifier(self, index, now):
        if not self.ready:
            return
        if self.layout.tracker_keys or self.submenu:
            self.submenu = None
            self.layout.tracker_keys = False
            self.refresh()
            if index != BT_A:
                return
        if index == BT_A:
            self.enqueue("a", None, now)
        else:
            self.layout.tool_keys = not self.layout.tool_keys
            self.refresh()

    def shortcut(self, index):
        bank = MF_BANK_NAMES.get(self.layout.mf_bank, "Shortcuts")
        action = self.layout.configured("Color", "mf", bank, index)
        if key := resolve_key(action):
            return key[0]
        shortcut = MF_SOFTKEYS[int(action)] if action.isdecimal() else MF_NATIVE_KEYS.get(action)
        label = shortcut.label if shortcut else ""
        return label if label in KEY_ACTIONS or (self.editor and self.executor and label in TIMELINE_ACTIONS) else ""

    def scrub(self, ticks, captured):
        if not ticks or not self.editor or not self.executor:
            return
        response = self.preferences.jog
        direction = -1 if (ticks < 0) != response.inverted else 1
        if not self.jog or self.jog.direction != direction or captured - self.jog.last_at >= JOG_GESTURE_GAP:
            self.cancel_timeline()
            self.jog = JogGesture(direction, captured, response=response)
        steps = self.jog.turn(abs(ticks), captured)
        if steps:
            if self.pending_jog and captured - self.pending_jog[1] < JOG_RING_LIFETIME:
                steps += abs(self.pending_jog[0])
            self.pending_jog = direction * min(steps, response.max_frames), captured

    def run_shortcut(self, label, captured):
        if self.timeline_job is not None and not self.timeline_job.done():
            return
        command = label if type(label) is int else TIMELINE_ACTIONS[label]
        lifetime = JOG_RING_LIFETIME if type(label) is int else MAX_INPUT_AGE
        context, view, generation = self.context, self.view, self.timeline_generation
        if context is None or view is None:
            return

        def allowed():
            return (self.context is context and self.timeline_generation == generation and self.layout.active
                    and self.editor.clock() - captured < lifetime)

        self.timeline_job = self.executor.submit(color_timeline_command, self.editor, context[0], view,
                                                 command, allowed)

    def hdr_knob(self, index):
        if self.fx_bank or self.bank == "HDR Wheels":
            return False
        if self.bank == RGB_GROUP:
            return (self.layout.set_hdr_black_offset is not None
                    and self.layout.configured("Color", "kb", RGB_GROUP, index) == HDR_BLACK_OFFSET)
        return self.layout.hdr_knob(index)

    def knob(self, index):
        if self.fx_bank:
            if index not in self.fx.slots or self.fx.binding is None:
                return None
            param, label = self.fx.slots[index]
            return visible(label, f"linuxfx:{self.fx.binding.token}:{param.key}")
        if self.bank == "HDR Wheels":
            from element_palettes import hdr_slots, hdr_label
            from element_linux_palette import HDR
            key = hdr_slots(HDR, self.layout.hdr_page_knob()).get(index)
            return visible(hdr_label(key), key) if key else None
        action = (self.layout.configured("Color", "kb", self.bank, index)
                  if self.bank.startswith("Primary") or self.bank == RGB_GROUP else str(index))
        if self.bank == RGB_GROUP and not action.startswith(("a:", "b:")):
            return RGB_CHANNELS.get(action)
        if not action or action == OFF:
            return None
        prefix, separator, hardware = action.partition(":")
        knobs = BANKS["Primary A" if prefix == "a" else "Primary B"] if separator else BANKS[self.bank]
        hardware = int(hardware or prefix)
        return knobs[hardware] if hardware < len(knobs) else None

    def watch(self, fields, now):
        self.spreads[self.source] = fields
        self.visible.update(fields)
        self.until = now + value_hold(self.layout.preferences)

    def counts(self, panel, index, delta, now, scale):
        group = "rgb" if panel == "kb" and self.bank == RGB_GROUP and not self.fx_bank else None
        movement = self.layout.motion_controls.move(panel, index, delta, now, group) * scale
        if panel == "kb" and self.fx_bank:
            movement *= self.fx.slider_gains.get(index, 1.0)
        return self.steps((panel, index), movement, now)

    def steps(self, key, movement, now):
        if not movement:
            return 0
        rest, last, previous = self.fractions.get(key, (0.0, now, 0.0))
        if not 0 <= now - last < .25 or movement * previous < 0:
            rest = 0.0
        total = min(127, max(-127, rest + movement))
        # Keep the original nearest-step response and carry the rounding error
        # only within this direction of this gesture.
        steps = round(round(total, 10))
        self.fractions[key] = (total - steps, now, movement)
        return steps

    def input(self, panel, buttons, changes, deltas, now, fresh, captured):
        if not fresh or captured < self.since or now - captured >= MAX_INPUT_AGE:
            return
        self.source = panel
        pressed = changes & buttons
        if panel == "kb" and self.context is not None:
            for index in range(12):
                if self.hdr_knob(index):
                    if pressed & (1 << index):
                        self.layout.hdr_input(index, None, now, captured)
                    elif index < len(deltas) and deltas[index]:
                        self.layout.hdr_input(index, deltas[index], now, captured)
        if not self.ready:
            return
        if panel == "bt":
            for modifier in (BT_A, BT_B):
                if pressed & (1 << modifier):
                    self.tool_modifier(modifier, captured)
            for index in range(len(TOOLS)):
                if pressed & (1 << index) and (tool := self.tool(index)):
                    if switch := self.fx_switch(index):
                        if (switch.key and captured >= self.fx_since and self.layout.set_rgb_channel
                                and self.fx.binding):
                            self.layout.set_rgb_channel(f"linuxfx:{self.fx.binding.token}:{switch.key}",
                                                        12+index, None, captured)
                            self.fx_due = 0
                        return
                    action = self.tool_action(index)
                    if tool in SUBMENUS and not resolve_key(action):
                        self.submenu = tool
                        self.refresh()
                        return
                    if self.submenu and action in TIMELINE_ACTIONS:
                        if self.editor and self.executor:
                            self.run_shortcut(action, captured)
                        return
                    if action == OFX_KNOBS:
                        self.clear_motion()
                        if self.fx_bank and self.fx.binding and self.fx.count > 1:
                            self.fx.request(advance=True)
                            self.fx_seen = None
                            self.observe_fx(self.fx.binding, now)
                            return
                        if (self.fx_bank and self.fx.binding and captured >= self.fx_since
                                and self.layout.resolve_color_action):
                            self.layout.resolve_color_action(f"linux-expand:{self.fx.binding.token}", captured)
                        self.fx.clear()
                        self.fx_seen = None
                        self.fx_bank = "Open FX Settings"
                        self.fx_due = 0
                        self.refresh()
                        return
                    if action == CIRCLE_WINDOW or (not self.fx_bank and tool == self.bank == "Windows" and not resolve_key(action)):
                        if self.layout.resolve_color_action:
                            self.layout.resolve_color_action(CIRCLE_WINDOW, captured)
                        return
                    if action == TRACKER:
                        if self.layout.resolve_color_action:
                            self.layout.resolve_color_action("Tracker", captured)
                        self.layout.tracker_keys = True
                        self.refresh()
                        return
                    if tool in ("Prev Node", "Next Node") and not resolve_key(action):
                        self.clear_motion()
                        self.fx_seen = self.fx_bank = None
                        self.fx.clear()
                        self.refresh()
                    if tool in KEY_ACTIONS and not resolve_key(action):
                        action = shortcut_action(tool)
                    if resolve_key(action):
                        self.layout.press_resolve_key(action, now, captured, source=(panel, index))
                    elif tool == "HDR Wheels":
                        if self.layout.resolve_color_action:
                            self.enqueue(tool, None, captured)
                        else:
                            self.layout.open_bt_tool(HDR_WHEELS, now, captured_at=captured)
                    else:
                        self.enqueue(self.last_tool if tool == "Last Tool" else tool, None, captured)
        if panel == "kb":
            if changes & (1 << KB_A):
                if pressed & (1 << KB_A):
                    self.a_pressed = now
                else:
                    if self.a_pressed is not None and now - self.a_pressed < KB_A_TAP_SECONDS:
                        self.enqueue("a", None, captured)
                    self.a_pressed = None
            if pressed & (1 << KB_B):
                self.enqueue("b", None, captured)
        fine = bool(self.layout.buttons.get("kb", 0) & (1 << KB_A))
        preferences = self.layout.preferences
        scale = preferences.resolve_fine if fine else 1.0
        if fine and any(deltas):
            self.a_pressed = None
        if panel == "kb":
            needed_mode = "Log" if self.bank == "Log" else "Primary" if self.bank.startswith("Primary") or self.bank == RGB_GROUP else None
            if self.fx_bank and captured < self.fx_since:
                return
            if not self.fx_bank and needed_mode and (self.requested_mode is not None or self.mode != needed_mode):
                return
            for index, delta in enumerate(deltas):
                if self.hdr_knob(index):
                    continue
                knob = self.knob(index)
                if knob and knob.visual:
                    if self.layout.set_rgb_channel:
                        key = (panel, index)
                        if self.fx_bank and self.fx.slots[index][0].kind in (TOGGLE, OPTION):
                            press = pressed & (1 << index)
                            if press or delta:
                                amount = None if press else self.counts(panel, index, delta, now, scale)
                                change, _ = self.fx.change(index, amount, captured)
                                if change:
                                    step = {"toggle": None, "next": 1, "prev": -1}[change]
                                    self.layout.set_rgb_channel(knob.visual, index, step, captured)
                                    self.fx_due = 0
                                    return
                            continue
                        if pressed & (1 << index):
                            self.fractions.pop(key, None)
                            self.layout.set_rgb_channel(knob.visual, index, None, captured)
                        elif delta and (amount := self.counts(panel, index, delta, now, scale)):
                            self.layout.set_rgb_channel(knob.visual, index, amount, captured)
                    continue
                if knob and delta:
                    self.move_knob(knob, self.counts(panel, index, delta, now, scale), now)
                if knob and pressed & (1 << index):
                    self.reset_knob(knob, now)
        elif panel == "mf" and len(deltas) > 2:
            for bank in (MENU_A, MENU_B):
                if pressed & (1 << bank):
                    self.layout.mf_bank = None if self.layout.mf_bank == bank else bank
                    self.refresh()
            for index in range(len(MF_SOFTKEYS)):
                if pressed & (1 << index) and (label := self.shortcut(index)):
                    bank = MF_BANK_NAMES.get(self.layout.mf_bank, "Shortcuts")
                    action = self.layout.configured("Color", "mf", bank, index)
                    if label in ("Prev Node", "Next Node"):
                        self.clear_motion()
                        self.fx_seen = self.fx_bank = None
                        self.fx.clear()
                        self.refresh()
                    if resolve_key(action) or label in KEY_ACTIONS:
                        self.layout.press_resolve_key(action if resolve_key(action) else shortcut_action(label),
                                                      now, captured, source=(panel, index))
                    else:
                        self.run_shortcut(label, captured)
            if preferences.mf_color_offset:
                self.offset_ball(deltas, now, scale)
            ring = self.layout.configured("Color", "mf", "Offset", 2)
            if ring == NATIVE_MF_RING:
                self.scrub(deltas[2], captured)
            elif ring == "2":
                amount = self.layout.motion_controls.move("mf", 2, deltas[2], now, "offset")
                self.move_knob(OFFSET, self.steps(("mf", 2), amount * scale * preferences.offset_speed, now), now)
                if pressed & (1 << 20):
                    self.reset_knob(OFFSET, now)
        elif panel == "tk":
            self.wheel_input(buttons, pressed, deltas, now, scale, preferences)

    @property
    def film_grade_available(self):
        return self.layout.tk_preset and self.bank == "Primary A" and self.mode == "Primary"

    @property
    def film_grade(self):
        return self.film_grade_available and not self.layout.tk_use_standard_wheels

    def wheel_input(self, buttons, pressed, deltas, now, scale, preferences):
        if self.requested_mode is not None or self.mode is None:
            return
        wheels, colors = WHEEL_MODES[self.mode]
        hardware = self.layout.wheel_name()
        ripple = hardware == "ripple"
        if not ripple and pressed & (1 << TK_B):
            self.layout.press_resolve_key("key:bypass", now, now, source=("tk", TK_B))
        preset_available = self.film_grade_available
        if preset_available and pressed & (1 << TK_A):
            self.layout.tk_use_standard_wheels = not self.layout.tk_use_standard_wheels
            self.layout.motion_controls.clear()
            self.visible.clear()
            self.readouts.clear()
            self.refresh()
        film = self.film_grade
        if self.layout.tk_a_offset_available and pressed & (1 << TK_A):
            self.layout.set_tk_a_modes(offset=not self.layout.tk_offset_mode, cursor=False)
            self.clear_motion()
        if self.layout.tk_offset_active:
            data = tuple(deltas) + (0,) * 9
            def offset(axis):
                return self.layout.motion_controls.move("tk", 6 + axis, sum(data[axis:9:3]), now, "offset")
            self.send_rgb_offset(offset(0), -offset(1), scale, now)
            self.move_knob(OFFSET, self.steps(("tk", 8), offset(2) * preferences.offset_speed * scale, now), now)
            if any(pressed & (1 << i) for i in RESET_BUTTONS):
                self.reset_knob(OFFSET, now)
            return
        if not preset_available and scale == 1.0 and buttons & (1 << (7 if ripple else TK_A)):
            scale = preferences.ripple_fine if ripple else preferences.resolve_fine
        group = "Dials" if ripple else "Rings"
        for wheel, ring in enumerate(DIALS):
            if ring >= len(deltas):
                break
            dx, dy = (self.counts("tk", axis, deltas[axis], now, scale) for axis in (ring - 2, ring - 1))
            if dx or dy:
                if film and wheel == 2:
                    self.send_rgb_offset(dx, -dy, 1.0, now)
                else:
                    self.watch(colors[wheel], now)
                    # The Ripple X direction is reversed on the Remote Panel route.
                    self.panel.ball(wheel, -dx if ripple else dx, dy)
            if film:
                self.move_knob(FILM_WHEELS[wheel], self.counts("tk", ring, deltas[ring], now, scale), now)
                continue
            action = self.layout.configured("Color", hardware, group, ring)
            if action != OFF:
                knob = wheels[DIALS.index(int(action))]
                self.move_knob(knob, self.counts("tk", ring, deltas[ring], now, scale), now)
        for index in RESET_BUTTONS:
            if pressed & (1 << index):
                if film and index in (2, 4, 5, 6):
                    self.reset_knob(FILM_WHEELS[(index - 1) // 2], now)
                    continue
                action = self.layout.color_button_index("tk", index)
                if action is not None:
                    wheel, level = divmod(action - 1, 2)
                    self.watch(wheels[wheel].fields if level else colors[wheel], now)
                    self.panel.press(0x1210 + wheel * 3 + level)

    def move_knob(self, knob, amount, now):
        if amount:
            self.watch(knob.fields, now)
            self.panel.turn(knob.address, amount)

    def reset_knob(self, knob, now):
        self.watch(knob.fields, now)
        if knob.reset_command == RESET:
            self.panel.reset(knob.address)
        else:
            self.panel.press((knob.address & 0xF0FF) | 0x0200)

    def offset_ball(self, deltas, now, scale):
        x, y = (self.layout.motion_controls.move("mf", axis, deltas[axis], now, "offset") for axis in (0, 1))
        self.send_rgb_offset(x, y, scale, now)

    def send_rgb_offset(self, x, y, scale, now):
        if not (x or y):
            return
        prev_x, prev_y = self.offset_directions.get(self.source, (0, 0))
        if x * prev_x + y * prev_y <= 0:
            # At a corner, the old vector must not tint the first step of the new one.
            for knob in RGB_OFFSET:
                self.fractions.pop((self.source, knob.address), None)
        self.offset_directions[self.source] = (x, y)
        rgb = self.layout.rgb_offset_delta(x, y, scale * self.layout.preferences.offset_ball_speed)
        steps = [(knob.address, self.steps((self.source, knob.address), value, now))
                 for knob, value in zip(RGB_OFFSET, (rgb.red, rgb.green, rgb.blue))]
        if any(value for _, value in steps):
            self.watch(OFFSET.fields, now)
            self.panel.turn_many(steps)

    def label(self, knob):
        if knob is None:
            return ""
        if knob.fields and all(field in self.readouts for field in knob.fields):
            return f"{sum(self.readouts[field] for field in knob.fields) / len(knob.fields):.3f}"
        return knob.label

    def feedback(self, panel, display, row):
        if not self.layout.active:
            return line("Paused: focus Resolve".center(ROW_BYTES)) if row == 0 else BLANK
        film = self.film_grade
        if panel == "tk" and self.layout.tk_offset_active:
            if row == 0:
                return line("RGB / Master Offset".center(ROW_BYTES))
            if row == 1:
                return next(grid(tuple(self.label(knob) for knob in RGB_OFFSET)))
            return BLANK
        if row == 0:
            if panel == "mf" and display == 0 and self.layout.marker_status:
                return line(self.layout.marker_status.center(ROW_BYTES))
            title = ("Waiting for panel values" if not self.ready else
                     self.knob_title() if panel == "kb" else
                     ("Switching wheels" if self.requested_mode else
                      "Log Wheels" if self.mode == "Log" else
                      "Baselight-style" if film else "Native Wheels") if panel == "tk" else
                     "Master Offset" if panel == "mf" and display == 1 else
                     (self.submenu or ("Tracker" if self.layout.tracker_keys else "Keys" if self.layout.tool_keys else "Tools")) if panel == "bt" else
                     MF_BANK_NAMES.get(self.layout.mf_bank, "Shortcuts"))
            return line((self.layout.screensaver_message if panel == "bt" and self.layout.screensaver_message
                         else self.layout.hdr_tool_notice[0] if panel == "bt" and self.layout.hdr_tool_notice
                         else title).center(ROW_BYTES))
        if panel == "kb":
            indices = range((row - 1) * 3, row * 3)
            return next(grid(tuple(
                self.layout.hdr_label(i) if self.hdr_knob(i)
                else self.layout.hdr_feedback.get(i, (self.label(self.knob(i)), 0))[0] if self.ready else "" for i in indices)))
        if not self.ready:
            return BLANK
        if panel == "bt":
            return next(grid(tuple(self.tool(i) for i in range((row - 1) * 3, row * 3))))
        if panel == "mf" and display == 0:
            return next(grid(tuple(self.shortcut(i) for i in range((row - 1) * 3, row * 3))))
        if panel == "tk" and self.mode and not self.requested_mode:
            wheels, wheel_colors = WHEEL_MODES[self.mode]
            if film:
                wheels = FILM_WHEELS
                wheel_colors = (*WHEEL_COLORS[:2], OFFSET.fields)
            if row == 1:
                if film:
                    return next(grid(tuple(self.label(knob) for knob in wheels)))
                hardware = self.layout.wheel_name()
                group = "Dials" if hardware == "ripple" else "Rings"
                actions = (self.layout.configured("Color", hardware, group, ring) for ring in DIALS)
                return next(grid(tuple(self.label(None if action == OFF else wheels[DIALS.index(int(action))])
                                       for action in actions)))
            if 2 <= row <= 4:
                colors = wheel_colors[row - 2]
                if all(field in self.readouts for field in colors):
                    return next(grid(tuple(f"{self.readouts[field]:.4f}" for field in colors)))
        if panel == "mf" and display == 1:
            if row == 1 and self.layout.preferences.mf_color_offset:
                return line("Ball: RGB Offset")
            if row == 2:
                ring = self.layout.configured("Color", "mf", "Offset", 2)
                if ring == NATIVE_MF_RING:
                    return line("Ring: Timeline Jog")
                if ring != "2":
                    return BLANK
                return line(f"Ring: {self.label(OFFSET)}")
            if row == 3 and self.readouts.keys() & set(OFFSET.fields):
                return next(grid(tuple(self.label(knob) for knob in RGB_OFFSET)))
        return BLANK

    def knob_title(self):
        if self.fx_bank:
            if self.fx.count > 1:
                return f"{self.fx_bank[:22]}  {self.fx.page+1}/{self.fx.count}"
            return self.fx_bank
        if self.bank == "Sizing":
            return self.bank
        if self.requested_mode:
            return "Switching to " + self.bank
        if self.bank == "Log" and self.mode != "Log":
            return "Open Log in Resolve"
        if (self.bank.startswith("Primary") or self.bank == RGB_GROUP) and self.mode != "Primary":
            return "Open Primaries in Resolve"
        return self.bank

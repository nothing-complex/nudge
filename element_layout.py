"""Grade-first control layout for Resolve's native Element panel connection."""

from collections import deque
from dataclasses import dataclass
import math
import re
from unicodedata import normalize

from tangent_native import PANELS
from element_assignments import (CIRCLE_WINDOW, DIALS, HDR_BLACK_OFFSET, HDR_GROUP, HDR_WHEELS, NATIVE_MF_LABEL,
                                 NATIVE_MF_RING, OFF, OFX_GROUP, OFX_KNOBS, OFX_STRENGTH, RESET_BUTTONS, RGB_GROUP,
                                 MF_DOTS, RGB_LABELS, RGB_LGG, TRACKER, TRACKER_ACTIONS, WARP_GROUP, WARP_SHORTCUT,
                                 WINDOWS_COLOR_ACTIONS, fx_reserved, groups, selected)
from element_edit_controls import EDIT_TK_AXES, EDIT_TK_RESETS, REFRAME_CONTROLS, REFRAME_KNOBS
from element_keys import KEY_LABELS, is_resolve_key, resolve_key
from element_palettes import BLACK_OFFSET, HDR_PAGE, hdr_label, hdr_slots
from element_readout import Readouts
from element_motion import MotionControls
from element_ripple import RippleControls
from element_settings import DEFAULT_OFFSET_SPEED, Preferences, value_hold
from element_value_map import OFFSET_FIELDS, ValueTarget, value_target
from element_workflow import (
    BT_NODE_NAVIGATION, MF_STOP, MF_VERIFIED_ACTIONS, native_menu_slot,
    MF_BANK_NAMES, MF_NATIVE_BANKS, MF_NATIVE_KEYS, MF_PLAYBACK, MF_PLAYBACK_KEYS,
    MF_PLAYBACK_MASK, MF_PLAY_REVERSE, MF_PLAY_FORWARD, MF_SOFTKEYS, MENU_A, MENU_B,
    native_menu, native_menu_cells, native_menu_row,
)


@dataclass(frozen=True)
class Tool:
    label: str
    menu: int | None
    key: int | None
    native_bank: str


@dataclass
class ClipSelection:
    menus: deque
    rows: set
    menu: int | None = None
    deadline: float = 0.0
    confirming: bool = False


@dataclass
class OffsetHop:
    rows: dict
    pending: deque
    deadline: float
    source: str = "Primary Adj"
    restore_at: float = 0.0
    restoring: bool = False

    @property
    def destination(self):
        return "Primary Adj" if self.source == "Primary" else "Primary"


@dataclass(frozen=True)
class ColorOffset:
    red: float
    green: float
    blue: float


@dataclass(frozen=True)
class PrimaryKnob:
    bank: str
    physical: int
    native: int
    delta: float | None


CIRCLE_GUARD = 0.4  # seconds between Windows presses before the second one adds a Circle Window
WIPE_BANK = "Gallery/Wipe Position"
GRADE = Tool("Primary A", 12, 1, "Primary")
PRIMARY_ADJ = Tool("Primary B", 12, 7, "Primary Adj")
LOG = Tool("Log", 12, 2, "Log")
NATIVE_GRADING_TOOLS = {tool.native_bank: tool for tool in (GRADE, PRIMARY_ADJ, LOG)}
WINDOWS = Tool("Windows", 13, 2, "PowerWindow")
TOOLS = (
    Tool("Curves", 12, 3, "Curves"), Tool("Qualifier", 13, 0, "HSL Qualifier"),
    WINDOWS,
    Tool("Sizing", 12, 0, "Input Sizing"), Tool("Key", 13, 4, "Key"), PRIMARY_ADJ,
    Tool("Nodes", 12, 6, "Node"), Tool("Gallery", 13, 7, WIPE_BANK), LOG,
    Tool("Blur", 13, 3, "Blur"), Tool("Version", 13, 6, "Version/Grade Memory"),
    Tool("HSL Fine", 13, 1, "HSL Qualifier 2"),
)
BT_LAST_TOOL = TOOLS.index(PRIMARY_ADJ)
HIGH_CLIP = Tool("High Clip", None, None, "H Clip")
LOW_CLIP = Tool("Low Clip", None, None, "L Clip")
CLIP_TOOLS = (HIGH_CLIP, LOW_CLIP)
BT_NAMED_TOOLS = {
    "primary-a": GRADE, "primary-b": PRIMARY_ADJ, "high-clip": HIGH_CLIP, "low-clip": LOW_CLIP,
}
CLIP_TITLES = {
    title.casefold(): tool
    for tool in CLIP_TOOLS
    for title in (tool.native_bank, tool.label, f"Primary {tool.label}", f"Curves {tool.label}")
}
# Resolve leaves the Kb title empty in the top-level Node bank.
LAST_TOOL_BANKS = {
    ("" if tool.native_bank == "Node" else tool.native_bank, tool.native_bank): tool
    for tool in TOOLS if tool != PRIMARY_ADJ
}

# Physical Kb knob -> native Primary bank knob. Push-to-reset follows the same mapping.
KNOBS = (
    ("Contrast", 3), ("Pivot", 4), ("Saturation", 6),
    ("Hue", 7), ("Luma Mix", 5), ("Offset", 8),
    ("Lift Y", 0), ("Gamma Y", 1), ("Gain Y", 2),
    ("R Offset", 9), ("G Offset", 10), ("B Offset", 11),
)
PRIMARY_B_KNOBS = ("Highlights", "Color Boost", "Temperature", "Shadows", "Midtone Detail", "Tint")
FILM_GRADE_RINGS = {2: KNOBS[0][1], 5: KNOBS[1][1], 8: KNOBS[5][1]}
FILM_GRADE_RING_RESETS = dict(zip((2, 4, 6), FILM_GRADE_RINGS.values()))
# Native Kb bank titles and hardware indices for frequently used precision controls.
KNOB_SPEEDS = {
    "PowerWindow": {3: 0.5, 4: 0.5, 5: 0.5},  # Pan, Tilt, Rotate
    "HSL Qualifier": {1: 0.5, 2: 0.5, 5: 0.5},  # Centre, Width, Symmetry
}
WIPE_KNOB = 11
WIPE_TENTHS_PER_STEP = 200
# One increment of this size moves the divider by a single visible step in Resolve.
WIPE_INCREMENT = 8.0
WIPE_INTERVAL = 0.025
WIPE_MAX_PENDING = 4 * WIPE_TENTHS_PER_STEP
WIPE_EXPIRY = 0.12
ROW_BYTES = 32
LABEL_WIDTH = 10
INVERSE_VIDEO = 0x80
BLANK = b" " * ROW_BYTES
PULSE_DELAY = 0.09
MENU_TIMEOUT = 1.5
OFFSET_IDLE = 0.24
BT_A, BT_B = 12, 13
BT_AB = (1 << BT_A) | (1 << BT_B)
KB_A, KB_B = 12, 13
TK_A, TK_B = 0, 7
# With the Mf as a cursor its ball reset dot left-clicks and its ring reset dot right-clicks.
MF_CURSOR_CLICKS = {19: "left", 20: "right"}
MF_CURSOR_MASK = sum(1 << index for index in MF_CURSOR_CLICKS)
KB_A_TAP_SECONDS = 0.35
SCREENSAVER_HOLD = 2.0
SCREENSAVER_MESSAGE_TIME = 2.0
MARKER_MESSAGE_TIME = 3.0


def panel_text(text):
    """Keep arbitrary plug-in strings printable on the Element's text display."""
    if text.isascii() and text.isprintable():
        return text
    return "".join(c if " " <= c <= "~" else "?" for c in normalize("NFKD", text)
                   if not 0x300 <= ord(c) <= 0x36F)


def line(text):
    return panel_text(text).encode("ascii")[:ROW_BYTES].ljust(ROW_BYTES, b" ")


def box(label):
    if not label:
        # Clear an old assignment with ordinary spaces, including its inverse background.
        return b" " * LABEL_WIDTH
    glyphs = panel_text(label)[:LABEL_WIDTH].center(LABEL_WIDTH).encode("ascii")
    return bytes(glyph | INVERSE_VIDEO for glyph in glyphs)


def with_box(row, column, label):
    if len(label) > LABEL_WIDTH:
        return row
    start = column * (LABEL_WIDTH + 1)
    return row[:start] + box(label) + row[start + LABEL_WIDTH:]


def grid(labels):
    """Four rows, with three columns in the same order as the physical controls."""
    for start in range(0, len(labels), 3):
        cells = [box(label) for label in labels[start:start + 3]]
        yield b" ".join(cells).ljust(ROW_BYTES, b" ")


def plain(raw):
    return bytes(byte & 0x7f for byte in raw).decode("ascii", errors="replace")


TOOL_ROWS = tuple(grid(["Last Tool" if index == BT_LAST_TOOL else tool.label
                        for index, tool in enumerate(TOOLS)]))
KNOB_ROWS = tuple(grid([name for name, _ in KNOBS]))
NATIVE_READOUT_ROWS = {
    "Primary": tuple(grid(("Lum Lift", "Lum Gamma", "Lum Gain", "Contrast", "Pivot", "Lum Mix",
                            "Saturation", "Hue", "Offset", "R Offset", "G Offset", "B Offset"))),
    "Primary Adj": tuple(grid(("Highlights", "Col Boost", "Temp", "Shadows", "Mid Detail", "Tint"))),
}
MF_ROWS = tuple(grid([shortcut.label for shortcut in MF_SOFTKEYS]))
MF_NATIVE_ROWS = {bank: tuple(grid(labels)) for bank, labels in MF_NATIVE_BANKS.items()}
EDIT_MARKER_COLORS = {
    "bt": ("Blue", "Green", "Red", "Yellow", "Cyan", "Pink"),
    "mf": ("Purple", "Fuchsia", "Rose", "Sky", "Mint", "Sand"),
}
CLIP_COLOR_LABELS = {"Yellow": "Yel", "Purple": "Purp", "Fuchsia": "Fuchs"}
EDIT_MARKERS = {
    panel: tuple((scope, color) for scope in ("timeline", "clip") for color in colors)
    for panel, colors in EDIT_MARKER_COLORS.items()
}
EDIT_MARKER_ROWS = {
    panel: tuple(grid([f"TL {color}" for color in colors]
                      + [f"Clip {CLIP_COLOR_LABELS.get(color, color)}" for color in colors]))
    for panel, colors in EDIT_MARKER_COLORS.items()
}
REFRAME_ROWS = tuple(grid([knob.label if knob else "" for knob in REFRAME_KNOBS]))
TK_REFRAME_ROWS = {1: (3, 0), 2: (12, 1), 3: (13, 2)}
MASTER_TITLES = {12: "Master Menu A", 13: "Master Menu B"}


class ElementLayout:
    def __init__(self, host, emit, offset_speed=DEFAULT_OFFSET_SPEED, stock=False, log=None,
                 toggle_screensaver=None, mf_color_offset=False, mark_edit=None, jog_edit=None,
                 jump_edit=None, reframe_edit=None, filter_edit=None, urgent_emit=None):
        self.host = host
        self.emit = emit
        self.urgent_emit = urgent_emit
        self.offset_speed = offset_speed
        self.stock = stock
        self.windows_pressed_at = float("-inf")
        self.send_resolve_key = None  # (modifiers, virtual key) -> sent; set where keystrokes can reach Resolve
        self.assigned_keys = None
        self.hdr_slots = {}
        self.preferences = Preferences(offset_speed=offset_speed, mf_color_offset=mf_color_offset)
        self.motion_controls = MotionControls("resolve")
        self.ripple = False
        self.show_warp_buttons = False
        self.tk_use_standard_wheels = False
        self.tk_offset_mode = False
        self.cursor_mode = False
        self.pointer = None
        self.mouse_holds = {}
        self.ripple_controls = RippleControls(self)
        self.mf_color_offset = mf_color_offset and not stock
        self.log = log
        self.toggle_screensaver = toggle_screensaver
        self.mark_edit = mark_edit
        self.jog_edit = jog_edit
        self.jump_edit = jump_edit
        self.reframe_edit = reframe_edit
        self.filter_edit = filter_edit
        self.playback_key = None
        self.playback = None
        self.script_playback_key = None
        self.cancel_jog = None
        self.set_hdr_black_offset = None
        self.hdr_feedback = {}
        self.hdr_fraction = {}
        self.open_hdr_wheels = None
        self.hdr_tool_notice = None
        self.resolve_color_action = None
        self.set_rgb_channel = None
        self.arm_ofx = None
        self.set_ofx_strength = None
        self.set_ofx_param = None  # experimental: any numeric parameter of the bound effect
        self.set_ofx_switch = None
        self.ofx_buttons = {}
        self.ofx_buttons_current = False
        self.ofx_title = None
        self.ofx_pager = ""
        self.ofx_slots = {}
        self.ofx_retry = None
        self.ofx_gains = {}
        # Called with (knob index, info dict from FxSession.changed) when an OFX value changes, so the
        # nearby panels can show it like a grading readout. None until the display side sets it.
        self.ofx_listener = None
        self.press_hint = None  # called with the time of each fresh Bt/Mf/Tk press on Color
        self.node_dispatched = None
        # Called with (panel, [(knob label, value text)], most recent first) when an Edit reframe lands.
        self.reframe_listener = None
        self.reframe_source = "kb"
        self.extra_bank = None
        self.remote_color = None
        self.offline_color_status = "Open the Edit page"
        self.edit_fast = False
        self.edit_cut_track = None
        self.edit_marker_color = None
        self.jog_timecode = None
        self.reframe_selection = None
        self.reframe_name = ""
        self.reframe_locked = False
        self.reframe_fine = False
        self.reframe_values = {}
        self.reframe_message = ""
        self.reframe_message_until = 0.0
        self.page = "color"
        self.marker_status = ""
        self.marker_status_until = 0.0
        self.bt_tap = None
        self.bt_hold_since = None
        self.bt_blocked = False
        self.screensaver_message = None
        self.screensaver_message_until = 0.0
        self.rows = {}
        self.connected = set(PANELS)
        self.buttons = {}
        self.paired = {}
        self.pulses = deque()
        self.clip_selection = None
        self.mf_pending = deque()
        self.mf_bank = None
        self.mf_switch = None
        self.mf_notice = None
        self.tool = GRADE
        self.last_tool = None
        self.tool_keys = False
        self.tracker_keys = False
        self.grade = False
        self.next_pulse = 0.0
        self.menu_deadline = 0.0
        self.grade_rows = set()
        self.started = False
        self.selection_interrupted = False
        self.active = False
        self.offset_hop = None
        self.kb_page_target = None
        self.kb_a_tap_at = None
        self.feedback_epoch = 0
        self.readouts = Readouts(self.paint)
        self.fine = False
        self.clear_wipe()

    def set_page(self, page, now):
        self.set_active(False, now)
        self.page = page
        self.marker_status = ""
        self.reframe_selection = None
        self.reframe_name = ""
        self.reframe_locked = False
        self.reframe_fine = False
        self.edit_cut_track = None
        self.edit_marker_color = None
        self.reframe_values.clear()
        self.reframe_message = ""
        self.rows.clear()
        self.grade_rows.clear()
        self.mf_bank = None
        self.offset_hop = None
        self.selection_interrupted = True
        for panel, geometry in PANELS.items():
            for display in range(geometry.displays):
                for row in range(geometry.rows):
                    self.paint(panel, display, row)

    def show_marker_status(self, message, now):
        self.marker_status = message
        self.marker_status_until = now + MARKER_MESSAGE_TIME
        self.paint("bt", 0, 0)
        self.paint("mf", 0, 0)

    def show_jog_timecode(self, timecode):
        if timecode != self.jog_timecode:
            self.jog_timecode = timecode
            self.paint("mf", 1, 1)

    def set_navigation_filters(self, track, color):
        if (track, color) != (self.edit_cut_track, self.edit_marker_color):
            self.edit_cut_track, self.edit_marker_color = track, color
            self.paint("tk", 0, 1)

    def set_reframe_selection(self, clip_id, name="", locked=False):
        if (clip_id, name, locked) == (self.reframe_selection, self.reframe_name, self.reframe_locked):
            return
        clip_changed = clip_id != self.reframe_selection
        self.reframe_selection, self.reframe_name, self.reframe_locked = clip_id, name, locked
        self.reframe_message = ""
        self.paint("kb", 0, 0)
        if self.tk_preset:
            self.paint("tk", 0, 0)
        if clip_changed:
            self.reframe_values.clear()
            for row in range(1, PANELS["kb"].rows):
                self.paint("kb", 0, row)
            if self.tk_preset:
                for row in (1, 2, 3):
                    self.paint("tk", 0, row)

    def show_reframe_feedback(self, index, value, message, now):
        if message:
            self.reframe_message = message
            self.reframe_message_until = now + MARKER_MESSAGE_TIME
        if value is not None and value_hold(self.preferences):
            self.reframe_message = ""
            self.reframe_values[index] = value, now + value_hold(self.preferences)
            self.paint_reframe(index)
            if self.reframe_listener is not None:
                recent = sorted(((until, knob) for knob, (_, until) in self.reframe_values.items() if until > now),
                                reverse=True)
                order = [index] + [knob for _, knob in recent if knob != index]
                self.reframe_listener(self.reframe_source, [(REFRAME_CONTROLS[knob].label, self.reframe_values[knob][0])
                                                            for knob in order if REFRAME_CONTROLS[knob] is not None])
        self.paint("kb", 0, 0)
        if self.tk_preset:
            self.paint("tk", 0, 0)

    def apply_preferences(self, preferences):
        if self.stock or self.preferences == preferences:
            return
        previous, self.preferences = self.preferences, preferences
        if previous.assignments != preferences.assignments or previous.mf_cursor != preferences.mf_cursor:
            self.release_mouse("mf")
        if self.assigned_keys and (previous.assignments != preferences.assignments
                                   or previous.tk_layout != preferences.tk_layout):
            self.assigned_keys.clear()
        if self.playback and previous.mf_playback_shortcuts != preferences.mf_playback_shortcuts:
            self.playback.clear()
        if previous.tk_layout != preferences.tk_layout:
            self.tk_use_standard_wheels = False
        if getattr(previous, "mf_cursor", "off") != getattr(preferences, "mf_cursor", "off"):
            self.mf_cursor_changed()
        if self.pointer is not None and previous.mf_cursor_feel != preferences.mf_cursor_feel:
            self.pointer.reset_motion()
        if previous.tk_a_action != preferences.tk_a_action or previous.tk_layout != preferences.tk_layout:
            self.set_tk_a_modes(offset=False, cursor=False)
            for row in range(PANELS["tk"].rows):
                self.paint("tk", 0, row)
        changed_motion = self.motion_controls.apply_preferences(preferences)
        offset_changed = any(getattr(previous, key) != getattr(preferences, key)
                             for key in ("mf_color_offset", "offset_speed", "offset_ball_speed", "resolve_fine"))
        self.mf_color_offset = preferences.mf_color_offset
        self.offset_speed = preferences.offset_speed
        if previous.assignments != preferences.assignments or previous.tk_layout != preferences.tk_layout:
            self.motion_controls.clear()
            self.mf_pending.clear()
            self.ripple_controls.clear()
            self.clear_readouts()
            self.reframe_values.clear()
            self.clear_wipe()
            self.cancel_offset_motion()
            self.refresh_controls()
            for row in range(PANELS["tk"].rows):
                self.paint("tk", 0, row)
        if changed_motion or offset_changed:
            self.hdr_fraction.clear()
            self.cancel_offset_motion()
            self.paint("mf", 1, 2)
        if changed_motion or previous.wipe_speed != preferences.wipe_speed:
            self.clear_wipe()
        if value_hold(previous) != value_hold(preferences):
            self.readouts.hold = value_hold(preferences)
            self.clear_readouts()
            self.reframe_values.clear()
            for row in range(1, PANELS["kb"].rows):
                self.paint("kb", 0, row)
                if self.tk_preset:
                    for row in (1, 2, 3):
                        self.paint("tk", 0, row)

    def set_active(self, active, now):
        if active == self.active:
            return
        was_cursor = self.mf_cursor_active()
        if self.active:
            self.release_mouse()
        self.active = active
        if was_cursor != self.mf_cursor_active():
            self.mf_cursor_changed()
        elif was_cursor:
            if self.pointer is not None:
                self.pointer.reset_precision()
            self.paint("mf", 1, 2)  # Always: the ring line says whether it scrolls or keeps its job
            self.paint("mf", 1, 3)
        self.ripple_controls.clear()
        self.reset_bt_gesture(self.buttons.get("bt", 0) & BT_AB)
        self.screensaver_message = None
        if self.page == "edit":
            self.edit_fast = False
            self.reframe_fine = False
            self.paint("mf", 1, 3)
            self.paint("kb", 0, 0)
            if not active:
                self.show_jog_timecode(None)
                self.set_reframe_selection(None)
        if not active:
            if self.assigned_keys:
                self.assigned_keys.clear()
            if self.playback:
                self.playback.clear()
            self.tracker_keys = False
            self.motion_controls.clear()
            for panel, index in dict.fromkeys(self.paired.values()):
                self.host.button(panel, index, False)
            self.paired.clear()
            self.selection_interrupted = self.selection_interrupted or self.is_transitioning(now)
            self.pulses.clear()
            self.clip_selection = None
            self.kb_page_target = None
            self.kb_a_tap_at = None
            self.mf_pending.clear()
            self.mf_switch = None
            self.mf_notice = None
            self.next_pulse = 0.0
            self.menu_deadline = 0.0
            self.grade = False
            self.cancel_offset_motion()
            self.clear_readouts()
            self.fine = False
            self.clear_wipe()
        else:
            self.resume_tool_selection(now)
        self.refresh_controls()

    def reset_project(self):
        """Clear native aliases and labels before attaching to a different project."""
        self.release_mouse()
        if self.assigned_keys:
            self.assigned_keys.clear()
        if self.playback:
            self.playback.clear()
        self.rows.clear()
        self.offset_hop = None
        self.clip_selection = None
        self.tool = GRADE
        self.extra_bank = None
        self.last_tool = None
        self.tool_keys = False
        self.tracker_keys = False
        self.mf_bank = None
        self.started = False
        for row in range(PANELS["tk"].rows):
            self.paint("tk", 0, row)

    def module_connection_changed(self, name, connected, now):
        self.release_mouse(name)
        if self.assigned_keys:
            self.assigned_keys.release_missing(name, 0)
        if name == "tk":
            self.ripple_controls.clear()
        if connected:
            self.connected.add(name)
            if name in ("kb", "bt"):
                self.resume_tool_selection(now)
        else:
            self.connected.discard(name)
            self.buttons.pop(name, None)
            for source, target in list(self.paired.items()):
                if name in (source[0], target[0]):
                    self.host.button(*target, False)
                    del self.paired[source]
            for key in tuple(self.rows):
                if key[0] == name:
                    del self.rows[key]
            if name in ("kb", "bt"):
                if self.is_transitioning(now) or self.offset_hop is not None:
                    self.selection_interrupted = True
                self.pulses.clear()
                self.clip_selection = None
                self.next_pulse = 0.0
                self.kb_page_target = None
                self.offset_hop = None
                self.clear_wipe()
            if name == "kb":
                self.grade_rows.clear()
                self.grade = False
                self.fine = False
                self.kb_a_tap_at = None
                self.reframe_fine = False
            if name == "bt":
                self.reset_bt_gesture(0)
            if name == "mf":
                if self.playback:
                    self.playback.clear()
                if self.pointer is not None:
                    self.pointer.reset_precision()
                self.mf_pending.clear()
                self.mf_switch = None
                self.mf_bank = None
                self.cancel_offset_motion()
                if self.page == "edit":
                    self.edit_fast = False
                    self.paint("mf", 1, 3)
            self.clear_readouts()
        if self.stock or name == "tk":
            for display in range(PANELS[name].displays):
                for row in range(PANELS[name].rows):
                    self.paint(name, display, row)
        self.refresh_controls()

    def resume_tool_selection(self, now):
        if self.host is None or not self.active or self.stock or self.page != "color" or "bt" not in self.connected:
            return
        if self.selection_interrupted and "kb" not in self.connected:
            return
        if not self.started or self.selection_interrupted:
            self.started = True
            self.selection_interrupted = False
            self.select_tool(self.tool, now, keep_keys=True)

    def select_tool(self, tool, now, *, keep_keys=False):
        if "bt" not in self.connected:
            return
        if tool in CLIP_TOOLS and "kb" not in self.connected:
            if self.log:
                self.log("Soft Clip requires both Element Bt and Kb")
            return
        self.selection_interrupted = False
        self.offset_hop = None
        self.kb_page_target = None
        self.clear_wipe()
        self.release_tool_buttons()
        self.extra_bank = None
        self.tracker_keys = False
        self.tool = tool
        if not keep_keys:
            self.tool_keys = False
        self.grade = False
        self.grade_rows.clear()
        self.clear_readouts()
        self.pulses.clear()
        self.clip_selection = None
        if tool in CLIP_TOOLS:
            self.clip_selection = ClipSelection(deque(MASTER_TITLES), set())
        else:
            self.pulses.extend((tool.menu, tool.key))
        self.next_pulse = now
        self.menu_deadline = now + MENU_TIMEOUT
        self.refresh_controls()

    def confirmed_clip_tool(self):
        kb = CLIP_TITLES.get(self.native_text("kb", 0).casefold())
        bt = CLIP_TITLES.get(self.native_text("bt", 0).casefold())
        return kb if kb == bt else None

    def clip_menu_key(self, rows):
        """Find a single physical key carrying the requested native label."""
        names = {self.tool.native_bank.casefold(), self.tool.label.casefold()}
        matches = []
        for row in rows:
            cells = native_menu_cells(self.rows.get(("bt", 0, row), BLANK))
            if cells is None:
                continue
            labels, _ = cells
            matches.extend((row - 1) * 3 + slot for slot, label in enumerate(labels)
                           if label.rstrip(" >").casefold() in names)
        if len(matches) == 1:
            return matches[0]
        return None

    def advance_clip_selection(self, now):
        request = self.clip_selection
        if self.confirmed_clip_tool() == self.tool:
            self.clip_selection = None
            self.last_tool = self.tool
            self.refresh_controls()
            return
        if not request.confirming:
            title = self.native_text("bt", 0)
            if request.menu is None:
                # The two verified clip banks expose shortcuts to each other on Bt.
                if self.confirmed_clip_tool() is not None:
                    key = self.clip_menu_key(range(1, PANELS["bt"].rows))
                    if key is not None:
                        self.pulse("bt", key)
                        request.confirming = True
                        request.deadline = now + MENU_TIMEOUT
                        return
                # Inspect the current master first when its rows are already visible.
                for menu, label in MASTER_TITLES.items():
                    if title == label:
                        request.menus.remove(menu)
                        request.menus.appendleft(menu)
                        break
            elif title == MASTER_TITLES[request.menu]:
                key = self.clip_menu_key(request.rows)
                if key is not None:
                    self.pulse("bt", key)
                    request.confirming = True
                    request.deadline = now + MENU_TIMEOUT
                    return
            if request.menu is not None and now < request.deadline:
                return
            if request.menus:
                request.menu = request.menus.popleft()
                request.rows.clear()
                if title == MASTER_TITLES[request.menu]:
                    request.rows.update(range(1, PANELS["bt"].rows))
                else:
                    self.pulse("bt", request.menu)
                request.deadline = now + MENU_TIMEOUT
                self.next_pulse = now + PULSE_DELAY
                return
        if now >= request.deadline:
            if self.log:
                self.log(f"Resolve did not confirm {self.tool.label}. Returning to Primary A.")
            self.select_tool(GRADE, now, keep_keys=self.tool_keys)

    def confirmed_grading_tool(self, rows=None):
        rows = self.rows if rows is None else rows
        title = plain(rows.get(("kb", 0, 0), BLANK)).strip()
        if title == plain(rows.get(("bt", 0, 0), BLANK)).strip():
            return NATIVE_GRADING_TOOLS.get(title)
        return None

    def select_kb_page(self, title, now):
        if (not {"kb", "bt"} <= self.connected or self.is_transitioning(now)
                or self.offset_hop is not None):
            return
        tool = NATIVE_GRADING_TOOLS[title]
        if self.extra_bank is not None:
            self.extra_bank = None
            self.clear_readouts()
            self.refresh_controls()
        if self.confirmed_grading_tool() == tool and (tool != GRADE or self.grade):
            return
        self.select_tool(tool, now, keep_keys=True)
        self.kb_page_target = title
        self.paint("kb", 0, 0)

    def release_tool_buttons(self):
        for source, target in list(self.paired.items()):
            if target[0] in ("kb", "bt"):
                self.host.button(*target, False)
                del self.paired[source]

    def pulse(self, panel, key):
        if self.host.button(panel, key, True):
            self.host.button(panel, key, False)
            return True
        return False

    def advance(self, now):
        if not self.active or self.stock:
            return
        if self.bt_hold_since is not None and now - self.bt_hold_since >= SCREENSAVER_HOLD:
            self.bt_hold_since = None
            self.screensaver_message = self.toggle_screensaver(now)
            self.screensaver_message_until = now + SCREENSAVER_MESSAGE_TIME
            self.paint("bt", 0, 0)
        if self.screensaver_message and now >= self.screensaver_message_until:
            self.screensaver_message = None
            self.paint("bt", 0, 0)
        if self.marker_status and now >= self.marker_status_until:
            self.marker_status = ""
            self.paint("bt", 0, 0)
            self.paint("mf", 0, 0)
        if self.page != "color":
            if self.page == "edit":
                for index, (_, until) in tuple(self.reframe_values.items()):
                    if now >= until:
                        del self.reframe_values[index]
                        self.paint_reframe(index)
                if self.reframe_message and now >= self.reframe_message_until:
                    self.reframe_message = ""
                    self.paint("kb", 0, 0)
                    if self.tk_preset:
                        self.paint("tk", 0, 0)
            return
        if self.hdr_tool_notice is not None and now >= self.hdr_tool_notice[1]:
            self.hdr_tool_notice = None
            self.paint("bt", 0, 0)
        if self.mf_notice is not None and now >= self.mf_notice[1]:
            self.mf_notice = None
            self.paint("mf", 0, 0)
        for index, (_, expires) in tuple(self.hdr_feedback.items()):
            if now >= expires:
                del self.hdr_feedback[index]
                self.paint("kb", 0, index // 3 + 1)
        if self.host is None:
            return
        self.readouts.expire(now)
        self.advance_offset(now)
        self.advance_mf(now)
        if now < self.next_pulse:
            return
        if self.clip_selection is not None:
            self.advance_clip_selection(now)
            return
        if self.pulses:
            if len(self.pulses) == 1:
                native = plain(self.rows.get(("bt", 0, 0), BLANK)).strip()
                if native != MASTER_TITLES[self.tool.menu]:
                    if now >= self.menu_deadline:
                        self.pulses.clear()
                        if self.log:
                            self.log(f"Resolve did not confirm the menu for {self.tool.label}")
                        if self.tool != GRADE:
                            self.select_tool(GRADE, now, keep_keys=self.kb_page_target is not None)
                        else:
                            self.refresh_controls()
                    return
                self.grade_rows.clear()
            key = self.pulses.popleft()
            self.pulse("bt", key)
            self.next_pulse = now + PULSE_DELAY
            if not self.pulses and self.log:
                self.log(f"Selected {self.tool.label}")
            return
        if self.kb_page_target is not None:
            if self.native_text("kb", 0) == self.native_text("bt", 0) == self.kb_page_target:
                self.kb_page_target = None
                self.refresh_controls()
            elif now >= self.menu_deadline:
                if self.log:
                    self.log(f"Resolve did not confirm Kb page {self.kb_page_target}")
                self.kb_page_target = None
                current = self.confirmed_grading_tool()
                if current is not None:
                    self.tool = current
                elif self.tool != GRADE:
                    self.select_tool(GRADE, now, keep_keys=True)
                    return
                self.refresh_controls()
            else:
                return
        self.confirm_grade()
        visible_tool = self.confirmed_clip_tool() or LAST_TOOL_BANKS.get(
            (self.native_text("kb", 0), self.native_text("bt", 0))
        )
        if visible_tool is not None:
            self.last_tool = visible_tool
        if self.native_text("kb", 0) == WIPE_BANK:
            self.advance_wipe(now)

    def native_text(self, panel, row):
        return plain(self.rows.get((panel, 0, row), BLANK)).strip()

    def native_offset_index(self):
        if "kb" not in self.connected:
            return None
        title = self.native_text("kb", 0)
        if title == "Primary" and self.native_text("kb", 3).endswith("Master Offset"):
            return 8
        if title == "Log" and self.native_text("kb", 2) == "Master Offset":
            return 3
        return None

    def native_offset_rgb_indices(self):
        index = self.native_offset_index()
        row = 4 if index == 8 else 1
        if index is None or self.native_text("kb", row).split() != ["R", "Offset", "G", "Offset", "B", "Offset"]:
            return None
        return (9, 10, 11) if index == 8 else (0, 1, 2)

    def primary_adjustments(self):
        return ({"kb", "bt"} <= self.connected
                and self.native_text("kb", 0) == self.native_text("bt", 0) == "Primary Adj"
                and self.native_text("bt", 3).endswith("Primary >"))

    @property
    def offset_available(self):
        return (self.active and not self.stock and (self.offset_hop is not None
                or self.native_offset_index() is not None or self.primary_adjustments()))

    def offset_ball(self, x, y, now):
        x = self.motion_controls.move("mf", 0, x, now, "offset")
        y = self.motion_controls.move("mf", 1, y, now, "offset")
        if not (x or y):
            return
        speed = self.preferences.offset_ball_speed * (self.preferences.resolve_fine if self.fine else 1)
        self.offset_input(now, self.rgb_offset_delta(x, y, speed))

    @staticmethod
    def rgb_offset_delta(x, y, speed):
        # Red is above centre on Resolve's wheel. Blue is to the right and green to the left.
        # The three relative changes sum to zero before Resolve's rounding and clipping.
        sideways = x * math.sqrt(3) / 2
        return ColorOffset(-y * speed, (y / 2 - sideways) * speed, (y / 2 + sideways) * speed)

    def cancel_offset_motion(self):
        if self.offset_hop is not None:
            self.offset_hop.pending.clear()
            self.offset_hop.restore_at = 0.0

    def offset_input(self, now, delta):
        if self.is_transitioning(now):
            return
        if self.offset_hop is None:
            index = self.native_offset_index()
            if index is not None:
                self.send_offset(index, delta, now)
                return
            if not self.primary_adjustments():
                return
            self.begin_primary_hop("Primary Adj", now)
        self.offset_hop.pending.append((now, delta))

    def primary_menu_ready(self, title):
        if title == "Primary Adj":
            return self.primary_adjustments()
        return ({"kb", "bt"} <= self.connected and self.native_offset_index() == 8
                and self.native_text("bt", 0) == "Primary"
                and self.native_text("bt", 4).endswith("Primary Adj >"))

    def begin_primary_hop(self, source, now):
        self.release_tool_buttons()
        self.offset_hop = OffsetHop(self.rows.copy(), deque(maxlen=128), now + MENU_TIMEOUT, source)
        self.pulse("bt", 11 if source == "Primary" else 8)

    def advance_offset(self, now):
        hop = self.offset_hop
        if hop is None:
            return
        if hop.restoring and self.primary_menu_ready(hop.source):
            self.offset_hop = None
            self.refresh_controls()
            for timestamp, change in hop.pending:
                if now - timestamp < MENU_TIMEOUT:
                    if isinstance(change, PrimaryKnob):
                        self.primary_knob_input(now, change)
                    else:
                        self.offset_input(now, change)
            return

        if not hop.restoring and self.primary_menu_ready(hop.destination):
            while hop.pending:
                timestamp, change = hop.pending[0]
                if now - timestamp >= MENU_TIMEOUT:
                    hop.pending.popleft()
                    continue
                target = change.bank if isinstance(change, PrimaryKnob) else "Primary"
                if target != hop.destination:
                    hop.restore_at = now
                    break
                hop.pending.popleft()
                if isinstance(change, PrimaryKnob):
                    self.send_primary_knob(change, now)
                else:
                    self.send_offset(8, change, now)
                hop.restore_at = now + OFFSET_IDLE
            if now >= hop.restore_at:
                hop.restoring = True
                hop.deadline = now + MENU_TIMEOUT
                self.pulse("bt", 11 if hop.destination == "Primary" else 8)
            return

        if now >= hop.deadline:
            self.offset_hop = None
            self.refresh_controls()
            if self.log:
                self.log("Resolve did not confirm the temporary Primary bank switch")

    def primary_knob_input(self, now, change):
        if self.offset_hop is None:
            source = self.native_text("kb", 0)
            if source not in ("Primary", "Primary Adj") or not self.primary_menu_ready(source):
                return
            if source == change.bank:
                self.send_primary_knob(change, now)
                return
            self.begin_primary_hop(source, now)
        self.offset_hop.pending.append((now, change))

    def send_primary_knob(self, change, now):
        if change.delta is None:
            self.pulse("kb", change.native)
        elif self.send_motion("kb", change.native, change.delta):
            self.readouts.move("kb", value_target("kb", change.bank, change.physical, change.native), now)

    def mixed_primary_knob(self, index, movement, now):
        bank = self.color_knob_bank()
        if bank is None or index >= len(KNOBS):
            return False
        group = self.assigned_group("Color", "kb", bank)
        action = group.configured(self.preferences.assignments, index)
        cross = action.startswith(("a:", "b:"))
        if not cross and self.offset_hop is None:
            return False
        if action == OFF or self.is_transitioning(now):
            return True
        self.assigned_primary(index, action, movement, now, bank)
        return True

    def assigned_primary(self, index, action, movement, now, bank):
        primary_a = action.startswith("a:") if ":" in action else bank == "Primary A"
        target = int(action.split(":")[-1])
        native = KNOBS[target][1] if primary_a else target
        if movement is not None:
            movement = self.motion_controls.move("kb", index, movement, now, "rgb" if bank == RGB_GROUP else "knobs")
            if self.fine:
                movement *= self.preferences.resolve_fine
            if not movement:
                return
        change = PrimaryKnob("Primary" if primary_a else "Primary Adj", index, native, movement)
        # A confirmed Primary A needs no bank hop or navigation footer.
        if (bank == RGB_GROUP and primary_a and self.offset_hop is None and self.grade
                and self.confirmed_grading_tool() == GRADE):
            self.send_primary_knob(change, now)
        else:
            self.primary_knob_input(now, change)

    def send_offset(self, index, delta, now, *, feedback_panel="mf"):
        if delta is None:
            self.pulse("kb", index)
            return
        if isinstance(delta, ColorOffset):
            indices = self.native_offset_rgb_indices()
            if indices is None:
                return
            accepted = False
            for channel, movement in zip(indices, (delta.red, delta.green, delta.blue)):
                if movement:
                    accepted = self.send_motion("kb", channel, movement) or accepted
        else:
            accepted = self.send_motion("kb", index, delta)
        if accepted:
            if feedback_panel == "tk":
                self.readouts.move("tk", ValueTarget(1, 2, OFFSET_FIELDS), now)
            else:
                self.record_motion("mf", 2, 2, now)

    def advance_mf(self, now):
        confirmed = native_menu(self.rows.get(("mf", 0, 0), BLANK))
        if self.mf_switch is not None:
            menu, deadline = self.mf_switch
            if confirmed != menu and now < deadline:
                return
            if confirmed != menu:
                if any(shortcut.label in MF_VERIFIED_ACTIONS for _, shortcut in self.mf_pending):
                    self.mf_notice = ("Action unavailable", now + 1.5)
                    self.paint("mf", 0, 0)
                self.mf_pending.clear()
                if self.log:
                    self.log("Resolve did not confirm the requested Mf menu")
            self.mf_switch = None

        while self.mf_pending:
            timestamp, shortcut = self.mf_pending[0]
            if now - timestamp >= MENU_TIMEOUT:
                self.mf_pending.popleft()
                if shortcut.label in MF_VERIFIED_ACTIONS:
                    self.mf_notice = ("Action unavailable", now + 1.5)
                    self.paint("mf", 0, 0)
                continue
            if confirmed != shortcut.menu_button:
                self.pulse("mf", shortcut.menu_button)
                self.mf_switch = shortcut.menu_button, timestamp + MENU_TIMEOUT
                return
            key = shortcut.native_key
            if labels := MF_VERIFIED_ACTIONS.get(shortcut.label):
                key = native_menu_slot((self.rows.get(("mf", 0, row), BLANK) for row in range(1, 5)), labels)
                if key is None:
                    return
            if (self.pulse("mf", key) and self.node_dispatched is not None
                    and shortcut.label in ("Prev Node", "Next Node", "Add Serial", "Add Par.", "Add Layer",
                                           "Delete Node")):
                self.node_dispatched(now)
            self.mf_pending.popleft()
            if not self.mf_pending and self.mf_bank is not None and confirmed != self.mf_bank:
                self.pulse("mf", self.mf_bank)
                self.mf_switch = self.mf_bank, now + MENU_TIMEOUT

    def confirm_grade(self):
        if self.offset_hop is not None:
            return
        # Grade aliases are enabled only after Resolve has shown its Primary bank.
        title = plain(self.rows.get(("kb", 0, 0), BLANK)).strip()
        labels = " ".join(plain(self.rows.get(("kb", 0, row), BLANK)).lower()
                          for row in (2, 3))
        labels = re.sub(r"[^a-z]+", " ", labels)
        matched = (self.active and self.offset_hop is None and self.tool == GRADE and title == "Primary"
                   and {0, 2, 3} <= self.grade_rows
                   and all(word in labels for word in ("contrast", "pivot", "hue", "sat", "offset")))
        if matched != self.grade:
            self.grade = matched
            self.refresh_controls()
            if matched and self.log:
                self.log("Primary A ready. Mf ring controls Master Offset.")

    def on_display(self, panel, display, row, payload):
        key = panel, display, row
        if self.page != "color":
            self.paint(*key)
            return
        bank_changed = key == ("kb", 0, 0) and plain(payload).strip() != self.native_text("kb", 0)
        if bank_changed:
            self.clear_wipe()
        if key == ("mf", 0, 0) and native_menu(payload) != native_menu(self.rows.get(key, BLANK)):
            for other_row in range(1, 5):
                self.rows.pop(("mf", 0, other_row), None)
        self.rows[key] = payload
        if panel == "bt" and display == 0 and row and self.clip_selection is not None:
            self.clip_selection.rows.add(row)
        if bank_changed and self.offset_hop is None:
            self.clear_readouts()
            if self.tk_preset:
                for trackball_row in range(PANELS["tk"].rows):
                    self.paint("tk", 0, trackball_row)
        if panel == "kb" and not self.pulses:
            self.grade_rows.add(row)
        self.paint(*key)
        if key == ("bt", 0, 0):
            self.paint("kb", 0, 0)
        if (panel == "kb" and row in (0, 2, 3)) or (panel == "bt" and row in (0, 3, 4)):
            self.paint("mf", 1, 4)
        if self.mf_color_offset and ((panel == "kb" and row in (0, 1, 2, 3, 4))
                                     or (panel == "bt" and row in (0, 3, 4))):
            self.paint("mf", 1, 2)

    def clear_readouts(self, *, replacing_fx=False):
        self.feedback_epoch += 1
        if not replacing_fx:
            self.invalidate_ofx_buttons()
        self.readouts.clear()
        if self.hdr_tool_notice is not None:
            self.hdr_tool_notice = None
            self.paint("bt", 0, 0)
        rows = {index // 3 + 1 for index in self.hdr_feedback}
        self.hdr_feedback.clear()
        self.hdr_fraction.clear()
        for row in rows:
            self.paint("kb", 0, row)

    def hdr_knob(self, index):
        return (self.set_hdr_black_offset is not None
                and self.assignment("Color", "kb", HDR_GROUP, index) == HDR_BLACK_OFFSET)

    def hdr_label(self, index):
        return self.hdr_feedback.get(index, ("Black Ofs", 0))[0]

    def extra_knob_input(self, index, movement, now, captured_at):
        if self.is_transitioning(now):
            return
        if self.extra_bank == RGB_LGG:
            action = self.configured("Color", "kb", RGB_GROUP, index)
            if action == OFF:
                return
            if action.startswith(("a:", "b:")):
                # The native connection accepts fractional movement. Only drags need whole pixels.
                self.assigned_primary(index, action, movement, now, RGB_GROUP)
                return
        captured = now if captured_at is None else captured_at
        if movement is not None:
            group = "rgb" if self.extra_bank == RGB_LGG else "knobs"
            movement = self.motion_controls.move("kb", index, movement, now, group)
            if self.extra_bank == OFX_KNOBS:
                # Scale before pointer_steps so a slow slider can accumulate fractional turns.
                movement *= self.ofx_gains.get(index, 1.0)
            if self.fine:
                movement *= self.preferences.resolve_fine
            movement = self.pointer_steps(index, movement, now)
            if not movement:
                return
        else:
            self.hdr_fraction.pop(index, None)
        if self.extra_bank == HDR_PAGE:
            field = self.hdr_slots.get(index)
            if field == BLACK_OFFSET and self.set_hdr_black_offset is not None:
                self.set_hdr_black_offset(index, movement, captured)
            elif field is not None and self.set_rgb_channel is not None:
                self.set_rgb_channel(field, index, movement, captured)
        elif self.extra_bank == RGB_LGG:
            if action == HDR_BLACK_OFFSET:
                if self.set_hdr_black_offset is not None:
                    self.set_hdr_black_offset(index, movement, captured)
            elif action in RGB_LABELS and self.set_rgb_channel is not None:
                self.set_rgb_channel(action, index, movement, captured)
        elif self.ofx_retry is not None:
            # A failed inspector read has no knob targets. This gesture requests a fresh read only.
            self.ofx_retry(captured)
        elif self.ofx_slots and self.set_ofx_param is not None:
            if index in self.ofx_slots:
                # A turn drags the parameter; a knob press clicks that row's reset button.
                self.set_ofx_param(index, movement, captured)
        elif not self.ofx_title and movement is not None and self.configured("Color", "kb", OFX_GROUP, index) == OFX_STRENGTH:
            self.set_ofx_strength(index, movement, captured)

    def pointer_steps(self, index, movement, now):
        if not movement:
            return 0
        residual, last = self.hdr_fraction.get(index, (0.0, now))
        expiry = 1.0 if self.extra_bank == RGB_LGG and self.preferences.resolve_rgb.sensitivity < .1 else .3
        if not 0 <= now - last <= expiry or residual * movement < 0:
            residual = 0.0
        total = residual + movement
        if math.isclose(total, round(total), rel_tol=0, abs_tol=1e-12):
            total = round(total)
        steps = math.trunc(total)
        self.hdr_fraction[index] = (total - steps, now)
        return steps

    def hdr_input(self, index, movement, now, captured_at):
        if self.is_transitioning(now) or self.offset_hop is not None:
            return
        if movement is not None:
            movement = self.motion_controls.move("kb", index, movement, now)
            if self.fine or (self.host is None and self.buttons.get("kb", 0) & (1 << KB_A)):
                movement *= self.preferences.resolve_fine
            if self.host is not None:
                movement = self.pointer_steps(index, movement, now)
            if not movement:
                return
        else:
            self.hdr_fraction.pop(index, None)
        self.set_hdr_black_offset(index, movement, now if captured_at is None else captured_at)

    def show_hdr_feedback(self, index, value, status, now):
        hold = value_hold(self.preferences) if value is not None else 1.5
        if hold:
            label = format(value, "f") if value is not None else status
            self.hdr_feedback[index] = label, now + hold
            self.paint("kb", 0, index // 3 + 1)

    def show_hdr_tool_notice(self, message, now):
        self.hdr_tool_notice = (message, now + 1.5)
        self.paint("bt", 0, 0)

    def record_motion(self, panel, physical, native, now):
        bank = self.native_text("kb", 0)
        if panel == "kb" and self.grade:
            bank = "Grade"
        if panel == "kb" and not self.grade and bank not in NATIVE_READOUT_ROWS:
            return
        self.readouts.move(panel, value_target(panel, bank, physical, native), now)

    def paint(self, panel, display, row):
        emit = self.emit
        if self.urgent_emit and (row == 0 or self.live_readout_row(panel, display, row)):
            emit = self.urgent_emit
        emit(panel, display, row, self.feedback(panel, display, row))

    def live_readout_row(self, panel, display, row):
        if self.page == "edit":
            if panel == "mf":
                return display == 1 and row == 1
            return (panel == "kb" or panel == "tk" and self.tk_preset) and bool(self.reframe_values)
        if self.page == "color":
            if self.remote_color is not None:
                return bool(self.remote_color.readouts)
            if panel == "mf":
                return display == 1 and row == 4
            return bool(self.readouts.visible(panel, 1 if panel == "tk" else row))
        return False

    def paint_reframe(self, target):
        group = self.assigned_group("Edit", "kb", "Knobs")
        for row in {1 + i // 3 for i in group.slots
                    if group.configured(self.preferences.assignments, i) == str(target)}:
            self.paint("kb", 0, row)
        if self.tk_preset:
            for row, targets in TK_REFRAME_ROWS.items():
                if target in targets:
                    self.paint("tk", 0, row)

    def assignment(self, page, panel, group, index):
        return selected(self.preferences.assignments, page, panel, group, index)

    def assigned_group(self, page, panel, name):
        return groups()[page, panel, name]

    def configured(self, page, panel, name, index):
        return self.assigned_group(page, panel, name).configured(self.preferences.assignments, index)

    def wheel_name(self):
        return "ripple" if self.ripple else "tk"

    @property
    def tk_preset(self):
        return not self.ripple and not self.stock and self.preferences.tk_layout == "baselight"

    @property
    def tk_film_grade(self):
        return self.tk_film_grade_available and not self.tk_use_standard_wheels

    @property
    def tk_film_grade_available(self):
        title = self.offset_hop.source if self.offset_hop is not None else self.native_text("kb", 0)
        return (self.tk_preset and self.grade and "kb" in self.connected
                and title == "Primary")

    def color_knob_bank(self):
        if self.offset_hop is not None:
            return "Primary A" if self.offset_hop.source == "Primary" else "Primary B"
        if self.grade:
            return "Primary A"
        if self.native_text("kb", 0) == "Primary Adj":
            return "Primary B"
        return None

    def color_button_group(self, panel, index):
        if panel == "tk" and index in RESET_BUTTONS:
            return self.wheel_name(), "Reset buttons"
        if panel == "kb" and index < len(KNOBS) and (bank := self.color_knob_bank()):
            return panel, bank
        if (panel, index) == ("mf", 20):
            return panel, "Offset"
        return None

    def color_button_index(self, panel, index):
        group = self.color_button_group(panel, index)
        if group is None:
            return index
        target = self.assignment("Color", *group, 2 if (panel, index) == ("mf", 20) else index)
        if not target and group[1] == "Reset buttons" and index % 2 == 0:
            dial = self.assignment("Color", group[0], "Dials" if self.ripple else "Rings",
                                   DIALS[index // 2 - 1])
            if dial:
                target = OFF if dial == OFF else str((int(dial) // 3 + 1) * 2)
        return None if target == OFF else (int(target) if target and group[1] != "Offset" else index)

    def assigned_labels(self, row_bytes, page, panel, name, row):
        profile = self.preferences.assignments
        if not profile:
            return row_bytes
        for column, index in enumerate(range((row - 1) * 3, row * 3)):
            if (self.show_warp_buttons and panel in ("bt", "mf")
                    and self.assignment("Global", panel, WARP_GROUP, index) == WARP_SHORTCUT):
                row_bytes = with_box(row_bytes, column, "Warp")
                continue
            if (page, panel, name) == ("Color", "bt", "Tools") and (switch := self.ofx_button(index)):
                label = switch.display(self.preferences.labels_only) if self.ofx_buttons_current else "Re-arm FX"
                row_bytes = with_box(row_bytes, column, label)
                continue
            action = self.assignment(page, panel, name, index)
            if action == OFF:
                row_bytes = with_box(row_bytes, column, "" if page == "Edit" else "-")
                continue
            if action:
                group = self.assigned_group(page, panel, name)
                label = "Circle Win" if action == CIRCLE_WINDOW else group.name(action)
                if action == OFX_KNOBS and self.extra_bank == OFX_KNOBS and self.ofx_pager:
                    label = "Next Page"  # pressing it again turns the effect's page
                kind, _, color = action.partition(":")
                if kind in ("timeline", "clip"):
                    label = ("TL " if kind == "timeline" else "Clip ") + CLIP_COLOR_LABELS.get(color, color)
                if action in MF_NATIVE_KEYS:
                    label = MF_NATIVE_KEYS[action].label[:LABEL_WIDTH]
                if action in KEY_LABELS:
                    label = KEY_LABELS[action][:LABEL_WIDTH]
                if action.startswith(("a:", "b:")):
                    label = label[:LABEL_WIDTH]
                row_bytes = with_box(row_bytes, column, label)
        return row_bytes

    def bt_node_actions(self):
        if self.native_text("bt", 0) != "Node" or "mf" not in self.connected:
            return {}
        rows = [self.rows.get(("bt", 0, row), BLANK) for row in range(1, 5)]
        actions = {}
        for preferred, (action, shortcut) in enumerate(BT_NODE_NAVIGATION.items(), 9):
            labels = MF_VERIFIED_ACTIONS[shortcut.label]
            slot = native_menu_slot(rows, labels)
            # Some Resolve versions omit navigation from Bt Node Keys. Use spare bottom-row buttons.
            cells = native_menu_cells(rows[preferred // 3])
            if slot is None and cells and not cells[0][preferred % 3]:
                slot = preferred
            if slot is not None:
                actions[slot] = action
        return actions

    def feedback(self, panel, display, row):
        native = self.rows.get((panel, display, row), BLANK)
        if self.stock:
            return native
        if panel == "tk" and self.cursor_mode:
            return self.cursor_feedback(row)
        if panel == "mf" and display == 1 and self.mf_cursor_active():
            return self.mf_cursor_feedback(row)
        if self.page == "color" and self.host is None:
            if self.remote_color is not None:
                return self.remote_color.feedback(panel, display, row)
            title = self.offline_color_status if self.active else "Paused: focus Resolve"
            return line(title.center(ROW_BYTES)) if row == 0 else BLANK
        if self.page != "color":
            if self.page == "edit" and panel == "tk":
                if self.tk_preset:
                    return self.tk_reframe_feedback(row)
                if row == 0:
                    return line("Edit - Navigate".center(ROW_BYTES))
                if row == 1:
                    cuts = f"Cuts V{self.edit_cut_track}" if self.edit_cut_track else "Cuts All"
                    default = (cuts, self.edit_marker_color or "Markers", "Clip Ends")
                    group = self.assigned_group("Edit", "tk", "Rings")
                    labels = []
                    for i, label in zip(DIALS, default):
                        action = self.assignment("Edit", "tk", "Rings", i)
                        if action:
                            label = "" if action == OFF else group.name(action)
                        labels.append(label)
                    return next(grid(labels))
                buttons = self.assigned_group("Edit", "tk", "Buttons")
                if any(is_resolve_key(self.assignment("Edit", "tk", "Buttons", i)) for i in buttons.slots):
                    def caption(i):
                        if self.show_warp_buttons and self.assignment("Global", "tk", WARP_GROUP, i) == WARP_SHORTCUT:
                            return "Warp"
                        action = buttons.configured(self.preferences.assignments, i)
                        return buttons.name(action) if action != OFF else ""
                    if row in (2, 3):
                        return next(grid(tuple(caption(i) for i in range(row - 1, 7, 2))))
                    if row == 4:
                        return line(f"A {caption(0)[:12]:<13} B {caption(7)[:12]}")
                if row == 3:
                    return line("Ring left: back / right: next")
                if row == 4:
                    if any(self.assignment("Edit", "tk", "Buttons", i) for i in self.assigned_group(
                            "Edit", "tk", "Buttons").slots):
                        return line("Custom buttons: see Settings")
                    return self.tk_a_legend(line("A Cut Track / B Marker Color"))
                return BLANK
            if self.page == "edit" and panel == "kb":
                if row == 0:
                    if self.reframe_selection:
                        name = normalize("NFKD", self.reframe_name).encode("ascii", "ignore").decode("ascii")
                        title = " ".join(name.split()) or "Edit - Reframe"
                        if self.reframe_locked:
                            title = f"Locked: {title}"
                        elif self.reframe_fine:
                            title = f"Fine: {title}"
                    else:
                        title = "Select one video clip"
                    title = title[:ROW_BYTES]
                    return line((self.reframe_message or title).center(ROW_BYTES))
                labels = self.assigned_labels(REFRAME_ROWS[row - 1], "Edit", "kb", "Knobs", row)
                for index in range((row - 1) * 3, row * 3):
                    target = self.configured("Edit", "kb", "Knobs", index)
                    if target != OFF and int(target) in self.reframe_values:
                        labels = with_box(labels, index % 3, self.reframe_values[int(target)][0])
                return labels
            if panel == "mf" and display == 1 and self.page == "edit":
                action = self.assignment("Edit", "mf", "Ring", 2)
                if action == OFF:
                    return BLANK
                if row == 0:
                    return line((self.assigned_group("Edit", "mf", "Ring").name(action)
                                 if action else "Timeline Jog").center(ROW_BYTES))
                if row == 1 and self.jog_timecode:
                    return line(f"Last jog: {self.jog_timecode}")
                if row == 3:
                    if action == NATIVE_MF_RING:
                        return line("Ring: Resolve controls" if self.host else "Native ring unavailable")
                    if action and action != "jog":
                        return line("Ring left: back / right: next")
                    return line("Ring: ~1/4 sec per tick" if self.edit_fast else "Ring: Variable jog")
                if row == 4 and action in ("", "jog"):
                    return line("Hold A for fast jog")
                return BLANK
            if self.page == "edit" and display == 0 and panel in EDIT_MARKER_ROWS:
                if row:
                    return self.assigned_labels(EDIT_MARKER_ROWS[panel][row - 1], "Edit", panel, "Buttons", row)
                if panel == "bt" and self.screensaver_message:
                    return line(self.screensaver_message.center(ROW_BYTES))
                return line((self.marker_status or "Edit - Shortcuts").center(ROW_BYTES))
            if (panel, display, row) == ("bt", 0, 0):
                title = "Waiting for Resolve page" if self.page == "paused" else "Switch to Edit or Color"
                return line(title.center(ROW_BYTES))
            return BLANK
        if self.offset_hop is not None and panel in ("kb", "bt"):
            native = self.offset_hop.rows.get((panel, display, row), BLANK)
        if panel == "tk":
            return self.trackball_feedback(row, native)
        if panel == "bt":
            if row == 0:
                if self.screensaver_message:
                    return line(self.screensaver_message.center(ROW_BYTES))
                if self.hdr_tool_notice is not None:
                    return line(self.hdr_tool_notice[0].center(ROW_BYTES))
                if self.tracker_keys:
                    return line("A Prim A   Tracker   B Back")
                if self.tool_keys:
                    title = plain(native).strip()
                    tool = NATIVE_GRADING_TOOLS.get(title)
                    if tool is not None:
                        title = tool.label
                    return line(f"{title[:14]:<14} A Prim A B Tools")
                title = "Tools" if self.tool == GRADE else self.tool.label
                if self.extra_bank == RGB_LGG:
                    title = "RGB LGG"
                elif self.extra_bank == HDR_PAGE:
                    title = "HDR"
                elif self.extra_bank == OFX_KNOBS:
                    title = self.ofx_title or "OFX"
                    if len(title) > 13 and len(title.split()) > 1:  # Color Space Transform -> CST
                        title = "".join(word[0] for word in title.split() if word[0].isalnum()).upper()
                    title = title[:13]
                return line(f"A Prim A {title:^13} B Keys")
            if self.tracker_keys:
                labels = next(grid(tuple(TRACKER_ACTIONS.values()))) if row == 1 else BLANK
                return self.assigned_labels(labels, "Color", "bt", "Tracker", row)
            if not self.tool_keys:
                return self.assigned_labels(TOOL_ROWS[row - 1], "Color", "bt", "Tools", row)
            formatted = native_menu_row(native)
            for index, action in self.bt_node_actions().items():
                if index // 3 + 1 == row:
                    formatted = with_box(formatted, index % 3, BT_NODE_NAVIGATION[action].label)
            return self.assigned_labels(formatted, "Color", "bt", "Keys", row)
        if panel == "kb":
            return self.knob_feedback(row, native)
        if panel == "mf" and display == 0 and row == 0 and self.mf_notice is not None:
            return line(self.mf_notice[0].center(ROW_BYTES))
        if panel == "mf" and display == 0 and self.mf_bank is None:
            if row == 0:
                return line("A Timeline  Shortcuts  B Nodes")
            return self.assigned_labels(MF_ROWS[row - 1], "Color", "mf", "Shortcuts", row)
        if panel == "mf" and display == 0:
            if row == 0:
                return line("A Back   Timeline   B Nodes" if self.mf_bank == MENU_A
                            else "A Timeline   Nodes   B Back")
            rows = MF_NATIVE_ROWS[self.mf_bank]
            menu = native_menu(self.rows.get(("mf", 0, 0), BLANK))
            formatted = native_menu_row(native) if menu == self.mf_bank else rows[row - 1]
            return self.assigned_labels(formatted, "Color", "mf", MF_BANK_NAMES[self.mf_bank], row)
        if panel == "mf" and display == 1:
            if self.configured("Color", "mf", "Offset", 2) == NATIVE_MF_RING:
                if row == 0:
                    return line(NATIVE_MF_LABEL.center(ROW_BYTES))
                if row == 4:
                    return line("Ring: Resolve controls")
                if row != 2 or not self.mf_color_offset:
                    return native
            if row == 0:
                return line("Master Offset".center(ROW_BYTES))
            if row == 2 and self.active and not self.mf_color_offset:
                return line("RGB ball: enable in Settings")
            if (row == 2 and self.mf_color_offset and self.active
                    and (self.native_offset_rgb_indices() is not None or self.primary_adjustments()
                         or self.offset_hop is not None)):
                return line("Ball: Color Offset")
            if row == 4:
                if self.assignment("Color", "mf", "Offset", 2) == OFF:
                    return line("Ring: Disabled")
                if not self.active:
                    return line("Paused: focus Resolve")
                if self.pulses or self.kb_page_target or self.clip_selection:
                    return line("Switching bank...")
                if not self.offset_available:
                    return line("Offset: Primary A/B or Log")
                readouts = self.readouts.visible("mf", row)
                if readouts:
                    return line("Offset " + " ".join(format(value, "f") for value in readouts[0][1]))
                return line("Ring: Offset")
            return BLANK
        return native

    def knob_feedback(self, row, native):
        if self.extra_bank is not None:
            if row == 0:
                # Laid out like the grading pages: Fine on the left, the page name centred, and for
                # effects with more than one page the page number in the right corner.
                if self.extra_bank == RGB_LGG:
                    title, pager = "RGB Lift Gamma Gain", ""
                elif self.extra_bank == HDR_PAGE:
                    title, pager = "HDR Wheels", ""
                else:
                    title, pager = self.ofx_title or "OFX", self.ofx_pager
                return line(f"{'Fine' if self.fine else '':<5}{title[:22]:^22}{pager:>5}")
            group = RGB_GROUP if self.extra_bank == RGB_LGG else HDR_PAGE if self.extra_bank == HDR_PAGE else OFX_GROUP
            start = (row - 1) * 3
            labels = next(grid(tuple(
                self.hdr_feedback.get(i, (self.extra_knob_label(group, i), 0))[0]
                for i in range(start, start + 3))))
            if group == RGB_GROUP:
                for target, values in self.readouts.visible("kb", row):
                    labels = with_box(labels, target.column, format(values[0], "f"))
            return labels
        if self.grade:
            native = KNOB_ROWS[row - 1] if row else native
        if row == 0:
            for index in range(1, 5):
                for _, values in self.readouts.visible("kb", index):
                    if len(values) == 3:
                        labels = tuple(f"{name} {value:f}" for name, value in zip("RGB", values))
                        if all(len(label) <= LABEL_WIDTH for label in labels):
                            return next(grid(labels))
            if self.clip_selection:
                return line(f"Opening {self.tool.label}")
            if self.kb_page_target:
                return line(f"Switching to {NATIVE_GRADING_TOOLS[self.kb_page_target].label}")
            page = self.confirmed_grading_tool(self.offset_hop.rows if self.offset_hop is not None else None)
            if page in (GRADE, PRIMARY_ADJ):
                return line(f"{'Fine' if self.fine else '':<5}{page.label:^22}")
            if self.fine:
                return line(f"Fine  {plain(native).strip()}")
            return native
        if not self.grade:
            native = native_menu_row(native)
        readouts = self.readouts.visible("kb", row)
        if readouts and not self.grade:
            bank = (self.native_text("kb", 0) if self.offset_hop is None else
                    plain(self.offset_hop.rows.get(("kb", 0, 0), BLANK)).strip())
            bank_rows = NATIVE_READOUT_ROWS.get(bank, ())
            if bank_rows and row <= len(bank_rows):
                native = bank_rows[row - 1]
        if bank := self.color_knob_bank():
            native = self.assigned_labels(native, "Color", "kb", bank, row)
        for target, values in readouts:
            native = with_box(native, target.column, "RGB" if len(values) == 3 else format(values[0], "f"))
        for column in range(3):
            index = (row - 1) * 3 + column
            if self.hdr_knob(index):
                native = with_box(native, column, self.hdr_label(index))
        return native

    def extra_knob_label(self, group, index):
        if group == HDR_PAGE:
            field = self.hdr_slots.get(index)
            return hdr_label(field) if field else ""
        action = self.configured("Color", "kb", group, index)
        if group == RGB_GROUP:
            if action == HDR_BLACK_OFFSET:
                return "Black Ofs"
            return self.assigned_group("Color", "kb", group).actions.get(action, "")
        if self.ofx_slots:
            return self.ofx_slots.get(index, ("", ""))[1]
        if self.ofx_title:
            return ""
        return "Strength" if action == OFX_STRENGTH else ""

    def ofx_button(self, index):
        if (self.extra_bank == OFX_KNOBS and not self.tool_keys and not self.tracker_keys
                and not fx_reserved(self.preferences.assignments, index)):
            return self.ofx_buttons.get(index)
        return None

    def invalidate_ofx_buttons(self):
        # Keep the positions reserved until the next read. Never fire an underlying tool by mistake.
        if self.ofx_buttons_current:
            self.ofx_buttons_current = False
            if self.extra_bank == OFX_KNOBS:
                for row in {i // 3 + 1 for i in self.ofx_buttons}:
                    self.paint("bt", 0, row)

    def bind_ofx_slots(self, title, pager, slots, gains=None, switches=None, retry=None):
        """Show the bound effect's parameters on Kb: {index: (key, short label)}; pager is "2/3" or ""."""
        self.ofx_title = title
        self.ofx_pager = pager
        self.ofx_slots = dict(slots)
        self.ofx_retry = retry
        self.ofx_gains = dict(gains or {})
        if switches is not None:
            self.ofx_buttons = dict(switches)
        self.ofx_buttons_current = bool(switches)
        self.hdr_fraction.clear()
        if self.extra_bank == OFX_KNOBS:
            self.refresh_controls()  # Kb rows, and the Bt title and Next Page key

    def enter_ofx(self):
        """Switch Kb to the (still empty) OFX pages; the caller reads the effect next."""
        if self.extra_bank != OFX_KNOBS:
            self.ofx_buttons.clear()
        self.clear_readouts()
        self.ofx_title = None
        self.ofx_pager = ""
        self.ofx_slots = {}
        self.ofx_retry = None
        self.ofx_gains.clear()
        self.extra_bank = OFX_KNOBS
        self.refresh_controls()

    def hdr_page_knob(self):
        """Where Black Offset sits on the HDR page: its knob in the HDR shortcut bank, else the first."""
        return next((index for index in range(12)
                     if self.assignment("Color", "kb", HDR_GROUP, index) == HDR_BLACK_OFFSET), 0)

    def enter_hdr_page(self, sliders):
        """Kb shows the HDR palette's sliders while it is open (Follow palettes)."""
        if "kb" not in self.connected or self.extra_bank == OFX_KNOBS:
            return False
        if self.extra_bank == RGB_LGG and any(
                self.configured("Color", "kb", RGB_GROUP, i) == HDR_BLACK_OFFSET for i in range(12)):
            # Opening HDR for a mixed-bank knob must leave the other eleven knobs in place.
            return False
        slots = hdr_slots(sliders, self.hdr_page_knob())
        if self.extra_bank == HDR_PAGE and slots == self.hdr_slots:
            return False
        self.clear_readouts()
        self.hdr_slots = slots
        self.extra_bank = HDR_PAGE
        self.refresh_controls()
        return True

    def leave_hdr_page(self):
        if self.extra_bank != HDR_PAGE:
            return False
        self.extra_bank = None
        self.hdr_slots = {}
        self.clear_readouts()
        self.refresh_controls()
        return True

    def follow_palette(self, label, now):
        """Switch Bt and Kb to the tool for a palette clicked in Resolve, as its Bt key would."""
        if (self.is_transitioning(now) or self.offset_hop is not None or not {"kb", "bt"} <= self.connected
                or self.extra_bank == OFX_KNOBS):
            return False
        tool = GRADE if label == "Primary A" else next((tool for tool in TOOLS if tool.label == label), None)
        if tool is None:
            return False
        if self.extra_bank == HDR_PAGE:
            self.leave_hdr_page()
        if tool == GRADE and self.tool in (GRADE, PRIMARY_ADJ):
            return False
        if self.tool == tool:
            return False
        self.select_tool(tool, now, keep_keys=self.tool_keys)
        return True

    def leave_ofx(self, notice, now):
        """Drop back to the normal Color layout on the same node, e.g. when it has no effect."""
        if self.extra_bank != OFX_KNOBS:
            return
        self.extra_bank = None
        self.ofx_title = None
        self.ofx_pager = ""
        self.ofx_slots = {}
        self.ofx_retry = None
        self.ofx_gains.clear()
        self.ofx_buttons.clear()
        self.clear_readouts()
        self.refresh_controls()
        self.show_hdr_tool_notice(notice, now)

    def trackball_feedback(self, row, native):
        if self.tk_offset_active and row:
            native = {1: next(grid(("Offset", "Offset", "Offset"))), 2: BLANK,
                      3: line("A Lift/Gam/Gain        B Bypass"), 4: native}[row]
        elif self.tk_a_offset_available and row == 3:
            native = line("A Offset               B Bypass")
        if self.tk_film_grade:
            if row == 0:
                return line("Baselight-style | Primary A")
            native = {
                1: next(grid(("Contrast", "Pivot", "Offset"))),
                2: next(grid(("Lift", "Gamma", "RGB Offset"))),
                3: self.tk_a_legend(line("A Lift/Gam/Gain        B Bypass")),
                4: BLANK,
            }[row]
        if not row:
            return native
        if not plain(native).strip():
            if row == 1:
                native = next(grid(("Lift", "Gamma", "Gain")))
            elif row == 3:
                native = line("A Alternate            B Bypass")
        if row == 3 and self.tk_film_grade_available and self.tk_use_standard_wheels:
            native = line("A Baselight-style      B Bypass")
        if row == 3:
            native = self.tk_a_legend(native)
        readouts = self.readouts.visible("tk", 1)
        rgb = any(len(values) == 3 for _, values in readouts)
        if row == 4 and not rgb and not self.tk_film_grade:
            group = self.assigned_group("Color", "tk", "Rings")
            profile = self.preferences.assignments
            if any(group.selected(profile, i) for i in group.slots):
                return next(grid(tuple(group.name(group.configured(profile, i)) for i in group.slots)))
        if row > 1:
            if not rgb:
                return native
            native = BLANK
        for target, values in readouts:
            if len(values) == 3:
                label = ("RGB" if row == 1 else f"{'RGB'[row - 2]} {values[row - 2]:f}")
                native = with_box(native, target.column, label)
            elif row == 1:
                native = with_box(native, target.column, format(values[0], "f"))
        return native

    # Tk A options for the Nudge default layout ----------------------------------------------------------

    @property
    def tk_a_free(self):
        return (not self.ripple and not self.stock and not self.tk_preset and not self.tk_a_warp)

    @property
    def tk_a_offset_available(self):
        return self.tk_a_free and self.preferences.tk_a_action == "offset" and self.page == "color"

    @property
    def tk_offset_active(self):
        return self.tk_offset_mode and self.tk_a_offset_available

    def set_tk_a_modes(self, *, offset, cursor):
        if (offset, cursor) == (self.tk_offset_mode, self.cursor_mode):
            return
        if self.cursor_mode and not cursor and self.pointer is not None:
            self.release_mouse("tk")
            if not self.mouse_holds:
                self.pointer.release()
        self.tk_offset_mode, self.cursor_mode = offset, cursor
        self.motion_controls.clear()
        self.clear_readouts()
        for row in range(PANELS["tk"].rows):
            self.paint("tk", 0, row)

    def tk_offset_motion(self, deltas, now):
        """Offset mode: every ball moves RGB Offset and every ring moves Master Offset."""
        deltas = tuple(deltas) + (0,) * (9 - len(deltas))
        if self.is_transitioning(now):
            return
        x = sum(deltas[index] for index in (0, 3, 6))
        y = sum(deltas[index] for index in (1, 4, 7))
        if x or y:
            x = self.motion_controls.move("tk", 6, x, now, "offset")
            y = self.motion_controls.move("tk", 7, y, now, "offset")
            if x or y:
                speed = self.preferences.offset_ball_speed * (self.preferences.resolve_fine if self.fine else 1)
                # Native Tk Y increases toward red, unlike the Mf offset conversion.
                self.offset_input(now, self.rgb_offset_delta(x, -y, speed))
        ring = sum(deltas[index] for index in DIALS)
        if ring:
            ring = self.motion_controls.move("tk", 8, ring, now) * self.offset_speed
            if self.fine:
                ring *= self.preferences.resolve_fine
            if ring:
                self.offset_input(now, ring)

    def mf_cursor_active(self):
        """Settings → Mf cursor: the Mf ball, ring and reset dots drive the mouse on their own, always or
        only while Resolve isn't the window in front."""
        if self.stock:
            return False
        choice = getattr(self.preferences, "mf_cursor", "off")
        return choice in ("on", "scroll") or (choice == "outside" and not self.active)

    def mf_cursor_changed(self):
        self.release_mouse("mf")
        if self.preferences.mf_cursor == "scroll":
            self.cancel_offset_motion()
            if self.cancel_jog:
                self.cancel_jog()
        if self.pointer is not None and not self.cursor_mode:
            self.pointer.release()
        self.motion_controls.clear()
        for row in range(PANELS["mf"].rows):
            self.paint("mf", 1, row)

    def mf_cursor_keeps_ring(self):
        """Only the original Always mode retains the assigned ring inside Resolve."""
        return self.active and self.preferences.mf_cursor != "scroll"

    def mf_cursor_ring_label(self):
        if not self.mf_cursor_keeps_ring():
            return "Ring scrolls"
        if self.page == "edit":
            action = self.assignment("Edit", "mf", "Ring", 2)
            if action == OFF:
                return ""
            name = self.assigned_group("Edit", "mf", "Ring").name(action) if action else "Timeline Jog"
            return f"Ring: {name}"
        if self.configured("Color", "mf", "Offset", 2) == NATIVE_MF_RING:
            return f"Ring: {NATIVE_MF_LABEL}"
        return "Ring: Master Offset"

    def mf_cursor_feedback(self, row):
        labels = []
        for index, default in MF_CURSOR_CLICKS.items():
            action = self.mf_dot_action(index)
            labels.append(self.assigned_group(self.page.title(), "mf", MF_DOTS).name(action)
                          if action else default)
        dots = "Dots: " + " / ".join(labels)
        if labels == ["left", "right"]:
            dots += " click"
        return {0: line("Mf cursor".center(ROW_BYTES)),
                1: line("Ball moves the pointer"),
                2: line(self.mf_cursor_ring_label()[:ROW_BYTES]),
                3: line(dots)}.get(row, BLANK)

    def mf_dot_action(self, index):
        if self.active and self.assigned_keys and self.page in ("edit", "color"):
            return self.assignment(self.page.title(), "mf", MF_DOTS, index)
        return ""

    def press_mouse(self, source, button):
        if self.pointer is None:
            from element_pointer import Pointer
            self.pointer = Pointer()
        if button not in self.mouse_holds.values():
            self.pointer.click(button, True)
        self.mouse_holds[source] = button

    def release_mouse(self, panel=None, current=0):
        # Multiple dots may be holding the same button. Only release the last owner's click.
        for source in tuple(self.mouse_holds):
            if panel is not None and (source[0] != panel or current & (1 << source[1])):
                continue
            button = self.mouse_holds.pop(source)
            if button not in self.mouse_holds.values():
                self.pointer.click(button, False)

    def cursor_input(self, panel, current, changes, report, captured_at, fresh):
        """Tk A toggles cursor control when chosen in Settings. Returns the report left for the layout, or None."""
        a_pressed = panel == "tk" and changes & current & (1 << TK_A)
        if a_pressed and fresh and self.tk_a_free and self.preferences.tk_a_action == "cursor" and (
                self.cursor_mode or self.page == "color"):
            self.set_tk_a_modes(offset=False, cursor=not self.cursor_mode)
            return None
        mf_own = panel == "mf" and self.mf_cursor_active()
        if not self.cursor_mode and not mf_own:
            return report
        if self.pointer is None:
            from element_pointer import Pointer
            self.pointer = Pointer()
        deltas = tuple(report["deltas"])
        if panel == "mf":
            x, y, ring = (deltas + (0, 0, 0))[:3]
            keep_ring = mf_own and self.mf_cursor_keeps_ring()
            if fresh:
                precision = mf_own and self.preferences.mf_cursor_feel == "precision"
                if x or y:
                    self.pointer.move(x, y, precision=precision)
                if ring and not keep_ring:
                    self.pointer.scroll(ring, precision_at=captured_at if precision else None)
            return {**report, "deltas": (0, 0, ring if keep_ring else 0) + deltas[3:]}
        deltas += (0,) * (9 - len(deltas))
        for index in RESET_BUTTONS:
            if fresh and changes & current & (1 << index):
                self.press_mouse((panel, index), "left" if index % 2 else "right")
        if fresh:
            x = sum(deltas[index] for index in (0, 3, 6))
            y = sum(deltas[index] for index in (1, 4, 7))
            if x or y:
                self.pointer.move(x, y)
            ring = sum(deltas[index] for index in DIALS)
            if ring:
                self.pointer.scroll(ring)
        return None

    def cursor_feedback(self, row):
        return {0: line("Cursor control".center(ROW_BYTES)),
                1: next(grid(("Pointer", "Pointer", "Pointer"))),
                2: line("Rings scroll"),
                3: line("A Exit   Dots: left / right"),
                4: line("Mf ball moves it too" if "mf" in self.connected else "")}.get(row, BLANK)

    @property
    def tk_a_warp(self):
        return (self.show_warp_buttons
                and self.assignment("Global", "tk", WARP_GROUP, TK_A) == WARP_SHORTCUT)

    def tk_a_legend(self, row):
        """Name a Global Warp shortcut on Tk A in place of the A action it replaces."""
        if not self.tk_a_warp:
            return row
        text = plain(row)
        if not text.startswith("A "):
            return with_box(row, 0, "A Warp")
        b_label = text.rfind(" B ")
        rest = text[b_label:].rstrip() if b_label > 0 else ""
        return line("A Warp".ljust(ROW_BYTES - len(rest)) + rest)

    def tk_reframe_feedback(self, row):
        if row == 0:
            title = ("Track locked" if self.reframe_locked else "Edit - Tk Reframe" if self.reframe_selection
                     else "Select one video clip")
            return line((self.reframe_message or title).center(ROW_BYTES))
        if row == 4:
            return line("Middle/Right Dots Reset")
        first_ring = self.configured("Edit", "tk", "Rings", 2)
        navigation = "" if first_ring == OFF else self.assigned_group("Edit", "tk", "Rings").name(first_ring)
        labels = [navigation if row == 1 else ""]
        labels.extend(self.reframe_values.get(index, (REFRAME_CONTROLS[index].label,))[0]
                      for index in TK_REFRAME_ROWS[row])
        return next(grid(labels))

    def refresh_controls(self):
        if self.stock:
            return
        for panel in ("bt", "kb", "mf"):
            for row in range(PANELS[panel].rows):
                self.paint(panel, 0, row)
        for row in range(PANELS["mf"].rows) if self.page == "edit" or self.mf_cursor_active() else (0, 2, 4):
            self.paint("mf", 1, row)
        if self.tk_preset:
            for row in range(PANELS["tk"].rows):
                self.paint("tk", 0, row)

    def is_transitioning(self, now):
        return bool(self.pulses or self.kb_page_target or self.clip_selection) or now < self.next_pulse

    def navigate_edit(self, action, delta, timestamp, *, fast=False):
        if action == "jog" and self.jog_edit:
            self.jog_edit(delta, fast, timestamp)
        elif action in ("cuts", "markers", "clip") and self.jump_edit:
            self.jump_edit(action, delta, timestamp)

    def run_edit_button(self, action, now, captured_at=None, *, source=None):
        if is_resolve_key(action):
            self.press_resolve_key(action, now, captured_at, source=source)
            return
        kind, _, value = action.partition(":")
        if kind in ("timeline", "clip") and self.mark_edit:
            self.show_marker_status(self.mark_edit(kind, value, now), now)
        elif kind == "filter" and self.filter_edit:
            self.filter_edit(value)

    def input(self, panel, report, now, fresh=True, *, captured_at=None):
        current = report["buttons"]
        old = self.buttons.get(panel, 0)
        self.buttons[panel] = current
        changes = old ^ current
        # Releases survive stale reports, bank changes, cursor mode and Ripple modifiers.
        if self.assigned_keys and self.assigned_keys.held:
            self.assigned_keys.release_missing(panel, current)
        if self.mouse_holds:
            self.release_mouse(panel, current)
        if panel == "mf" and not self.stock and changes & current & MF_CURSOR_MASK:
            for index, default in MF_CURSOR_CLICKS.items():
                bit = 1 << index
                if not changes & current & bit:
                    continue
                action = self.mf_dot_action(index)
                if not action and not self.mf_cursor_active():
                    continue
                changes &= ~bit
                if not fresh or action == OFF:
                    continue
                if is_resolve_key(action):
                    self.press_resolve_key(action, now, captured_at, source=(panel, index))
                elif not action or action in ("mouse-left", "mouse-right"):
                    self.press_mouse((panel, index), action.removeprefix("mouse-") or default)
        if panel in ("tk", "mf") and not self.stock and (
                self.cursor_mode or (panel == "mf" and self.mf_cursor_active())
                or (self.active and panel == "tk" and changes & current & (1 << TK_A))):
            report = self.cursor_input(panel, current, changes, report,
                                       now if captured_at is None else captured_at, fresh)
            if report is None:
                return
            if panel == "mf" and self.mf_cursor_active():
                # The reset dots clicked; the Mf's other buttons keep their jobs.
                current &= ~MF_CURSOR_MASK
                changes &= ~MF_CURSOR_MASK
        if not self.active:
            return
        if (not self.stock and self.host is None and panel == "mf" and self.page in ("color", "edit")
                and changes & MF_PLAYBACK_MASK):
            captured = now if captured_at is None else captured_at
            if self.playback:
                order = (MF_STOP, MF_PLAY_REVERSE, MF_PLAY_FORWARD)
                for index in reversed(order):
                    if not current & (1 << index):
                        self.playback.release(MF_PLAYBACK_KEYS[index])
            if not (fresh and changes & current & MF_PLAYBACK_MASK and 0 <= now - captured < 0.15):
                return
            if self.cancel_jog:
                self.cancel_jog()
            if self.remote_color is not None:
                self.remote_color.cancel_timeline()
            if self.playback and self.preferences.mf_playback_shortcuts:
                for index in order:
                    if not changes & current & (1 << index):
                        continue
                    key = MF_PLAYBACK_KEYS[index]
                    conflict = self.assigned_keys and any(key in keys for keys in self.assigned_keys.held.values())
                    missing_stop = (index != MF_STOP and current & (1 << MF_STOP)
                                    and MF_PLAYBACK_KEYS[MF_STOP] not in self.playback.held)
                    if conflict or missing_stop or not self.playback.press(key):
                        self.show_marker_status("Transport unavailable", now)
                return
            for index in MF_PLAYBACK:
                if changes & current & (1 << index):
                    key = MF_PLAYBACK_KEYS[index]
                    if not self.script_playback_key or not self.script_playback_key(key, captured):
                        self.show_marker_status("Transport unavailable", now)
                    break
            return
        if self.page == "color" and self.host is None:
            if panel == "bt" and self.toggle_screensaver is not None:
                self.bt_gesture(old & BT_AB, current & BT_AB, now, fresh)
                changes &= ~BT_AB
            if self.remote_color is not None:
                captured = now if captured_at is None else captured_at
                self.remote_color.input(panel, current, changes, report["deltas"], now, fresh, captured)
            return
        if panel == "tk" and self.ripple and not self.stock:
            self.ripple_controls.input(current, changes, report["deltas"], now, fresh,
                                       now if captured_at is None else captured_at)
            return
        if not self.stock and self.page == "color":
            kb_a_change = changes & (1 << KB_A) if panel == "kb" else 0
            solo_a = not (changes & ~kb_a_change) and not any(report["deltas"])
            if not solo_a:
                self.kb_a_tap_at = None
            if kb_a_change:
                self.kb_a_input(bool(current & kb_a_change), now, fresh, solo_a)
                changes &= ~kb_a_change
        if panel == "bt" and not self.stock and self.toggle_screensaver is not None:
            self.bt_gesture(old & BT_AB, current & BT_AB, now, fresh)
            changes &= ~BT_AB
        if panel == "mf" and self.page == "edit" and changes & (1 << MENU_A):
            self.edit_fast = fresh and bool(current & (1 << MENU_A))
            self.paint("mf", 1, 3)
        if panel == "kb" and self.page == "edit" and changes & (1 << KB_A):
            self.reframe_fine = fresh and bool(current & (1 << KB_A))
            self.paint("kb", 0, 0)
        indices = range(PANELS[panel].buttons)
        if (panel == "mf" and self.playback and self.page in ("color", "edit")
                and self.preferences.mf_playback_shortcuts and changes & MF_PLAYBACK_MASK):
            # One USB report can contain both edges. End old keys before new presses,
            # and lead with K when two buttons land together, even for J (index 13).
            order = (MF_STOP, MF_PLAY_REVERSE, MF_PLAY_FORWARD)
            indices = [i for i in reversed(order) if not current & (1 << i)]
            indices += [i for i in order if current & (1 << i)]
            indices += [i for i in range(PANELS[panel].buttons) if i not in MF_PLAYBACK]
        for index in indices:
            bit = 1 << index
            if changes & bit:
                self.button(panel, index, bool(current & bit), now, fresh, captured_at=captured_at)
        if not fresh or (not self.stock and panel == "mf" and changes & current & MF_PLAYBACK_MASK):
            return
        deltas = report["deltas"]
        if self.page == "edit":
            input_time = now if captured_at is None else captured_at
            if panel == "mf" and len(deltas) >= 3 and deltas[2]:
                action = self.configured("Edit", "mf", "Ring", 2)
                if action == NATIVE_MF_RING:
                    if self.host is not None:
                        self.send_motion(panel, 2, deltas[2])
                    elif self.jog_edit is not None:
                        self.navigate_edit("jog", deltas[2], input_time, fast=self.edit_fast)
                else:
                    self.navigate_edit(action, deltas[2], input_time, fast=self.edit_fast)
            elif panel == "tk":
                for index, delta in enumerate(deltas):
                    if not delta:
                        continue
                    if self.tk_preset and index in EDIT_TK_AXES:
                        if self.reframe_edit:
                            ticks = self.motion_controls.move("tk", index, delta, now) * self.preferences.reframe_speed
                            if ticks:
                                self.reframe_input(EDIT_TK_AXES[index], ticks, now, "tk")
                    elif index in DIALS:
                        self.navigate_edit(self.configured("Edit", "tk", "Rings", index),
                                           delta, input_time)
            elif panel == "kb" and self.reframe_edit:
                for index, delta in enumerate(deltas[:len(REFRAME_KNOBS)]):
                    if delta and (target := self.configured("Edit", "kb", "Knobs", index)) != OFF:
                        ticks = delta * self.preferences.reframe_speed
                        if self.reframe_fine:
                            ticks *= self.preferences.resolve_fine
                        self.reframe_input(int(target), ticks, now)
        if self.page != "color":
            return
        if panel == "mf" and not self.stock:
            x, y = (deltas + (0, 0))[:2]
            if self.mf_color_offset and (x or y):
                self.offset_ball(x, y, now)
            deltas = (0, 0) + deltas[2:]
        elif panel == "tk" and self.tk_film_grade:
            x, y = (deltas[6:] + (0, 0))[:2]
            self.move_tk_offset(x, y, now)
            deltas = deltas[:6] + (0, 0) + deltas[8:]
        elif panel == "tk" and self.tk_offset_active:
            self.tk_offset_motion(deltas, now)
            return
        for index, movement in enumerate(deltas):
            if movement:
                self.move(panel, index, movement, now, captured_at=captured_at)

    def kb_a_input(self, pressed, now, fresh, alone):
        if pressed:
            if fresh:
                self.fine = True
                self.kb_a_tap_at = now if alone else None
        else:
            started = self.kb_a_tap_at
            self.fine = False
            self.kb_a_tap_at = None
            if fresh and started is not None and now - started < KB_A_TAP_SECONDS:
                self.select_kb_page("Primary", now)
        self.paint("kb", 0, 0)

    def reset_bt_gesture(self, buttons):
        self.bt_tap = None
        self.bt_hold_since = None
        self.bt_blocked = bool(buttons)

    def reframe_input(self, index, delta, now, source="kb"):
        self.reframe_source = source
        message = self.reframe_edit(index, delta, now)
        if message:
            self.show_reframe_feedback(index, None, message, now)

    def bt_gesture(self, previous, buttons, now, fresh):
        if not fresh:
            self.reset_bt_gesture(buttons)
        elif not buttons:
            tap = self.bt_tap
            self.reset_bt_gesture(0)
            if tap is not None:
                self.button("bt", tap, True, now, True)
        elif self.bt_blocked:
            if buttons != BT_AB:
                self.bt_hold_since = None
        elif buttons == BT_AB:
            self.bt_tap = None
            self.bt_hold_since = now
            self.bt_blocked = True
        elif buttons != previous:
            if self.bt_tap is not None:
                # The old button was released as the other was pressed, without overlap.
                self.button("bt", self.bt_tap, True, now, True)
            self.bt_tap = BT_A if buttons == 1 << BT_A else BT_B

    def button(self, panel, index, pressed, now, fresh, *, captured_at=None):
        source = panel, index
        if not pressed:
            if self.assigned_keys and source in self.assigned_keys.held:
                self.assigned_keys.release(source)
            if panel == "mf" and self.playback and index in MF_PLAYBACK_KEYS:
                self.playback.release(MF_PLAYBACK_KEYS[index])
            target = self.paired.pop(source, None)
            if target is not None and target not in self.paired.values():
                self.host.button(*target, False)
            return
        if not fresh:
            return
        if (self.page == "color" and not self.stock and panel == "bt" and (switch := self.ofx_button(index))):
            if not self.ofx_buttons_current or self.set_ofx_switch is None:
                self.show_hdr_tool_notice("Re-arm FX", now)
            elif switch.key is None:
                self.show_hdr_tool_notice(switch.reason, now)
            elif not self.is_transitioning(now) and self.offset_hop is None and not self.mf_pending:
                self.set_ofx_switch(index, now if captured_at is None else captured_at)
            return
        if (self.extra_bank == OFX_KNOBS and panel != "kb"
                and not (source == ("bt", BT_B) and self.ofx_buttons_current)):
            # Bt B only swaps Tools and Keys locally. Keep a verified switch usable on return.
            self.clear_readouts()
        if self.press_hint is not None and panel != "kb" and self.page == "color":
            self.press_hint(now)
        if self.page == "color" and self.host is None:
            if self.remote_color is not None and panel == "bt" and index in (BT_A, BT_B):
                self.remote_color.tool_modifier(index, now)
            return
        if not self.stock and panel == "mf" and index in MF_PLAYBACK:
            if self.cancel_jog:
                self.cancel_jog()
            desktop = self.page in ("color", "edit")
            if self.preferences.mf_playback_shortcuts and (desktop or (index == MF_STOP and self.page != "paused")):
                key = MF_PLAYBACK_KEYS[index]
                if desktop and self.playback:
                    if captured_at is not None and not 0 <= now - captured_at <= 0.25:
                        return
                    if self.assigned_keys and any(key in keys for keys in self.assigned_keys.held.values()):
                        return  # the assigned button owns this key until it is released
                    # Do not turn a step into normal playback if a held Stop was
                    # cancelled by a focus change or was already down on reconnect.
                    if (index != MF_STOP and self.buttons.get("mf", 0) & (1 << MF_STOP)
                            and MF_PLAYBACK_KEYS[MF_STOP] not in self.playback.held
                            and ("mf", MF_STOP) not in self.paired):
                        return
                    native_held = any(("mf", button) in self.paired for button in MF_PLAYBACK)
                    sent = not native_held and self.playback.press(key)
                    if not sent and self.playback.held:
                        return  # never mix native and keyboard events in a chord
                else:
                    sent = self.playback_key and self.playback_key(key)
                if sent:
                    self.cancel_offset_motion()
                    self.clear_readouts()
                    return
        if self.page != "color":
            if self.page == "edit" and panel == "tk" and self.tk_preset and index in EDIT_TK_RESETS:
                if self.reframe_edit:
                    for target in EDIT_TK_RESETS[index]:
                        self.reframe_input(target, None, now)
            elif self.page == "edit" and panel in ("bt", "mf", "tk") and (
                    panel == "tk" or index < 12):
                self.run_edit_button(self.configured("Edit", panel, "Buttons", index), now, captured_at, source=source)
            elif (self.page == "edit" and panel == "kb" and index < len(REFRAME_KNOBS)
                    and self.reframe_edit):
                if (target := self.configured("Edit", "kb", "Knobs", index)) != OFF:
                    self.reframe_input(int(target), None, now)
            elif (panel == "mf" and self.host is not None and
                  (13 <= index <= 17 or (index == 20 and self.page == "edit" and
                   self.configured("Edit", "mf", "Ring", 2) == NATIVE_MF_RING))
                  and self.host.button(panel, index, True)):
                self.paired[source] = source
            return
        if not self.stock:
            if panel == "kb" and index < 12 and self.extra_bank is not None:
                self.extra_knob_input(index, None, now, captured_at)
                return
            if panel == "kb" and self.hdr_knob(index):
                self.hdr_input(index, None, now, captured_at)
                return
            if panel == "kb" and self.mixed_primary_knob(index, None, now):
                return
            if panel == "bt" and index < len(TOOLS):
                if self.tracker_keys:
                    if index < len(TRACKER_ACTIONS):
                        self.open_bt_tool(tuple(TRACKER_ACTIONS)[index], now, captured_at=captured_at)
                    return
                group = "Keys" if self.tool_keys else "Tools"
                chosen = self.assignment("Color", "bt", group, index)
                if chosen == OFF:
                    return
                if chosen or not self.tool_keys:
                    self.open_bt_tool(chosen or str(index), now, captured_at=captured_at, source=source)
                    return
                if action := self.bt_node_actions().get(index):
                    self.open_bt_tool(action, now, captured_at=captured_at)
                    return
            if panel == "mf" and index < len(MF_SOFTKEYS):
                group = MF_BANK_NAMES.get(self.mf_bank, "Shortcuts")
                action = self.configured("Color", "mf", group, index)
                if is_resolve_key(action):
                    self.press_resolve_key(action, now, captured_at, source=source)
                    return
                if action != OFF:
                    shortcut = MF_SOFTKEYS[int(action)] if action.isdecimal() else MF_NATIVE_KEYS[action]
                    self.cancel_offset_motion()
                    if self.mf_bank is not None or shortcut.menu_button == MENU_B:
                        self.clear_readouts()
                    if len(self.mf_pending) < len(MF_SOFTKEYS):
                        self.mf_pending.append((now, shortcut))
                return
            if source == ("tk", TK_A) and self.tk_a_offset_available:
                self.set_tk_a_modes(offset=not self.tk_offset_mode, cursor=False)
                return
            if panel == "tk" and self.tk_offset_active and index in RESET_BUTTONS:
                self.offset_input(now, None)
                return
            if source == ("tk", TK_A) and self.tk_film_grade_available:
                self.tk_use_standard_wheels = not self.tk_use_standard_wheels
                self.motion_controls.clear()
                self.clear_readouts()
                for row in range(PANELS["tk"].rows):
                    self.paint("tk", 0, row)
                return
            if panel == "tk" and self.tk_film_grade and index in (2, 4, 5, 6):
                if not self.is_transitioning(now) and self.offset_hop is None:
                    targets = self.native_offset_rgb_indices() if index == 5 else (FILM_GRADE_RING_RESETS[index],)
                    for target in targets or ():
                        self.pulse("kb", target)
                return
            index = self.color_button_index(panel, index)
            if index is None:
                return
            if source == ("bt", BT_A):
                self.select_tool(GRADE, now)
                return
            if source == ("kb", KB_B):
                self.select_kb_page("Primary Adj", now)
                return
            if source == ("bt", BT_B):
                if self.tracker_keys:
                    self.tracker_keys = False
                else:
                    self.tool_keys = not self.tool_keys
                self.refresh_controls()
                return
            if panel == "mf" and index in (MENU_A, MENU_B):
                self.mf_pending.clear()
                self.mf_switch = None
                self.mf_bank = None if self.mf_bank == index else index
                if self.mf_bank is not None:
                    self.pulse("mf", index)
                    self.mf_switch = index, now + MENU_TIMEOUT
                self.refresh_controls()
                return
            if source == ("mf", 20) and self.configured("Color", "mf", "Offset", 2) != NATIVE_MF_RING:
                self.offset_input(now, None)
                return
            if source == ("mf", 19) and self.mf_color_offset:
                return
            if panel == "mf" and 13 <= index <= 17:
                self.cancel_offset_motion()
                self.clear_readouts()
            if panel in ("kb", "bt") and (self.is_transitioning(now) or self.offset_hop is not None):
                return
            if panel == "kb" and not self.native_text("kb", 0):
                return
            if panel == "kb" and self.tool == GRADE and not self.grade and self.native_text("kb", 0) in ("", "Primary"):
                return
            if panel == "kb" and self.grade:
                index = KNOBS[index][1]
            if source == ("kb", WIPE_KNOB) and self.native_text("kb", 0) == WIPE_BANK:
                self.clear_wipe()
        target = panel, index
        if target in self.paired.values() or self.host.button(*target, True):
            self.paired[source] = target

    def press_resolve_key(self, action, now, captured_at=None, *, source=None):
        """A Resolve keyboard action assigned to a panel button (element_keys.py)."""
        notice = self.show_marker_status if self.page == "edit" else self.show_hdr_tool_notice
        held = self.assigned_keys if source is not None else None
        if (not self.active or self.page not in ("color", "edit") or (not held and self.send_resolve_key is None)
                or self.is_transitioning(now)
                or (captured_at is not None and not 0 <= now - captured_at <= 0.25)):
            notice("Unavailable", now)
            return
        label, _, modifiers, key = resolve_key(action)
        if self.playback and (key in self.playback.held or (modifiers and self.playback.held)):
            notice("Release keys", now)
            return
        sent = held.press(source, modifiers, key) if held else self.send_resolve_key(modifiers, key)
        if not sent:
            notice("Release keys", now)
        elif self.page == "color" and self.node_dispatched and action.startswith("custom:"):
            self.node_dispatched(now)

    def open_bt_tool(self, action, now, *, captured_at=None, source=None):
        captured = now if captured_at is None else captured_at
        if is_resolve_key(action):
            self.press_resolve_key(action, now, captured, source=source)
            return
        if action in BT_NODE_NAVIGATION:
            if "mf" not in self.connected:
                self.show_hdr_tool_notice("Connect Mf", now)
            elif (not self.is_transitioning(now) and self.offset_hop is None
                  and len(self.mf_pending) < len(MF_SOFTKEYS)):
                self.mf_pending.append((now, BT_NODE_NAVIGATION[action]))
            return
        if action == HDR_WHEELS:
            if self.open_hdr_wheels is not None and not self.is_transitioning(now) and self.offset_hop is None:
                self.open_hdr_wheels(captured)
            return
        if action in WINDOWS_COLOR_ACTIONS:
            if self.resolve_color_action is None:
                self.show_hdr_tool_notice("Unavailable", now)
                return
            if action == OFX_KNOBS:
                if self.extra_bank == OFX_KNOBS and (self.ofx_slots or self.ofx_pager):
                    # Pressed again on a bound effect: read it again and turn to its next page.
                    self.arm_ofx(captured, True)
                    return
                self.enter_ofx()
                self.arm_ofx(captured)
                return
            if action == RGB_LGG:
                self.select_tool(GRADE, now, keep_keys=self.tool_keys)
                self.extra_bank = RGB_LGG
                self.refresh_controls()
            if action == TRACKER:
                self.tracker_keys = True
                self.refresh_controls()
            self.resolve_color_action("primaries" if action == RGB_LGG else action, captured)
            return
        if action == str(BT_LAST_TOOL):
            rows = self.offset_hop.rows if self.offset_hop is not None else self.rows
            if (self.last_tool is not None and not self.is_transitioning(now)
                    and self.confirmed_grading_tool(rows) in (GRADE, PRIMARY_ADJ)):
                self.select_tool(self.last_tool, now, keep_keys=self.tool_keys)
        else:
            tool = BT_NAMED_TOOLS[action] if action in BT_NAMED_TOOLS else TOOLS[int(action)]
            if tool == WINDOWS:
                # A quick double tap must not add a stray Circle Window in front of a client: only a press
                # at least CIRCLE_GUARD seconds after the last Windows press adds one.
                previous, self.windows_pressed_at = self.windows_pressed_at, now
                if (self.tool == WINDOWS and self.native_text("bt", 0) == WINDOWS.native_bank
                        and not self.is_transitioning(now) and self.resolve_color_action is not None):
                    if now - previous >= CIRCLE_GUARD:
                        self.resolve_color_action(CIRCLE_WINDOW, captured)
                    return
            self.select_tool(tool, now, keep_keys=self.tool_keys)

    def move(self, panel, index, movement, now, *, scale=1.0, captured_at=None):
        physical = index
        if not self.stock:
            if panel == "mf" and index == 2:
                action = self.configured("Color", "mf", "Offset", 2)
                if action == NATIVE_MF_RING:
                    self.send_motion(panel, index, movement)
                    return
                if action == OFF:
                    return
                movement = self.motion_controls.move(panel, physical, movement, now, "offset")
                if movement:
                    self.offset_input(now, movement * self.offset_speed * (self.preferences.resolve_fine if self.fine else 1))
                return
            if panel == "kb":
                if self.extra_bank is not None:
                    self.extra_knob_input(index, movement, now, captured_at)
                    return
                if self.hdr_knob(index):
                    self.hdr_input(index, movement, now, captured_at)
                    return
                if self.mixed_primary_knob(index, movement, now):
                    return
                if self.is_transitioning(now) or self.offset_hop is not None:
                    return
                if not self.native_text("kb", 0):
                    return
                if self.tool == GRADE and not self.grade and self.native_text("kb", 0) in ("", "Primary"):
                    return
                if name := self.color_knob_bank():
                    target = self.assignment("Color", "kb", name, index)
                    if target == OFF:
                        return
                    if target:
                        index = int(target)
                if self.grade:
                    index = KNOBS[index][1]
                bank = self.native_text("kb", 0)
                movement = self.motion_controls.move(panel, physical, movement, now)
                if not movement:
                    return
                if index == WIPE_KNOB and bank == WIPE_BANK:
                    self.move_wipe(movement, now)
                    return
                movement *= KNOB_SPEEDS.get(bank, {}).get(index, 1.0)
                if self.fine:
                    movement *= self.preferences.resolve_fine
            elif panel == "tk":
                if self.tk_film_grade and index in FILM_GRADE_RINGS:
                    if not self.is_transitioning(now) and self.offset_hop is None:
                        target = FILM_GRADE_RINGS[index]
                        movement = self.motion_controls.move(panel, physical, movement, now) * scale
                        movement *= self.preferences.resolve_fine if self.fine else 1
                        if index == 8:
                            movement *= self.offset_speed
                        if movement and self.send_motion("kb", target, movement):
                            value = value_target("kb", "Primary", target)
                            self.readouts.move("tk", ValueTarget(1, physical // 3, value.fields), now)
                    return
                if index in DIALS:
                    target = self.assignment("Color", self.wheel_name(), "Dials" if self.ripple else "Rings", index)
                    if target == OFF:
                        return
                    if target:
                        index = int(target)
                movement = self.motion_controls.move(panel, physical, movement, now)
                if not movement:
                    return
        accepted = self.send_motion(panel, index, movement * scale)
        if accepted and not self.stock and not self.is_transitioning(now):
            self.record_motion(panel, physical, index, now)

    def move_tk_offset(self, x, y, now):
        if not (x or y) or self.is_transitioning(now) or self.offset_hop is not None:
            return
        x = self.motion_controls.move("tk", 6, x, now)
        y = self.motion_controls.move("tk", 7, y, now)
        if x or y:
            speed = self.preferences.offset_ball_speed * (self.preferences.resolve_fine if self.fine else 1)
            # Native Tk Y increases toward red, unlike the Mf offset conversion.
            self.send_offset(8, self.rgb_offset_delta(x, -y, speed), now, feedback_panel="tk")

    def clear_wipe(self):
        self.wipe_tenths = 0
        self.wipe_next = 0.0
        self.wipe_expires = 0.0

    def move_wipe(self, movement, now):
        # Keep substep motion, but abandon queued whole steps after a reversal or stall.
        if movement * self.wipe_tenths < 0 or now >= self.wipe_expires:
            whole = math.trunc(self.wipe_tenths / WIPE_TENTHS_PER_STEP)
            self.wipe_tenths -= whole * WIPE_TENTHS_PER_STEP
        scale = 10 * self.preferences.wipe_speed
        self.wipe_tenths += movement * (self.preferences.resolve_fine * scale if self.fine else scale)
        self.wipe_tenths = max(-WIPE_MAX_PENDING, min(WIPE_MAX_PENDING, self.wipe_tenths))
        self.wipe_expires = now + WIPE_EXPIRY
        self.advance_wipe(now)

    def advance_wipe(self, now):
        if abs(self.wipe_tenths) < WIPE_TENTHS_PER_STEP or now < self.wipe_next:
            return
        if now >= self.wipe_expires:
            self.clear_wipe()
            return
        direction = 1 if self.wipe_tenths > 0 else -1
        self.wipe_tenths -= direction * WIPE_TENTHS_PER_STEP
        self.send_motion("kb", WIPE_KNOB, direction * WIPE_INCREMENT)
        self.wipe_next = now + WIPE_INTERVAL

    def send_motion(self, panel, index, movement):
        parts = max(1, math.ceil(abs(movement) / 128))
        accepted = False
        for _ in range(parts):
            accepted = self.host.move_encoder(panel, index, movement / parts) or accepted
        return accepted

"""Editable control groups, shared by routing, Settings, and profile validation."""

from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import quote, unquote
from element_keys import custom_key


DEFAULT = ""
OFF = "off"
DIALS = (2, 5, 8)
RESET_BUTTONS = range(1, 7)
PANELS = {"bt": "Element Bt", "mf": "Element Mf", "tk": "Element Tk",
          "kb": "Element Kb", "ripple": "Ripple"}
RESET_NAMES = ("Left filled dot", "Left hollow dot", "Middle filled dot",
               "Middle hollow dot", "Right filled dot", "Right hollow dot")
WHEEL_NAMES = ("Left", "Middle", "Right")
WHEEL_LABELS = ("Lift", "Gamma", "Gain")
NAVIGATION = {"jog": "Frame jog", "cuts": "Cuts", "markers": "Timeline markers", "clip": "Clip edges"}
NATIVE_MF_RING = "native"
NATIVE_MF_LABEL = "Resolve jog/shuttle"
FILTERS = {"filter:cuts": "Cycle cut track", "filter:markers": "Cycle marker color"}
WARP_SHORTCUT = "warp"
WARP_GROUP = "Warp shortcut"
WARP_LABEL = "Switch to Tangent Hub / Warp"
TK_A_BUTTON = 0
HDR_GROUP = "HDR shortcut"
HDR_BLACK_OFFSET = "hdr-black-offset"
HDR_WHEELS = "hdr-wheels"
CIRCLE_WINDOW = "circle-window"
TRACKER = "tracker"
TRACKER_ACTIONS = {"track-backward": "Track Back", "track-stop": "Track Stop", "track-forward": "Track Fwd"}
RGB_LGG = "rgb-lgg"
OFX_KNOBS = "ofx-knobs"
RGB_GROUP = "RGB LGG"
MF_DOTS = "Reset buttons"
OFX_GROUP = "OFX"
OFX_STRENGTH = "strength"
FX_PREFIX = "OFX/kb/"
FX_BT = "OFX/bt/"
FX_TUNE = "OFX/tune/"
# Sparse overrides only. Slider units multiply the normal Kb response, options use knob steps.
FX_SPEEDS = ("0.1", "0.25", "0.5", "0.75", "1.25", "1.5", "2", "3", "4")
FX_SPACING = ("1", "2", "3", "4", "8", "12", "16", "24")
WINDOWS_COLOR_ACTIONS = (CIRCLE_WINDOW, TRACKER, *TRACKER_ACTIONS, RGB_LGG, OFX_KNOBS)
RGB_LABELS = {
    f"{control.lower()}_{channel.lower()}": f"{channel} {control}"
    for control in ("Lift", "Gamma", "Gain") for channel in ("R", "G", "B")
}


@dataclass(frozen=True)
class Group:
    page: str
    panel: str
    title: str
    slots: dict
    actions: dict
    defaults: dict

    def key(self, index):
        return f"{self.page}/{self.panel}/{self.title}/{index}"

    def selected(self, profile, index):
        return profile.get(self.key(index), DEFAULT)

    def configured(self, profile, index):
        return profile.get(self.key(index), self.defaults.get(index, OFF))

    def name(self, action):
        if custom := custom_key(action):
            return custom[2]
        return self.actions.get(action, "Disabled" if action == OFF else "Unassigned")

    @property
    def allows_shortcut(self):
        if self.page == "Edit":
            return self.title in ("Buttons", "Buttons · hold A", "A/B taps") or (
                self.panel == "mf" and self.title == MF_DOTS)
        return self.page == "Color" and self.panel in ("bt", "mf") and self.title != "Offset"


def slots(prefix, count=12):
    return {i: f"{prefix} {i + 1} · row {i // 3 + 1}, column {i % 3 + 1}" for i in range(count)}


@lru_cache(maxsize=1)
def groups():
    # Import the layouts after their modules are initialized.
    from element_layout import BT_LAST_TOOL, BT_NAMED_TOOLS, EDIT_MARKERS, KNOBS, PRIMARY_B_KNOBS, TOOLS
    from element_edit_controls import MARKER_COLOR_ORDER, REFRAME_KNOBS, TK_NAVIGATION
    from element_ripple import MARKER_COLORS, REFRAME_AXES, REFRAME_RESETS
    from element_workflow import MF_BANK_NAMES, MF_NATIVE_BANKS, MF_NATIVE_KEYS, MF_SOFTKEYS
    from element_capture_one_stock import BANKS, COMMANDS, PARAMETERS, CaptureOneStock
    from element_capture_one import THREE_WAY, TK_RESETS
    from element_keys import RESOLVE_KEYS
    # Shown in Settings as "Key · <what it does>" so they read apart from Nudge's own actions.
    RESOLVE_KEY_NAMES = {key: f"Key · {name}" for key, (_, name, _, _) in RESOLVE_KEYS.items()}

    result = {}

    def add(page, panel, title, controls, actions, defaults):
        group = Group(page, panel, title, controls, actions, defaults)
        result[page, panel, title] = group

    def indexed(labels):
        return {str(i): label for i, label in enumerate(labels) if label}

    def indexed_bank(page, panel, title, controls, actions):
        add(page, panel, title, controls, actions, {i: str(i) for i in controls if str(i) in actions})

    bt_tools = indexed(["Last Tool" if i == BT_LAST_TOOL else tool.label for i, tool in enumerate(TOOLS)])
    bt_actions = {**bt_tools, **{key: tool.label for key, tool in BT_NAMED_TOOLS.items()},
                  HDR_WHEELS: "HDR Wheels", CIRCLE_WINDOW: "Circle Window", TRACKER: "Tracker",
                  RGB_LGG: "RGB LGG", OFX_KNOBS: "OFX Knobs", **TRACKER_ACTIONS,
                  "previous-node": "Prev Node", "next-node": "Next Node", **RESOLVE_KEY_NAMES}
    add("Color", "bt", "Tools", slots("Button"), bt_actions, {int(key): key for key in bt_tools})
    add("Color", "bt", "Keys", slots("Button"), bt_actions, {})
    shortcuts = indexed([key.label for key in MF_SOFTKEYS])
    native_keys = {key: ("Add Parallel" if action.label == "Add Par." else action.label)
                   for key, action in MF_NATIVE_KEYS.items()}
    extra_keys = {key: native_keys[key] for key, action in MF_NATIVE_KEYS.items() if action not in MF_SOFTKEYS}
    add("Color", "mf", "Shortcuts", slots("Button"), {**shortcuts, **extra_keys, **RESOLVE_KEY_NAMES},
        {i: str(i) for i in range(12)})
    for bank, title in MF_BANK_NAMES.items():
        add("Color", "mf", title, slots("Button"), native_keys,
            {i: f"menu:{bank}:{i}" for i in range(len(MF_NATIVE_BANKS[bank]))})
    primary_a = indexed([label for label, _ in KNOBS])
    primary_b = indexed(PRIMARY_B_KNOBS)
    # 1.3.2: Primary B's empty rows 3 and 4 borrow Contrast, Pivot, Saturation and Offset from Primary A,
    # so Temperature work needs no A/B flip. Those knobs did nothing before, so no habit changes.
    primary_b_extras = {6: "a:0", 7: "a:1", 8: "a:2", 9: "a:5"}
    for title, own, prefix, other, extras in (("Primary A", primary_a, "b", primary_b, {}),
                                              ("Primary B", primary_b, "a", primary_a, primary_b_extras)):
        add("Color", "kb", title, slots("Knob"),
            {**own, **{f"{prefix}:{key}": label for key, label in other.items()}},
            {**{int(key): key for key in own}, **extras})
    add("Color", "kb", HDR_GROUP, slots("Knob"), {HDR_BLACK_OFFSET: "HDR Black Offset"}, {})
    rgb_choices = {**RGB_LABELS, HDR_BLACK_OFFSET: "HDR Black Offset",
                   **{f"a:{k}": name for k, name in primary_a.items()},
                   **{f"b:{k}": name for k, name in primary_b.items()}}
    add("Color", "kb", RGB_GROUP, slots("Knob"), rgb_choices, dict(enumerate(RGB_LABELS)))
    add("Color", "kb", OFX_GROUP, slots("Knob"), {OFX_STRENGTH: "Blur Strength"}, {0: OFX_STRENGTH})
    add("Color", "mf", "Offset", {2: "Ring"}, {"2": "Master Offset", NATIVE_MF_RING: NATIVE_MF_LABEL}, {2: "2"})

    markers = {f"{scope}:{color}": f"{'Clip' if scope == 'clip' else 'Timeline'} · {color}"
               for scope in ("timeline", "clip") for color in MARKER_COLOR_ORDER}
    for panel, assignments in EDIT_MARKERS.items():
        add("Edit", panel, "Buttons", slots("Button"), {**markers, **FILTERS},
            {i: f"{scope}:{color}" for i, (scope, color) in enumerate(assignments)})
    add("Edit", "mf", "Ring", {2: "Ring"}, {**NAVIGATION, NATIVE_MF_RING: NATIVE_MF_LABEL}, {2: "jog"})
    for page in ("Edit", "Color"):
        add(page, "mf", MF_DOTS, {19: "Ball reset", 20: "Ring reset"},
            {"mouse-left": "Left click", "mouse-right": "Right click"}, {})

    reframe = {str(i): knob.label for i, knob in enumerate(REFRAME_KNOBS) if knob}
    add("Edit", "kb", "Knobs", slots("Knob"), reframe, {int(i): i for i in reframe})
    wheel_slots = dict(zip(DIALS, (f"{name} dial" for name in WHEEL_NAMES)))
    dot_slots = dict(zip(RESET_BUTTONS, RESET_NAMES))
    for panel in PANELS:
        controls = ({TK_A_BUTTON: "A", **dot_slots} if panel == "tk" else dot_slots if panel == "ripple"
                    else slots("Knob press" if panel == "kb" else "Button"))
        add("Global", panel, WARP_GROUP, controls, {WARP_SHORTCUT: WARP_LABEL}, {})
    reset_names = {str(i): (f"Reset {WHEEL_LABELS[(i - 1) // 2]} "
                           f"{'color' if i % 2 else 'level'}") for i in RESET_BUTTONS}
    ring_actions = dict(zip(map(str, DIALS), WHEEL_LABELS))
    for panel in ("tk", "ripple"):
        move_name = "Rings" if panel == "tk" else "Dials"
        motion_slots = ({i: name.replace("dial", "ring") for i, name in wheel_slots.items()}
                        if panel == "tk" else wheel_slots)
        indexed_bank("Color", panel, move_name, motion_slots, ring_actions)
        indexed_bank("Color", panel, "Reset buttons", dot_slots, reset_names)
        add("Edit", panel, move_name, motion_slots, NAVIGATION, TK_NAVIGATION)
        if panel == "tk":
            add("Edit", panel, "Buttons", {0: "A", **dot_slots, 7: "B"},
                {**FILTERS, **markers}, {0: "filter:cuts", 7: "filter:markers"})
    for scope, title in (("timeline", "Buttons"), ("clip", "Buttons · hold A")):
        add("Edit", "ripple", title, dot_slots, {**markers, **FILTERS},
            {i: f"{scope}:{color}" for i, color in zip(RESET_BUTTONS, MARKER_COLORS)})
    add("Edit", "ripple", "A/B taps", {0: "Tap A", 7: "Tap B"}, {**FILTERS, **markers},
        {0: "filter:cuts", 7: "filter:markers"})
    add("Edit", "ripple", "Dials · hold B", wheel_slots, reframe,
        {i: str(REFRAME_AXES[i]) for i in DIALS})
    add("Edit", "ripple", "Resets · hold B", dot_slots,
        {str(i): "Reset " + " / ".join(reframe[str(axis)] for axis in axes)
         for i, axes in zip(RESET_BUTTONS, REFRAME_RESETS)},
        {i: str(i) for i in RESET_BUTTONS})

    command_labels = {key: key.replace(".", " ").title() for key in COMMANDS}
    command_labels.update(dict((*CaptureOneStock.tool_buttons.values(), *CaptureOneStock.mf_buttons.values())))
    add("Capture One", "bt", "Buttons", slots("Button"),
        {**{f"bank:{bank}": f"Bank · {bank}" for bank in BANKS}, **command_labels},
        {**{i: f"bank:{bank}" for i, bank in enumerate(BANKS)},
         **{i: key for i, (key, _) in CaptureOneStock.tool_buttons.items()}})
    add("Capture One", "mf", "Buttons", slots("Button"), command_labels,
        {i: key for i, (key, _) in CaptureOneStock.mf_buttons.items()})
    parameters = {key: CaptureOneStock.control_label(None, key) for key in PARAMETERS}
    for bank, defaults in BANKS.items():
        add("Capture One", "kb", bank, slots("Knob"), parameters, dict(enumerate(defaults)))
        add("Capture One", "mf", bank + " ring", {2: "Ring"}, parameters,
            {2: "viewer.zoom" if bank == "Skin Tone" else "exposure"})
    for panel, title in (("tk", "Rings"), ("ripple", "Dials")):
        add("Capture One", panel, title,
            {i: name.replace("dial", title.lower()[:-1]) for i, name in wheel_slots.items()},
            parameters, {i: THREE_WAY[i] for i in DIALS})
        add("Capture One", panel, "Reset buttons", dot_slots,
            {str(i): f"Reset {WHEEL_LABELS[(i - 1) // 2]} {'color' if i % 2 else 'dial'}"
             for i in TK_RESETS}, {i: str(i) for i in TK_RESETS})
    return result


@lru_cache(maxsize=1)
def valid_slots():
    return {group.key(index): group for group in groups().values() for index in group.slots}


def _fx_position(key, prefix, count):
    if isinstance(key, str) and key.startswith(prefix):
        effect, _, index = key[len(prefix):].rpartition("/")
        if (0 < len(effect) <= 160 and effect == effect.strip() and effect.isprintable()
                and len(index) in (1, 2) and index.isascii() and index.isdecimal()
                and str(int(index)) == index and int(index) < count):
            return effect, int(index)
    return None


def fx_slot(key):
    """Only first-page knobs 1–11 can be pinned. Effect names can contain slashes."""
    return _fx_position(key, FX_PREFIX, 11)


def fx_button(key):
    return _fx_position(key, FX_BT, 12)


def fx_reserved(profile, index):
    if profile.get(f"Global/bt/{WARP_GROUP}/{index}") == WARP_SHORTCUT:
        return "Warp"
    if profile.get(f"Color/bt/Tools/{index}") == OFX_KNOBS:
        return "OFX Knobs"
    return None


def valid_fx_row(action):
    if isinstance(action, str) and len(action) <= 320:
        kind, _, key = action.partition("|")
        return kind in ("slider", "toggle", "option") and bool(key.strip()) and key.isprintable()
    return False


def fx_tune_key(effect, row):
    """Keep slashes in both effect names and grouped row keys unambiguous."""
    return f"{FX_TUNE}{quote(effect, safe='')}/{row}"


def fx_tuning(key):
    if isinstance(key, str) and key.startswith(FX_TUNE) and len(key) <= 2300:
        encoded, _, row = key[len(FX_TUNE):].partition("/")
        effect = unquote(encoded)
        if (fx_slot(f"{FX_PREFIX}{effect}/0") and valid_fx_row(row)
                and row.startswith(("slider|", "option|")) and key == fx_tune_key(effect, row)):
            return effect, row
    return None


def validate(value):
    if not isinstance(value, dict) or not value:
        return {}
    allowed = valid_slots()
    result = {}
    seen = set()
    for key, action in value.items():
        if key in allowed and isinstance(action, str):
            group = allowed[key]
            if action == OFF or action in group.actions or (group.allows_shortcut and custom_key(action)):
                result[key] = action
        elif (slot := fx_slot(key)) and valid_fx_row(action):
            identity = FX_PREFIX, slot[0], action
            if identity not in seen:
                seen.add(identity)
                result[key] = action
        elif (button := fx_button(key)) and valid_fx_row(action) and action.startswith("toggle|"):
            identity = FX_BT, button[0], action
            if identity not in seen:
                seen.add(identity)
                result[key] = action
        elif tuning := fx_tuning(key):
            choices = FX_SPEEDS if tuning[1].startswith("slider|") else FX_SPACING
            if action in choices:
                result[key] = action
    return result


def warp_button_masks(profile):
    return {
        group.panel: sum(1 << index for index in group.slots if group.selected(profile, index) == WARP_SHORTCUT)
        for group in groups().values() if group.page == "Global"
    }


def selected(profile, page, panel, title, index):
    if not profile:
        return DEFAULT
    return profile.get(f"{page}/{panel}/{title}/{index}", DEFAULT)

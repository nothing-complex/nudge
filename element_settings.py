"""Preferences for the standalone Element bridge."""

from dataclasses import asdict, dataclass, field, fields, replace
from itertools import permutations
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from element_glyphs import CUSTOM_GLYPHS_WORK
from element_patterns import DEFAULT_PATTERN, SCREENSAVER_PATTERNS
from element_palettes import FOLLOW_CHOICES
from element_brand import BRAND_CHOICES, SCREEN_FIELDS, TAGLINE_LIMIT, TEXT_LIMIT, clean


DEFAULT_OFFSET_SPEED = 0.5
APP_NAME = "Nudge"
APP_VERSION = "1.3.10"
APP_BUILD = 1
CAPTURE_MODES = {"off": "Resolve only", "stock": "Stock Capture One", "bridge": "Spektrafilm bridge"}
SETTING_CHOICES = {
    "capture_mode": CAPTURE_MODES,
    "tk_layout": {"standard": "Nudge default", "baselight": "Baselight-style"},
    "tk_a_action": {"resolve": "Resolve", "offset": "LGG / Offset", "cursor": "Cursor"},
    "mf_cursor": {"off": "Off", "outside": "Outside Resolve", "on": "Always", "scroll": "Always + scroll"},
    "mf_cursor_feel": {"precision": "Precision", "classic": "Classic"},
    "screensaver_pattern": {key: pattern.title for key, pattern in SCREENSAVER_PATTERNS.items()
                            if CUSTOM_GLYPHS_WORK or pattern.glyphs is None},
    "display_style": {"current": "Current", "classic": "Classic Nudge"},
    "readout_layout": {"nearby": "Nearby", "fixed": "Fixed panels"},
    "readout_numbers": {"bt": "Bt", "mf": "Mf", "tk": "Tk", "kb": "Kb"},
    "readout_graphics": {"bt": "Bt", "mf": "Mf", "tk": "Tk", "kb": "Kb", "off": "Off"},
    "readout_ties": {"ball": "Follow the ball", "left": "Left", "right": "Right"},
    "readout_reach": {"all": "Numbers + graphics", "one": "Numbers only"},
    "readout_sides": {"both": "Both sides", "left": "Left only", "right": "Right only"},
    "readout_labels": {"grey": "Grey", "marker": "Marker", "plain": "Plain"},
    "readout_meters": {"solid": "Solid", "grey": "Grey"},
    # The Element panels from left to right on the user's desk. Every order is allowed.
    "desk_order": {",".join(order): " · ".join(name.capitalize() for name in order)
                   for order in permutations(("bt", "mf", "tk", "kb"))},
}
SETTING_CHOICES.update(BRAND_CHOICES)
SETTING_CHOICES["palette_follow"] = FOLLOW_CHOICES
# Free text settings and how many characters each keeps.
TEXT_SETTINGS = {"brand_text": TEXT_LIMIT, "brand_tagline": TAGLINE_LIMIT, **SCREEN_FIELDS}
# Classic Nudge shows the panel displays as they were up to 1.2.13: labels and values only,
# no pictures on nearby panels, no custom characters and no name in the screensaver.
CLASSIC_PATTERN = "split_pulse"


@dataclass(frozen=True)
class MotionResponse:
    sensitivity: float = 1.0
    acceleration: float = 0.0
    rolloff: float = 0.0
    deadzone: int = 0
    inverted: bool = False


@dataclass(frozen=True)
class JogResponse:
    nudge_counts: int = 29
    sweep_counts: int = 10
    acceleration: float = 1.0
    rolloff: float = 0.0
    fast_seconds: float = 0.25
    fast_max_seconds: float = 2.0
    max_frames: int = 96
    inverted: bool = False


@dataclass(frozen=True)
class Preferences:
    screensaver: bool = True
    screensaver_pattern: str = DEFAULT_PATTERN
    mf_color_offset: bool = False
    offset_speed: float = DEFAULT_OFFSET_SPEED
    offset_ball_speed: float = 0.15
    resolve_fine: float = 0.10
    wipe_speed: float = 1.0
    resolve_knobs: MotionResponse = MotionResponse()
    resolve_rgb: MotionResponse = MotionResponse()
    resolve_balls: MotionResponse = MotionResponse()
    resolve_rings: MotionResponse = MotionResponse()
    resolve_ripple_balls: MotionResponse = MotionResponse()
    resolve_ripple_rings: MotionResponse = MotionResponse()
    ripple_fine: float = 0.1
    resolve_offset: MotionResponse = MotionResponse()
    jog: JogResponse = JogResponse()
    navigation: JogResponse = JogResponse()
    navigation_spacing: int = 8
    ripple_navigation: JogResponse = JogResponse()
    ripple_navigation_spacing: int = 8
    ripple_reframe_speed: float = 1.0
    reframe_speed: float = 1.0
    legacy_clip_at_playhead: bool = False
    mf_playback_shortcuts: bool = True
    tk_layout: str = "standard"
    tk_a_action: str = "resolve"
    mf_cursor: str = "off"
    mf_cursor_feel: str = "precision"
    capture_mode: str = "off"
    capture_fine: float = 0.25
    capture_knobs: MotionResponse = MotionResponse()
    capture_balls: MotionResponse = MotionResponse()
    capture_rings: MotionResponse = MotionResponse()
    capture_ripple_balls: MotionResponse = MotionResponse()
    capture_ripple_rings: MotionResponse = MotionResponse()
    feedback_hold: float = 4.0
    # Labels only: the panels show control names and never live values, so Nudge stops reading values back
    # from Resolve (no readout samples, no readout helper) and every write goes out without company.
    labels_only: bool = False
    theatre_mode: bool = False
    panel_focus: bool = True
    display_style: str = "current"
    desk_order: str = "bt,mf,tk,kb"
    # Nearby-panel readouts: which controls show them, what they draw and where.
    readout_wheels: bool = True
    readout_contrast: bool = True
    readout_saturation: bool = True
    readout_hue: bool = True
    readout_reframe: bool = True
    readout_ofx: bool = True
    readout_curves: bool = True
    readout_balance: bool = True
    readout_hue_names: bool = True
    readout_kb: bool = True
    readout_layout: str = "nearby"
    readout_numbers: str = "bt"
    readout_graphics: str = "mf"
    readout_ties: str = "ball"
    readout_reach: str = "all"
    readout_sides: str = "both"
    readout_labels: str = "grey"
    readout_meters: str = "solid"
    screensaver_signature: bool = True
    # Your own name or studio on the panels (element_brand.py).
    brand_text: str = ""
    brand_tagline: str = ""
    brand_bt: str = ""
    brand_bt_tagline: str = ""
    brand_mf_left: str = ""
    brand_mf_left_tagline: str = ""
    brand_mf_right: str = ""
    brand_mf_right_tagline: str = ""
    brand_tk: str = ""
    brand_tk_tagline: str = ""
    brand_kb: str = ""
    brand_kb_tagline: str = ""
    brand_show: str = "off"
    brand_lettering: str = "big"
    brand_style: str = "solid"
    brand_spread: str = "desk"
    brand_reveal: str = "decode"
    brand_startup: str = "after"
    ofx_curated: bool = True
    ofx_blend_last: bool = True
    ofx_auto: bool = True
    # Follow the palette clicked in Resolve: off, Kb's HDR page only, or every palette (element_palettes.py).
    palette_follow: str = "hdr"
    # A knob that needs the other left palette (HDR or Primaries) opens it instead of saying "Open HDR".
    palette_open: bool = True
    startup_animation: bool = True
    idle_minutes: float = 2.0
    standby_minutes: float = 15.0
    animation_speed: float = 1.0
    animation_gap: int = 3
    assignments: dict[str, str] = field(default_factory=dict)


NUMBER_LIMITS = {
    "offset_speed": (0.01, 4), "offset_ball_speed": (0.01, 1),
    "resolve_fine": (0.05, 1), "wipe_speed": (0.25, 4), "navigation_spacing": (1, 24),
    "ripple_navigation_spacing": (1, 24),
    "ripple_fine": (0.05, 1), "ripple_reframe_speed": (0.1, 4),
    "reframe_speed": (0.1, 4), "capture_fine": (0.05, 1), "feedback_hold": (0, 12),
    "idle_minutes": (0.5, 12), "standby_minutes": (0, 60),
    "animation_speed": (0.5, 2), "animation_gap": (0, 10),
}
MOTION_LIMITS = {"sensitivity": (0.1, 4), "acceleration": (0, 2), "rolloff": (0, 3), "deadzone": (0, 12)}
KB_LIMITS = {**MOTION_LIMITS, "sensitivity": (0.01, 4)}


def motion_limits(group):
    return KB_LIMITS if group in ("resolve_knobs", "resolve_rgb") else MOTION_LIMITS


JOG_LIMITS = {
    "nudge_counts": (5, 90), "sweep_counts": (3, 40), "acceleration": (0, 2),
    "rolloff": (0, 3), "fast_seconds": (0.02, 0.75), "fast_max_seconds": (0.5, 15), "max_frames": (8, 96),
}


def value_hold(preferences):
    """Seconds a live value replaces a control's label; 0 with Labels only."""
    return 0.0 if getattr(preferences, "labels_only", False) else preferences.feedback_hold


def trackball_preferences(preferences, devices):
    if "ripple" not in devices:
        return preferences
    return replace(preferences, resolve_balls=preferences.resolve_ripple_balls,
                   resolve_rings=preferences.resolve_ripple_rings,
                   capture_balls=preferences.capture_ripple_balls, capture_rings=preferences.capture_ripple_rings,
                   navigation=preferences.ripple_navigation, navigation_spacing=preferences.ripple_navigation_spacing)


def read_settings(data, defaults=None, *, group=None):
    defaults = defaults or Preferences()
    if not isinstance(data, dict):
        return defaults
    limits = motion_limits(group) if isinstance(defaults, MotionResponse) else (
        JOG_LIMITS if isinstance(defaults, JogResponse) else NUMBER_LIMITS)
    result = {}
    for field in fields(defaults):
        key = field.name
        fallback = getattr(defaults, key)
        value = data.get(key, data.get("resolve_knobs", fallback) if key == "resolve_rgb" else fallback)
        if key == "assignments":
            from element_assignments import validate
            result[key] = validate(value)
        elif isinstance(fallback, (MotionResponse, JogResponse)):
            result[key] = read_settings(value, fallback, group=key)
        elif key in TEXT_SETTINGS:
            result[key] = clean(value, TEXT_SETTINGS[key]) if isinstance(value, str) else fallback
        elif type(fallback) is bool:
            result[key] = value if type(value) is bool else fallback
        elif key in limits:
            lo, hi = limits[key]
            if type(value) in (int, float) and lo <= value <= hi:
                if type(fallback) is int and int(value) != value:
                    result[key] = fallback
                else:
                    result[key] = type(fallback)(value)
            else:
                result[key] = fallback
        else:
            result[key] = value if isinstance(value, str) and value in SETTING_CHOICES[key] else fallback
    return type(defaults)(**result)


def apply_changes(preferences, changes):
    """Merge a sparse draft so other tray changes keep their current values."""
    data = asdict(preferences)
    for path, value in changes.items():
        group, _, key = path.partition(".")
        if key and isinstance(data.get(group), dict) and key in data[group]:
            data[group][key] = value
        elif not key and group in data:
            data[group] = value
    return read_settings(data, preferences)


def settings_path() -> Path:
    if sys.platform == "linux":
        config = Path(os.environ.get("XDG_CONFIG_HOME", ""))
        base = config if config.is_absolute() else Path.home() / ".config"
        return base / "nudge" / "settings.json"
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / "TangentMidi" / "ElementBridge" / "screens.json"


# New installs get the Preferences defaults; a settings file from before these options existed gets these.
EXISTING_USER_DEFAULTS = {"ofx_auto": False, "palette_follow": "off"}


def read_profile(data) -> Preferences:
    """Apply the same migration to imported profiles and settings loaded at launch."""
    if isinstance(data, dict):
        data = {**EXISTING_USER_DEFAULTS, **data}
    return read_settings(data)


def load_preferences(path: Path) -> Preferences:
    try:
        preferences = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return Preferences()
    return read_profile(preferences)


def save_preferences(path: Path, preferences: Preferences) -> None:
    save_json(path, asdict(preferences))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp",
                                delete=False) as output:
            temporary = Path(output.name)
            json.dump(data, output)
            output.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

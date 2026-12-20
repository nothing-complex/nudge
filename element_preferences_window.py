"""On-demand desktop settings for the tray application."""

from dataclasses import asdict, replace
from math import hypot
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
from time import monotonic
import sys
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox

from element_motion import response_gain
from element_ofx import BLEND_KNOB, OPTION_STEPS, LayoutHistory, built_in_layouts, effect_group
from element_assignments import (FX_BT, FX_SPACING, FX_SPEEDS, fx_button, fx_reserved, fx_slot,
                                 fx_tune_key, fx_tuning)
from element_keys import SHORTCUT_LABEL_LIMIT, chord, custom_key, make_custom
from element_assignments import (DEFAULT, HDR_BLACK_OFFSET, HDR_GROUP, OFF, OFX_GROUP, OFX_KNOBS, PANELS, RGB_GROUP,
                                 MF_DOTS, RGB_LGG, WARP_GROUP, WARP_SHORTCUT, WINDOWS_COLOR_ACTIONS, groups)
from element_glyphs import CUSTOM_GLYPHS_WORK
from element_patterns import SCREENSAVER_PATTERNS, desk_route
from element_spread import spread
from element_spread_grid import CURVE_MARKS, GridPicture, ReadoutOptions
from element_brand import (BRAND_CHOICES, PREVIEW_SECONDS, SCREEN_FIELDS, SCREEN_KEYS, BrandOptions, clean,
                           layout as brand_layout)
from element_logo import LIT
from element_settings import (
    TEXT_SETTINGS, APP_VERSION, APP_BUILD, CAPTURE_MODES, JOG_LIMITS, motion_limits, NUMBER_LIMITS, SETTING_CHOICES, MotionResponse, Preferences,
    apply_changes, read_profile, save_preferences,
)
from element_settings_assets import IMAGES
from element_settings_assets_hidpi import IMAGES_15X, IMAGES_2X


GROUND, RAIL, SURFACE, RAISED, HOVER = "#0B1018", "#0F151F", "#141C27", "#1A2431", "#212D3C"
LINE, LINE2, INK, INK2, MUTED, FAINT = "#243041", "#2E3B4E", "#E9EFF7", "#C3CEDC", "#8F9FB4", "#6E7F95"
ACCENT, ACCENT_INK, ACCENT_SOFT, MOD, OK, PLOT = "#86B8F4", "#0B1626", "#1B2B40", "#F0B06A", "#6FD3A3", "#0D131C"
CLOSE_HOT = "#C42B1C"
# Kept for callers that styled against the previous palette.
BACKGROUND, PAPER, MUTED_TEXT = GROUND, SURFACE, MUTED

HOME, OFX_PAGE = "Home", "Resolve OFX"
OFX_BANK = ("Color", "kb", OFX_GROUP)
APPLY_SPACE = 70  # Logical pixels at the bottom of every settings page.
PAGES = ("Grading", "Edit", "Assignments", "Capture One", "Displays")
PAGE_ICONS = {HOME: "home", "Grading": "grade", "Edit": "edit", "Assignments": "assign", "Capture One": "cam",
              "Displays": "disp", OFX_PAGE: "fx"}
SECTIONS = (("Controls", (HOME, "Grading", "Edit", "Assignments")), ("Apps & panels", ("Capture One", "Displays")))
PAGE_CONTEXT = {"Grading": "Resolve · Color", "Edit": "Resolve"}
GROUP_ICONS = {"Knobs": "knob", "RGB LGG": "rgb", "Trackballs": "ball", "Rings": "ring", "Dials": "ring",
               "Mf Offset": "offset"}
PANEL_SHORT = {"bt": "Bt", "mf": "Mf", "tk": "Tk", "kb": "Kb", "kb2": "Kb 2", "ripple": "Ripple"}
PANEL_ORDER = ("mf", "tk", "kb", "bt", "ripple")
ASSIGN_PAGES = {"Color": ("grade", "Color"), "Edit": ("edit", "Edit"), "Capture One": ("cam", "Capture One"),
                "Global": ("warp", "Warp")}
PRESETS = {
    "Balanced": MotionResponse(),
    "Precision": MotionResponse(sensitivity=0.55, rolloff=0.8),
    "Fast sweep": MotionResponse(sensitivity=1, acceleration=0.85, rolloff=0.35),
}
MOTION_FIELDS = {
    "sensitivity": ("Sensitivity", "Moves the host control farther at every speed.", "gauge", .05),
    "acceleration": ("Acceleration", "Gives fast turns more reach.", "accel", .05),
    "rolloff": ("Rolloff", "Softens fast or large turns.", "roll", .05),
    "deadzone": ("Dead zone", "Ignores the first counts of a gesture.", "dead", 1),
    "inverted": ("Reverse", "Flips this group. On a trackball it reverses both axes.", "rev", None),
}
JOG_FIELDS = {
    "nudge_counts": ("First step", "Counts needed for one small move.", "step", 1),
    "sweep_counts": ("Sweep step", "Lower values step farther on a long turn.", "speed", 1),
    "acceleration": ("Acceleration", "Covers more ground on fast, sustained turns.", "accel", .05),
    "rolloff": ("Rolloff", "Softens the end of a sweep.", "roll", .05),
    "fast_seconds": ("Fast step · A", "Seconds per count while holding A.", "jump", .01),
    "fast_max_seconds": ("Max fast seek", "Caps each held-A jump, in seconds.", "frame", .5),
    "max_frames": ("Max queued", "Caps a delayed Resolve seek, in frames.", "queue", 1),
    "inverted": ("Reverse", "Turn clockwise to go backward.", "rev", None),
}
FIELDS = {
    "resolve_fine": ("Fine · Kb A", "Hold Kb A on Color or Edit for slower adjustments.", "fine", .05),
    "wipe_speed": ("Gallery wipe", "How far the divider moves for a given turn.", "wipe", .05),
    "ripple_fine": ("Fine · Ripple B", "Hold B while grading to slow the wheels.", "fine", .05),
    "capture_fine": ("Fine · Kb A", "Hold Kb A in regular Capture One banks.", "fine", .05),
    "offset_speed": ("Ring speed", "Base movement for Master Offset. Also in the tray.", "ring", .05),
    "mf_color_offset": ("RGB ball", "Use the Mf ball to adjust Offset colour.", "rgb", None),
    "offset_ball_speed": ("Ball speed", "Base movement for the RGB Offset ball.", "ball", .01),
    "navigation_spacing": ("Jump spacing", "Higher values jump less often.", "spacing", 1),
    "ripple_navigation_spacing": ("Jump spacing", "Higher values jump less often.", "spacing", 1),
    "reframe_speed": ("Reframe speed", "Applies to Kb and the Baselight-style Tk layout.", "clip", .05),
    "ripple_reframe_speed": ("Reframe speed", "Hold B to adjust the selected clip.", "clip", .05),
    "legacy_clip_at_playhead": ("Clip at playhead", "For older Resolve versions: when Resolve cannot report the "
                                "selection, use the single video clip under the playhead.", "clip", None),
    "mf_playback_shortcuts": ("J / K / L", "Hold Stop and tap Reverse or Forward to step a frame. "
                              "Turn off for native Element transport.", "play", None),
    "feedback_hold": ("Value hold · s", "Live values replace labels after you move a control. 0 shows labels only.",
                      "timer", .25),
    "screensaver": ("Screensaver", "Plays the pattern when idle and at startup, then blanks. Also in the tray, "
                    "or hold Bt A + B for two seconds.", "moon", None),
    "idle_minutes": ("Start · min", "Inactivity before the pattern starts.", "timer", .25),
    "standby_minutes": ("Blank · min", "Total inactivity before the screens go dark. 0 keeps animating.", "power", .5),
    "startup_animation": ("Startup pass", "Play one pass when Nudge starts.", "play", None),
    "animation_speed": ("Speed", "How quickly the pattern moves.", "speed", .05),
    "animation_gap": ("Gap pause", "Extra frames at the Mf to Tk and Tk to Kb gaps.", "pause", 1),
    "tk_layout": ("Tk layout", "Baselight-style adds clip transforms on Edit and changes the rings on Color Primary A.",
                  "layout", None),
    "tk_a_action": ("Tk A", "With the Nudge default Tk layout on Color, A can switch the balls and rings to Offset, or "
                    "turn the Tk balls and Mf ball into a mouse: rings scroll, reset dots click left and right. "
                    "Press A again to go back.", "ball", None),
    "mf_cursor": ("Mf cursor", "Outside uses the mouse outside Resolve. Always keeps the ring’s Resolve job. "
                  "Always + scroll uses the ring as a mouse wheel everywhere.", "ball", None),
    "mf_cursor_feel": ("Cursor feel", "Precision slows small ball movements and eases ring scrolling. "
                       "Classic restores the 1.3.5 response.", "speed", None),
    "capture_mode": ("Connection", "Restart Nudge to switch modes.", "cam", None),
    "screensaver_pattern": ("Pattern", "Used at startup and when idle.", "pattern", None),
    "display_style": ("Style", "Classic Nudge shows the panels as they looked in 1.2.13.", "disp", None),
    "theatre_mode": ("Theatre mode", "Light lettering on black. Keeps label positions and values.", "disp", None),
    "desk_order": ("Desk order", "Your panels from left to right. Click a panel to move it one place left. "
                   "Nearby readouts and screensavers follow this order.", "disp", None),
    "labels_only": ("Labels only", "The panels show control names and no values. Nudge stops reading values "
                    "back from Resolve, so your moves are all it sends.", "eye", None),
    "panel_focus": ("Nearby panels", "While a value changes, the panels beside it show a picture of it.", "eye", None),
    "readout_wheels": ("Wheels", "Lift, Gamma, Gain and Offset: each RGB channel, master and colour balance.", "ball", None),
    "readout_contrast": ("Contrast", "Contrast and pivot, with a tone curve.", "grade", None),
    "readout_saturation": ("Saturation", "Saturation from grey to vivid.", "rgb", None),
    "readout_hue": ("Hue", "Hue rotation in degrees.", "ring", None),
    "readout_reframe": ("Reframe", "Edit zoom, position, rotation, opacity and crops.", "clip", None),
    "readout_ofx": ("OFX", "The turned OFX Knobs dial and the rest of its page.", "fx", None),
    "readout_curves": ("Tone curves", "Draw a curve for Lift, Gamma, Gain and Contrast.", "grade", None),
    "readout_balance": ("Balance bars", "Warm/cool and green/magenta bars for the wheels.", "ball", None),
    "readout_hue_names": ("Hue directions", "Show which way the hue turns (< RED-MAG, RED-YEL >).", "ring", None),
    "readout_kb": ("Kb for readouts", "Let nearby readouts borrow the Kb's screen (drawn as text, as the Kb has no "
                   "meters). Off keeps its labels. Its own knob values always show.", "knob", None),
    "readout_layout": ("Placement", "Nearby puts pictures on the panels beside the moving control. Fixed panels "
                       "always uses the same panels, whichever control moves.", "layout", None),
    "readout_numbers": ("Numbers on", "Fixed panels: where the numbers go. Skipped while that panel's own "
                        "control moves.", "disp", None),
    "readout_graphics": ("Graphics on", "Fixed panels: where the curve or bars go.", "grade", None),
    "readout_ties": ("Ties", "When two panels are equally close: follow the ball (Gain reads right, Lift and "
                     "Gamma left), or always use one side.", "spacing", None),
    "readout_reach": ("Reach", "Numbers go on the next panel. Graphics go one panel further out.", "spacing", None),
    "readout_sides": ("Sides", "Which side of the control readouts may use when its panel sits mid-desk.",
                      "layout", None),
    "readout_labels": ("Name highlight", "How the name of the moving control stands out.", "eye", None),
    "readout_meters": ("Meter fill", "Solid or grey meters.", "gauge", None),
    "screensaver_signature": ("Name in corner", "Show NUDGE and the version in the corner of the last screen.",
                              "disp", None),
    "brand_text": ("Your name", "Your name or studio, drawn on the panels. Letters, numbers and & - . ! ' + / : ? # "
                   "in big letters; anything printable as text.", "disp", None),
    "brand_tagline": ("Tagline", "A second line in small text: a website, a client, a hello.", "disp", None),
    "brand_show": ("Show it", "At startup, on the screensavers (it opens them and comes back every minute, and "
                   "takes the corner), or both.", "play", None),
    "brand_lettering": ("Lettering", "Big draws each letter dot as a cell, like the NUDGE logo. Text uses the "
                        "panels' font. Names too long for big letters switch to text.", "disp", None),
    "brand_style": ("Style", "Solid letters, junk-character fill, solid on static, inverted, a shimmer that keeps "
                    "twinkling, or wide double-size letters.", "pattern", None),
    "brand_reveal": ("Reveal", "How it appears: decoding out of junk, typed along the desk, swept in by a band "
                     "of static, or at once.", "speed", None),
    "brand_spread": ("Layout", "Desk keeps words together. Every repeats the name. Fill all splits it across "
                     "the desk. Custom lets you edit each screen.", "spacing", None),
    "brand_startup": ("At startup", "Play it after the NUDGE logo, or in its place.", "play", None),
    "palette_follow": ("Follow palettes", "HDR follows HDR Wheels on Kb. All also switches Bt and Kb for Curves, "
                       "Qualifier, Window and other palettes. Press Kb A or B to return.", "layout", None),
    "palette_open": ("Open palettes for knobs", "Turning Black Offset with Primaries showing opens HDR "
                     "Wheels, and an RGB LGG knob with HDR showing opens Primaries, instead of asking you to.",
                     "layout", None),
    "ofx_curated": ("Curated first page", "Known effects (Glow, Film Grain, Vignette…) start with their most used "
                    "controls. Off lists every effect in Resolve’s order.", "fx", None),
    "ofx_blend_last": ("Blend on knob 12", "Keep Blend on the last knob of every page. Off gives every page twelve "
                       "controls.", "knob", None),
    "ofx_auto": ("Auto-load OFX", "Load effects automatically when the selected node has an effect and Resolve’s Effects panel "
                 "is open. Otherwise press OFX Knobs.", "fx", None),
}
READOUT_SCENES = ("readout_wheels", "readout_contrast", "readout_saturation", "readout_hue", "readout_reframe",
                  "readout_ofx")
READOUT_EXTRAS = ("readout_curves", "readout_balance", "readout_hue_names", "readout_kb")
READOUT_PLACEMENT = ("readout_layout", "readout_numbers", "readout_graphics", "readout_reach", "readout_sides",
                     "readout_ties")
READOUT_CHOICES = (*READOUT_PLACEMENT, "readout_labels", "readout_meters")
OFX_FIELDS = ("ofx_auto", "ofx_curated", "ofx_blend_last")
GROUP_PLACES = {
    "resolve_knobs": ("Grading", "Knobs"), "resolve_rgb": ("Grading", "RGB LGG"),
    "resolve_balls": ("Grading", "Trackballs"), "resolve_rings": ("Grading", "Rings"),
    "resolve_ripple_balls": ("Grading", "Trackballs"), "resolve_ripple_rings": ("Grading", "Dials"),
    "resolve_offset": ("Grading", "Mf Offset"), "capture_knobs": ("Capture One", "Knobs"),
    "capture_balls": ("Capture One", "Trackballs"), "capture_rings": ("Capture One", "Rings"),
    "capture_ripple_balls": ("Capture One", "Trackballs"), "capture_ripple_rings": ("Capture One", "Dials"),
    "jog": ("Edit", None), "navigation": ("Edit", None), "ripple_navigation": ("Edit", None),
}
SCREEN_LABELS = {("bt", 0): "Bt", ("mf", 0): "Mf left", ("mf", 1): "Mf right", ("tk", 0): "Tk", ("kb", 0): "Kb"}
for surface, key in SCREEN_KEYS.items():
    FIELDS[key] = (SCREEN_LABELS[surface] + " · Line 1", "Leave both lines empty for a blank screen.", "disp", None)
    FIELDS[key + "_tagline"] = ("Line 2", "Two lines use the panel's text font.", "disp", None)

FIELD_PAGES = {
    "mf_cursor": HOME, "mf_cursor_feel": HOME,
    "resolve_fine": "Grading", "wipe_speed": "Grading", "ripple_fine": "Grading", "offset_speed": "Grading",
    "mf_color_offset": "Grading", "offset_ball_speed": "Grading", "capture_fine": "Capture One",
    "capture_mode": "Capture One", "tk_layout": "Assignments", "tk_a_action": "Assignments",
    "ofx_curated": OFX_PAGE, "ofx_blend_last": OFX_PAGE, "ofx_auto": OFX_PAGE,
    "palette_follow": HOME, "palette_open": HOME,
}


def flat_settings(preferences):
    result = {}
    for group, value in asdict(preferences).items():
        if isinstance(value, dict) and group != "assignments":
            result.update({f"{group}.{key}": setting for key, setting in value.items()})
        else:
            result[group] = value
    return result


def settings_limits(path):
    group, _, key = path.partition(".")
    if group in ("jog", "navigation", "ripple_navigation"):
        return JOG_LIMITS[key]
    return motion_limits(group)[key] if key else NUMBER_LIMITS[group]


def field_meta(key):
    group, _, name = key.partition(".")
    if name:
        table = JOG_FIELDS if group in ("jog", "navigation", "ripple_navigation") else MOTION_FIELDS
        if name == "sensitivity" and group in ("resolve_rgb", "resolve_knobs"):
            return (*table[name][:3], .01)
        return table[name]
    return FIELDS.get(key, (key.replace("_", " ").capitalize(), "", "gauge", None))


def assignment_slots():
    """Map every stored assignment key to its group and control index."""
    return {group.key(index): (group, index) for group in groups().values() for index in group.slots}


def recorded_key(event):
    """Translate a Windows Tk key event, ignoring lock keys and mouse buttons."""
    mask = (1 if event.state & 4 else 0) | (2 if event.state & 0x20000 else 0) | (4 if event.state & 1 else 0)
    return (mask, event.keycode) if chord(mask, event.keycode) else None


SCALE = 1.0  # Settings pixels per 96 dpi pixel, set when the window opens
SYSTEM_DPI_AWARE = -2  # DPI_AWARENESS_CONTEXT_SYSTEM_AWARE


def px(value):
    """Scale a 100% pixel size (or a tuple of them) to the display."""
    if isinstance(value, tuple):
        return tuple(px(item) for item in value)
    return value if SCALE == 1 else round(value * SCALE)


def animations_enabled():
    if sys.platform != "win32":
        return True
    import ctypes
    enabled = ctypes.c_int()
    try:
        # SPI_GETCLIENTAREAANIMATION follows Accessibility → Visual effects.
        return bool(ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0) and enabled.value)
    except (AttributeError, OSError):
        return False


def blend(start, end, amount):
    if amount <= 0:
        return start
    if amount >= 1:
        return end
    return "#" + "".join(f"{round(int(start[i:i+2], 16)*(1-amount) + int(end[i:i+2], 16)*amount):02X}"
                         for i in (1, 3, 5))


class SettingsMotion:
    """One clock for visual feedback. Replacing a transition never queues another input."""

    def __init__(self, root):
        self.root = root
        self.enabled = animations_enabled()
        self.active = {}
        self.job = None

    def start(self, widget, key, paint, duration=130):
        channel = (widget, key)
        self.active.pop(channel, None)
        if not self.enabled or not widget.winfo_ismapped():
            paint(1.0)
            return
        self.active[channel] = (monotonic(), duration / 1000, paint)
        paint(0.0)
        if self.job is None:
            self.job = self.root.after(15, self.tick)

    def tint(self, widget, option, target, duration=110):
        source = widget.cget(option)
        if source == target:
            self.active.pop((widget, option), None)
            return
        self.start(widget, option, lambda t: widget.configure(**{option: blend(source, target, t)}), duration)

    def cancel(self, widget, key):
        self.active.pop((widget, key), None)

    def tick(self):
        self.job = None
        now = monotonic()
        for channel, (start, duration, paint) in tuple(self.active.items()):
            widget, _ = channel
            if not widget.winfo_exists():
                del self.active[channel]
                continue
            t = min(1.0, (now - start) / duration)
            if t >= 1.0:
                del self.active[channel]
            paint(1 - (1 - t)**3)
        if self.active:
            self.job = self.root.after(15, self.tick)

    def stop(self):
        self.active.clear()
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None


def sharp_text():
    """Make this thread's windows DPI aware so Windows draws Settings sharply instead of stretching it.

    Returns the system DPI on Windows, or None. Only the calling thread (the one that runs Settings)
    changes, so the panel code keeps its unscaled screen coordinates. NUDGE_UI_SCALE overrides the scale.
    """
    override = os.environ.get("NUDGE_UI_SCALE")
    if override:
        try:
            return max(1.0, min(3.0, float(override))) * 96
        except ValueError:
            pass
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
        if not user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(SYSTEM_DPI_AWARE)):
            return None
        return float(user32.GetDpiForSystem()) or None
    except (AttributeError, OSError):
        return None


def leave_sharp_text():
    """Put the Settings thread back to the process's DPI awareness once the window has closed."""
    if sys.platform != "win32" or os.environ.get("NUDGE_UI_SCALE"):
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-1))  # DPI_AWARENESS_CONTEXT_UNAWARE
    except (AttributeError, OSError):
        pass


def set_scale(root, dpi):
    global SCALE
    SCALE = 1.0
    if dpi:
        SCALE = dpi / 96
        root.tk.call("tk", "scaling", dpi / 72)


def image_data(name):
    """The sharpest rendering of an image for the current scale (1x, 1.5x or 2x)."""
    if SCALE >= 1.75 and name in IMAGES_2X:
        return IMAGES_2X[name]
    if SCALE >= 1.25 and name in IMAGES_15X:
        return IMAGES_15X[name]
    return IMAGES[name]


def scale_canvas(canvas):
    """Scale a canvas drawn in 100% coordinates to the display."""
    if SCALE != 1:
        canvas.scale("all", 0, 0, SCALE, SCALE)


def on_width(parent, minimum, arrange):
    """Reflow only when crossing a logical-pixel breakpoint, including on high DPI screens."""
    previous = None

    def resize(event):
        nonlocal previous
        wide = event.width >= px(minimum)
        if wide != previous:
            previous = wide
            arrange(wide)

    parent.bind("<Configure>", resize, add="+")


def frameless_window():
    if os.environ.get("NUDGE_NATIVE_FRAME") == "1":
        return False
    return sys.platform == "win32" or os.environ.get("NUDGE_FRAMELESS") == "1"


def work_area(root):
    """Settings opens on the primary display. Use the same DPI context as Tk."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            # SPI_GETWORKAREA excludes the taskbar, including a top or side taskbar.
            if ctypes.WinDLL("user32").SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
        except (AttributeError, OSError):
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


class WindowsChrome:
    """Win32 calls that let a borderless Tk window keep its taskbar button, minimise, move and resize."""

    def __init__(self, root):
        import ctypes
        from ctypes import wintypes
        self.root = root
        # A private user32 with full prototypes: window handles are pointer sized on 64-bit Windows, and
        # other modules' calls through ctypes.windll keep their own defaults.
        user32 = self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetParent.restype = wintypes.HWND
        user32.GetParent.argtypes = (wintypes.HWND,)
        user32.GetWindowLongW.restype = wintypes.LONG
        user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
        user32.SetWindowLongW.restype = wintypes.LONG
        user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
        user32.ShowWindow.restype = wintypes.BOOL
        user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
        self.ctypes = ctypes

    @property
    def hwnd(self):
        return self.user32.GetParent(self.root.winfo_id())

    def attach(self):
        user32, hwnd = self.user32, self.hwnd
        extended = user32.GetWindowLongW(hwnd, -20)
        user32.SetWindowLongW(hwnd, -20, (extended & ~0x00000080) | 0x00040000)
        style = user32.GetWindowLongW(hwnd, -16)
        user32.SetWindowLongW(hwnd, -16, style | 0x00020000 | 0x00080000)
        try:
            preference = self.ctypes.c_int(2)
            self.ctypes.windll.dwmapi.DwmSetWindowAttribute(self.ctypes.c_void_p(hwnd), 33, self.ctypes.byref(preference), 4)
        except (AttributeError, OSError):
            pass
        self.root.withdraw()
        self.root.after(10, self.root.deiconify)

    def dark_caption(self):
        try:
            dwm, hwnd = self.ctypes.windll.dwmapi, self.hwnd
            dark = self.ctypes.c_int(1)
            dwm.DwmSetWindowAttribute(self.ctypes.c_void_p(hwnd), 20, self.ctypes.byref(dark), 4)
            caption = self.ctypes.c_int(int(RAIL[5:7] + RAIL[3:5] + RAIL[1:3], 16))
            dwm.DwmSetWindowAttribute(self.ctypes.c_void_p(hwnd), 35, self.ctypes.byref(caption), 4)
        except (AttributeError, OSError):
            pass

    def minimise(self):
        self.user32.ShowWindow(self.hwnd, 6)


class Tip:
    """A short hover description for an icon or a terse label."""

    def __init__(self, widget, text, window):
        self.widget, self.text, self.window, self.job, self.top = widget, text, window, None, None
        widget.bind("<Enter>", self.schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def schedule(self, _):
        if self.text:
            self.job = self.widget.after(450, self.show)

    def show(self):
        self.job = None
        if not self.widget.winfo_exists():
            return
        self.top = top = tk.Toplevel(self.widget, bg=LINE2)
        top.overrideredirect(True)
        label = tk.Label(top, text=self.text, bg="#1E2938", fg=INK2, font=self.window.font(9), justify="left",
                         wraplength=px(280), padx=px(9), pady=px(6))
        label.pack(padx=px(1), pady=px(1))
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + px(4)
        top.geometry(f"+{x}+{y}")
        try:
            top.attributes("-topmost", True)
        except tk.TclError:
            pass

    def hide(self, _=None):
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.top is not None:
            self.top.destroy()
            self.top = None


class Slider(tk.Canvas):
    """A flat slider with a default tick that edits a StringVar holding a number."""

    def __init__(self, parent, window, key, step, bg, width=130):
        super().__init__(parent, width=px(width), height=px(22), bg=bg, highlightthickness=0, bd=0, takefocus=True,
                         cursor="hand2")
        self.window, self.key, self.step = window, key, step
        self.low, self.high = settings_limits(key)
        self.variable = window.variables[key]
        self.integer = type(window.defaults[key]) is int
        self.thumb = window.img("thumb")
        self.thumb_hover = window.img("thumb-hover")
        self.hover = False
        self.dragging = False
        self.light = 0.0
        for sequence, handler in (("<Button-1>", self.press), ("<B1-Motion>", self.press),
                                  ("<Left>", lambda _: self.nudge(-1)), ("<Right>", lambda _: self.nudge(1)),
                                  ("<Configure>", lambda _: self.draw())):
            self.bind(sequence, handler)
        self.bind("<Enter>", lambda _: self.set_hover(True))
        self.bind("<Leave>", lambda _: self.set_hover(False))
        self.bind("<ButtonRelease-1>", self.finish_drag)
        self.shown = self.window.safe(self.key)
        self.token = self.variable.trace_add("write", self.value_changed)
        self.bind("<Destroy>", self.release)
        self.draw()

    def release(self, event):
        if event.widget is self:
            try:
                self.variable.trace_remove("write", self.token)
            except tk.TclError:
                pass

    def set_hover(self, hover):
        self.hover = hover
        if not self.dragging:
            self.highlight(0.55 if hover else 0.0)

    def highlight(self, target):
        start = self.light
        self.window.motion.start(self, "thumb", lambda t: self.paint_light(start + (target - start)*t),
                                 95 if target > start else 165)

    def paint_light(self, amount):
        self.light = amount
        self.draw()

    def finish_drag(self, _):
        self.dragging = False
        self.highlight(0.55 if self.hover else 0.0)

    def fraction(self, value):
        return max(0.0, min(1.0, (value - self.low) / (self.high - self.low)))

    def value_changed(self, *_):
        # A drag or keystroke takes over immediately.
        self.window.motion.cancel(self, "glide")
        self.shown = self.window.safe(self.key)
        self.draw()

    def glide_to(self, value):
        start = self.shown
        self.variable.set(str(value))
        end = self.shown
        if start is None or end is None or start == end:
            return

        def move(t):
            self.shown = end if t == 1 else start + (end - start) * t
            self.draw()

        self.window.motion.start(self, "glide", move, 150)

    def draw(self):
        if not self.winfo_exists():
            return
        value = self.shown
        width = max(int(self.winfo_width()), int(self["width"])) if self.winfo_ismapped() else int(self["width"])
        left, right, middle, rail, mark = px(8), width - px(8), px(11), px(2), px(6)
        self.delete("all")
        self.create_rectangle(left, middle - rail, right, middle + rail, fill="#2A3749", outline="")
        tick = left + (right - left) * self.fraction(self.window.defaults[self.key])
        if value is not None:
            x = left + (right - left) * self.fraction(value)
            self.create_rectangle(left, middle - rail, x, middle + rail,
                                  fill=blend(ACCENT, "#BCD9FC", self.light), outline="")
        self.create_rectangle(tick - 1, middle - mark, tick + 1, middle + mark, fill="#55667C", outline="")
        if value is not None:
            if self.light > 0.01:
                radius = px(8 + 3*self.light)
                self.create_oval(x-radius, middle-radius, x+radius, middle+radius, outline="",
                                 fill=blend(self["bg"], "#405D80", self.light))
            self.create_image(x, middle, image=self.thumb_hover if self.light > 0.3 else self.thumb)

    def store(self, value):
        value = max(self.low, min(self.high, round(value / self.step) * self.step))
        self.variable.set(str(round(value)) if self.integer else f"{value:.4g}")

    def press(self, event):
        self.focus_set()
        if not self.dragging:
            self.dragging = True
            self.highlight(1.0)
        width = self.winfo_width()
        portion = max(0.0, min(1.0, (event.x - px(8)) / max(1, width - px(16))))
        self.store(self.low + portion * (self.high - self.low))

    def nudge(self, direction):
        try:
            value = self.window.parse(self.key)
        except ValueError:
            value = self.window.defaults[self.key]
        self.store(value + direction * self.step)
        if self.window.motion.enabled and not self.dragging:
            self.paint_light(1.0)
            self.highlight(0.55 if self.hover else 0.0)
        return "break"


class PreferencesWindow:
    def __init__(self, preferences, submit, app_name, icon, exiting, *, pages=PAGES, devices=frozenset,
                 warp_shortcuts=False, preview=None, live_calibration=False, fx_history=LayoutHistory):
        self.submit = submit
        self.preview = preview
        self.preview_until = 0.0
        self.preview_job = None
        self.brand_screen = None
        self.exiting = exiting
        self.app_name = app_name
        self.pages = tuple(pages)
        self.defaults = flat_settings(Preferences())
        self.baseline = flat_settings(preferences)
        self.assignments = preferences.assignments.copy()
        self.warp_shortcuts = warp_shortcuts
        self.assignment_choice = None
        self.assignment_slot = {}
        self.results = SimpleQueue()
        self.presses = SimpleQueue()  # (panel, control index) pressed on the desk while Assignments is open
        self.dialog = None
        self.calibration = None
        self.live_calibration = live_calibration
        self.fx_history = fx_history
        self.fx_snapshot = None
        self.fx_selected = None
        self.fx_follow = True
        self.fx_help = False
        self.fx_group = None
        self.fx_page_number = 0
        self.calibration_end = 0
        self.pending = False
        self.needs_save = False
        self.closed = False
        self.page = HOME
        self.control = {"Grading": "Knobs", "Capture One": "Knobs"}
        self.nav = {}
        self.extra_nav = {}
        self.detect_devices = devices
        self.devices = frozenset()
        self.chart_job = None
        self.chart = None
        self.poll_job = None
        self.notice_job = None
        self.home_job = None
        self.notice = ""
        self.images = {}
        self.fonts = {}
        self.row_widgets = {}
        self.preset_buttons = {}
        self.search_window = None
        self.show_all_changes = False
        self.sample_control = "Lift"
        self.chrome = None
        self.frameless = frameless_window()
        self.move_origin = self.resize_origin = None

        dpi = sharp_text()
        self.root = root = tk.Tk()
        self.motion = SettingsMotion(root)
        set_scale(root, dpi)
        root.title(f"{app_name} · Settings")
        root.configure(bg=LINE if self.frameless else GROUND)
        self.auto_geometry = None
        left, top, right, bottom = work_area(root)
        available = right - left
        width = min(available, px(1180), max(px(860), available - px(70)))
        # Reserve room for the native title bar when using the system frame.
        self.height_limit = max(1, bottom - top - px(24 if self.frameless else 72))
        height = min(px(800), self.height_limit)
        x = left + (right - left - width) // 2
        self.opening_top = top + px(12)
        y = self.opening_top + (self.height_limit - height) // 3
        opacity = root.attributes("-alpha") if sys.platform == "win32" else None
        if opacity is not None:
            root.attributes("-alpha", 0)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.minsize(min(width, px(860)), min(height, px(580)))
        try:
            root.iconbitmap(str(icon))
        except tk.TclError:
            pass
        families = set(tkfont.families(root))
        self.family = next((name for name in ("Segoe UI", "Inter", "Noto Sans", "DejaVu Sans") if name in families),
                           "TkDefaultFont")
        self.mono = next((name for name in ("Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono")
                          if name in families), "TkFixedFont")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", self.escape)
        root.bind("<Control-Return>", lambda _: self.apply())
        root.bind("<Control-k>", lambda _: self.open_search())
        root.bind("<Control-K>", lambda _: self.open_search())
        root.bind("<Control-f>", lambda _: self.open_search())
        self.variables = {
            key: (tk.BooleanVar(root, value) if type(value) is bool
                  else tk.StringVar(root, SETTING_CHOICES.get(key, {}).get(value, str(value))))
            for key, value in self.baseline.items() if key != "assignments"
        }
        self.draft_traces = [(variable, variable.trace_add("write", self.draft_changed))
                             for variable in self.variables.values()]

        frame = tk.Frame(root, bg=GROUND)
        frame.pack(fill="both", expand=True, padx=px(1) if self.frameless else 0, pady=px(1) if self.frameless else 0)
        self.build_titlebar(frame)
        layout = tk.Frame(frame, bg=GROUND)
        layout.pack(fill="both", expand=True)
        self.build_rail(layout)

        content = self.content = tk.Frame(layout, bg=GROUND)
        content.pack(side="right", fill="both", expand=True)
        heading = tk.Frame(content, bg=GROUND)
        heading.pack(fill="x", padx=px(28), pady=px((20, 14)))
        self.title = self.text(heading, "", 19, INK, GROUND, bold=True)
        self.title.pack(side="left")
        self.context = tk.Label(heading, text="", bg=ACCENT_SOFT, fg=ACCENT, font=self.font(8, True), padx=px(7), pady=px(2))
        self.heading_tools = tk.Frame(heading, bg=GROUND)
        self.heading_tools.pack(side="right")

        surface = tk.Frame(content, bg=GROUND)
        surface.pack(fill="both", expand=True, padx=px((28, 10)))
        self.scroll = tk.Canvas(surface, background=GROUND, highlightthickness=0, bd=0)
        self.scroll.pack(side="left", fill="both", expand=True)
        scrollbar = tk.Scrollbar(surface, orient="vertical", command=self.scroll.yview, width=px(10), bd=0,
                                 troughcolor=GROUND, bg=LINE2, activebackground=MUTED, relief="flat",
                                 highlightthickness=0, elementborderwidth=0)

        def scroll_state(first, last):
            scrollbar.set(first, last)
            if float(first) > 0 or float(last) < 1:
                if not scrollbar.winfo_manager():
                    scrollbar.pack(side="right", fill="y", padx=px((6, 0)))
            elif scrollbar.winfo_manager():
                scrollbar.pack_forget()

        self.scroll.configure(yscrollcommand=scroll_state)
        self.body = tk.Frame(self.scroll, bg=GROUND)
        self.window = self.scroll.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self.update_scroll_region)
        self.scroll.bind("<Configure>", self.update_scroll_region)
        root.bind("<MouseWheel>", self.wheel, add="+")
        if root.tk.call("tk", "windowingsystem") == "x11":
            root.bind("<Button-4>", self.wheel, add="+")
            root.bind("<Button-5>", self.wheel, add="+")
        self.build_bar(content)
        self.bar.bind("<Map>", self.update_scroll_region)
        self.bar.bind("<Unmap>", self.update_scroll_region)
        if self.frameless:
            grip = tk.Label(content, image=self.img("dot-off"), bg=GROUND,
                            cursor="size_nw_se" if root.tk.call("tk", "windowingsystem") == "win32"
                            else "bottom_right_corner")
            grip.place(relx=1, rely=1, anchor="se", x=-px(3), y=-px(3))
            grip.bind("<ButtonPress-1>", self.start_resize)
            grip.bind("<B1-Motion>", self.resize)

        if not self.refresh_devices():
            self.show_page(self.page)
        self.draft_changed()
        self.setup_frame()
        self.fit_page(opening=True)
        if opacity is not None:
            root.attributes("-alpha", opacity)
        self.poll_job = root.after(80, self.poll)

    # Look and feel -------------------------------------------------------------------------------------------

    def img(self, name):
        if name not in self.images:
            self.images[name] = tk.PhotoImage(master=self.root, data=image_data(name))
        return self.images[name]

    def icon(self, name, tone="muted"):
        return self.img(f"{name}-{tone}")

    def switch_image(self, position):
        """Cache the short slide between the existing two switch images at their actual DPI."""
        step = round(position * 12)
        if step in (0, 12):
            return self.img("toggle-on" if step else "toggle-off")
        key = f"switch-{step}"
        if key not in self.images:
            base = self.img("toggle-off")
            width, height = base.width(), base.height()
            radius = height / 2
            track = blend("#2A3749", ACCENT, step / 12)
            knob = blend("#8FA0B6", ACCENT_INK, step / 12)
            center = radius + (width-height) * step / 12

            def ramp(a, b):
                return [bytes.fromhex(blend(a, b, i/8)[1:]) for i in range(9)]

            edge, thumb = ramp(SURFACE, track), ramp(track, knob)
            pixels = bytearray(f"P6\n{width} {height}\n255\n".encode("ascii"))
            for row in range(height):
                y = row + 0.5 - radius
                for col in range(width):
                    x = col + 0.5
                    inner = radius * 0.7 + 0.5 - hypot(x-center, y)
                    if inner > 0:
                        pixels.extend(thumb[min(8, round(inner*8))])
                    else:
                        outer = radius + 0.5 - hypot(max(0, radius-x, x-width+radius), y)
                        pixels.extend(edge[max(0, min(8, round(outer*8)))])
            self.images[key] = tk.PhotoImage(master=self.root, data=bytes(pixels), format="PPM")
        return self.images[key]

    def font(self, size, bold=False, mono=False):
        key = size, bold, mono
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(root=self.root, family=self.mono if mono else self.family, size=size,
                                          weight="bold" if bold else "normal")
        return self.fonts[key]

    def text(self, parent, message, size, color, bg, *, bold=False, wrap=0, mono=False):
        return tk.Label(parent, text=message, bg=bg, fg=color, anchor="w", justify="left",
                        font=self.font(size, bold, mono), wraplength=px(wrap), borderwidth=0, padx=0, pady=0)

    def button(self, parent, text, command, *, kind="normal", icon=None, bg=None, tip=None):
        colours = {"normal": (RAISED, INK, HOVER, LINE2), "primary": (ACCENT, ACCENT_INK, "#B4D3FA", ACCENT),
                   "ghost": (bg or SURFACE, INK2, RAISED, bg or SURFACE)}[kind]
        tone = "dark" if kind == "primary" else ("ink" if kind == "normal" else "muted")
        widget = tk.Button(parent, text=text, command=command, bg=colours[0], fg=colours[1], activebackground=colours[2],
                           activeforeground=colours[1], relief="flat", bd=0, padx=px(11) if text else 6, pady=px(5),
                           font=self.font(9, kind == "primary"), cursor="hand2", highlightthickness=1,
                           highlightbackground=colours[3], highlightcolor=ACCENT, takefocus=True,
                           disabledforeground=MUTED)
        if icon:
            widget.configure(image=self.icon(icon, tone), compound="left" if text else "center")
            if text:
                widget.configure(text=" " + text)
        if tip:
            Tip(widget, tip, self)
        widget.bind("<Enter>", lambda _: self.motion.tint(widget, "bg", colours[2])
                    if widget["state"] != "disabled" else None, add="+")
        widget.bind("<Leave>", lambda _: self.motion.tint(widget, "bg", colours[0]), add="+")
        return widget

    def icon_button(self, parent, icon, command, tip, bg=GROUND):
        widget = tk.Button(parent, image=self.icon(icon), command=command, bg=bg, activebackground=RAISED,
                           relief="flat", bd=0, width=px(28), height=px(28), cursor="hand2", highlightthickness=0,
                           takefocus=True)
        widget.bind("<Enter>", lambda _: widget.configure(image=self.icon(icon, "ink")), add="+")
        widget.bind("<Leave>", lambda _: widget.configure(image=self.icon(icon)), add="+")
        Tip(widget, tip, self)
        return widget

    def segmented(self, parent, options, current, command, *, bg=GROUND, small=False):
        """Options are (value, label, icon or None, marked). Returns the container."""
        box = tk.Frame(parent, bg=GROUND, highlightbackground=LINE, highlightthickness=1, padx=px(3), pady=px(3))
        for value, label, icon, marked in options:
            on = value == current
            cell = tk.Label(box, text=(" " + label) if icon and label else label, bg=RAISED if on else GROUND,
                            fg=INK if on else MUTED, font=self.font(9, on), padx=px(8) if small else 11, pady=px(4),
                            cursor="hand2", takefocus=True,
                            highlightthickness=1, highlightbackground=LINE2 if on else GROUND, highlightcolor=ACCENT)
            if icon:
                cell.configure(image=self.icon(icon, "accent" if on else "muted"), compound="left")
            cell.pack(side="left", padx=px(1))
            if marked:
                tk.Label(box, image=self.img("dot-mod"), bg=GROUND).pack(side="left", padx=px((0, 3)))
            choose = (lambda _=None, item=value: command(item))
            cell.bind("<Button-1>", choose)
            cell.bind("<Return>", choose)
            cell.bind("<space>", choose)
            cell.selected = on
            cell.bind("<Enter>", lambda e: self.motion.tint(e.widget, "fg", INK))
            cell.bind("<Leave>", lambda e: self.motion.tint(e.widget, "fg", INK if e.widget.selected else MUTED))
        return box

    def wheel(self, event):
        # Find the nearest scrollable region even over a heading, slider or entry.
        # A long list owns the wheel at its ends too, so the page stays put.
        if self.dialog is not None:
            return
        widget = event.widget
        while widget is not None:
            if widget is self.scroll or getattr(widget, "assignment_choices", False):
                first, last = widget.yview()
                if last - first < 1:
                    delta = {4: -120, 5: 120}.get(event.num, 0) or -event.delta
                    distance = delta * px(42) / 120 + getattr(widget, "wheel_fraction", 0)
                    pixels = round(distance)
                    widget.wheel_fraction = distance - pixels
                    if pixels:
                        widget.yview_moveto(first + pixels * (last - first) / max(1, widget.winfo_height()))
                    return "break"
                if widget is self.scroll:
                    return "break"
            widget = getattr(widget, "master", None)

    # Window chrome -------------------------------------------------------------------------------------------

    def build_titlebar(self, parent):
        bar = self.titlebar = tk.Frame(parent, bg=RAIL, height=px(44))
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x")
        brand = tk.Frame(bar, bg=RAIL, width=px(200))
        brand.pack(side="left", fill="y", padx=px((14, 0)))
        brand.pack_propagate(False)
        mark = tk.Label(brand, image=self.img("mark"), bg=RAIL)
        mark.pack(side="left")
        if self.app_name == "Nudge":
            # The NUDGE wordmark in the panel font, the G nudged up and lit blue.
            name = tk.Label(brand, image=self.img("wordmark"), bg=RAIL)
            name.pack(side="left", padx=px((9, 0)))
        else:
            name = tk.Label(brand, text=f" {self.app_name}", bg=RAIL, fg=INK, font=self.font(10, True))
            name.pack(side="left")
        crumb = tk.Label(brand, text=" Settings", bg=RAIL, fg=MUTED, font=self.font(10))
        crumb.pack(side="left")
        search = tk.Label(bar, text="  Search", image=self.icon("search"), compound="left", bg=SURFACE, fg=MUTED,
                          font=self.font(9), anchor="w", padx=px(10), pady=px(4), cursor="xterm", width=px(300),
                          highlightthickness=1, highlightbackground=LINE)
        search.pack(side="left", pady=px(8))
        on_width(bar, 980, lambda wide: search.configure(width=px(300 if wide else 165)))
        search.bind("<Button-1>", lambda _: self.open_search())
        tk.Label(search, text="Ctrl K", bg=SURFACE, fg=FAINT, font=self.font(8, mono=True)).place(relx=1, rely=.5,
                                                                                               anchor="e", x=-px(6))
        right = tk.Frame(bar, bg=RAIL)
        right.pack(side="right", fill="y")
        if self.frameless:
            for image, hot, command, tip in (("win-close", CLOSE_HOT, self.close, "Close"),
                                             ("win-min", HOVER, self.minimise, "Minimise")):
                button = tk.Label(right, image=self.img(image), bg=RAIL, width=px(46), cursor="hand2")
                button.pack(side="right", fill="y")
                button.bind("<Enter>", lambda _, b=button, h=hot, i=image: b.configure(
                    bg=h, image=self.img("win-close-hot" if i == "win-close" else i)))
                button.bind("<Leave>", lambda _, b=button, i=image: b.configure(bg=RAIL, image=self.img(i)))
                button.bind("<ButtonRelease-1>", lambda _, c=command: c())
                Tip(button, tip, self)
        self.chips = tk.Frame(right, bg=RAIL)
        self.chips.pack(side="right", padx=px((0, 10)))
        for widget in (bar, brand, mark, name, crumb):
            widget.bind("<ButtonPress-1>", self.start_move)
            widget.bind("<B1-Motion>", self.move)

    def update_chips(self):
        for widget in self.chips.winfo_children():
            widget.destroy()
        # The dual Kb preview adds a Kb 2 chip, lit or dark, so its state is visible here too.
        dual = bool({"kb2", "kb2-off"} & self.devices)
        for panel in ("bt", "mf", "tk", "kb", *(("kb2",) if dual else ()), "ripple"):
            on = panel in self.devices
            chip = tk.Label(self.chips, text=" " + PANEL_SHORT[panel], image=self.img("dot-ok" if on else "dot-off"),
                            compound="left", bg=SURFACE, fg=INK2 if on else FAINT, font=self.font(8, True),
                            padx=px(7), pady=px(2))
            chip.pack(side="left", padx=px(2), pady=px(12))
            tip = f"{PANELS.get(panel, 'Element-Kb 2')} {'connected' if on else 'not connected'}"
            if panel == "kb2" and not on:
                tip += ". The reason is in preview-settings\\panel-beater.log"
            Tip(chip, tip, self)

    def setup_frame(self):
        if sys.platform == "win32":
            try:
                self.chrome = WindowsChrome(self.root)
            except (AttributeError, OSError):
                self.chrome = None
        if not self.frameless:
            if self.chrome is not None:
                self.root.after(20, self.chrome.dark_caption)
            return
        self.root.overrideredirect(True)
        if self.chrome is not None:
            def attach():
                try:
                    self.chrome.attach()
                except (AttributeError, OSError, tk.TclError):
                    self.frameless = False
                    self.root.overrideredirect(False)
            self.root.after(30, attach)

    def minimise(self):
        if self.chrome is not None:
            self.chrome.minimise()
        else:
            self.root.overrideredirect(False)
            self.root.iconify()
            self.root.bind("<Map>", self.restore_frame, add="+")

    def restore_frame(self, _):
        if self.frameless and self.root.state() == "normal":
            self.root.overrideredirect(True)

    # Moving and resizing stay inside Tk. Handing the drag to Windows (WM_NCLBUTTONDOWN) ran a modal
    # move loop inside a Tk callback on the tray thread, which crashed Nudge on some setups (1.3.0-1.3.1).
    def start_move(self, event):
        if self.frameless:
            self.move_origin = event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y()

    def move(self, event):
        if self.frameless and self.move_origin is not None:
            dx, dy = self.move_origin
            self.root.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def start_resize(self, event):
        self.resize_origin = event.x_root, event.y_root, self.root.winfo_width(), self.root.winfo_height()

    def resize(self, event):
        if self.resize_origin is not None:
            x, y, width, height = self.resize_origin
            min_width, min_height = self.root.minsize()
            self.root.geometry(f"{max(min_width, width + event.x_root - x)}x{max(min_height, height + event.y_root - y)}")

    def build_rail(self, parent):
        rail = self.rail = tk.Frame(parent, bg=RAIL, width=px(208))
        rail.pack(side="left", fill="y")
        rail.grid_propagate(False)
        rail.columnconfigure(0, weight=1)
        tk.Frame(parent, bg=LINE, width=1).pack(side="left", fill="y")
        row = 0

        def header(title):
            nonlocal row
            self.text(rail, title.upper(), 8, FAINT, RAIL, bold=True).grid(row=row, column=0, sticky="w",
                                                                           padx=px(20), pady=px((16, 5)))
            row += 1

        def entry(page):
            nonlocal row
            holder = tk.Frame(rail, bg=RAIL)
            holder.grid(row=row, column=0, sticky="ew", padx=px(10), pady=px(1))
            row += 1
            marker = tk.Frame(holder, bg=RAIL, width=px(3))
            marker.pack(side="left", fill="y")
            link = tk.Label(holder, text="  " + page, image=self.icon(PAGE_ICONS.get(page, "plug")), compound="left",
                            anchor="w", bg=RAIL, fg=INK2, font=self.font(10), padx=px(10), pady=px(7),
                            cursor="hand2", takefocus=True)
            link.pack(side="left", fill="x", expand=True)
            go = (lambda _=None, name=page: self.goto(name))
            link.bind("<Button-1>", go)
            link.bind("<Return>", go)
            link.bind("<Enter>", lambda _: self.motion.tint(link, "bg", SURFACE) if self.page != page else None)
            link.bind("<Leave>", lambda _: self.motion.tint(link, "bg", RAIL) if self.page != page else None)
            return link, marker

        for title, names in SECTIONS:
            names = [name for name in names if name == HOME or name in self.pages]
            if not names:
                continue
            header(title)
            for name in names:
                if name == HOME:
                    self.extra_nav[HOME] = entry(HOME)
                else:
                    self.nav[name] = entry(name)
        for name in self.pages:
            if name not in self.nav:
                self.nav[name] = entry(name)
        if sys.platform == "win32" and "Assignments" in self.pages:
            header("Plug-ins")
            self.extra_nav[OFX_PAGE] = entry(OFX_PAGE)
        rail.rowconfigure(row, weight=1)
        footer = tk.Frame(rail, bg=RAIL)
        footer.grid(row=row + 1, column=0, sticky="ew", padx=px(20), pady=px(12))
        self.text(footer, f"Nudge {APP_VERSION} · build {APP_BUILD}", 8, FAINT, RAIL).pack(side="left")

    def all_nav(self):
        return {**self.extra_nav, **self.nav}

    # Pending changes bar -------------------------------------------------------------------------------------

    def build_bar(self, parent):
        bar = self.bar = tk.Frame(parent, bg="#1E2938", highlightbackground=LINE2, highlightthickness=1,
                                  padx=px(8), pady=px(6))
        self.bar_dot = tk.Label(bar, image=self.img("dot-mod"), bg="#1E2938")
        self.bar_dot.pack(side="left", padx=px((6, 6)))
        self.status = tk.Label(bar, text="", bg="#1E2938", fg=INK, font=self.font(9, True))
        self.status.pack(side="left", padx=px((0, 12)))
        self.discard_button = self.button(bar, "Discard", self.discard, kind="ghost", bg="#1E2938")
        self.discard_button.pack(side="left", padx=px((0, 6)))
        self.apply_button = self.button(bar, "Apply", self.apply, kind="primary")
        self.apply_button.pack(side="left")
        Tip(self.apply_button, "Ctrl+Enter", self)

    def show_bar(self, message, dirty):
        self.status.configure(text=message)
        self.bar_dot.configure(image=self.img("dot-mod" if dirty else "dot-ok"))
        for widget in (self.discard_button, self.apply_button):
            if dirty and not widget.winfo_manager():
                widget.pack(side="left", padx=px((0, 6)) if widget is self.discard_button else 0)
            elif not dirty and widget.winfo_manager():
                widget.pack_forget()
        if not self.bar.winfo_manager():
            self.bar.place(relx=.5, rely=1, y=-px(16), anchor="s")
            self.bar.lift()
            self.motion.start(self.content, "changes", lambda t: self.bar.place_configure(y=-round(px(11 + 5*t))), 150)

    def notify(self, message):
        self.notice = message
        if self.notice_job is not None:
            self.root.after_cancel(self.notice_job)
        self.notice_job = self.root.after(3500, self.clear_notice)
        self.draft_changed()

    def clear_notice(self):
        self.notice_job = None
        self.notice = ""
        self.draft_changed()

    # Building blocks -----------------------------------------------------------------------------------------

    def columns(self, parent=None, ratio=(1, 1)):
        band = tk.Frame(parent or self.body, bg=GROUND)
        band.pack(fill="x")
        left = tk.Frame(band, bg=GROUND)
        right = tk.Frame(band, bg=GROUND)
        def arrange(split):
            band.columnconfigure(0, weight=ratio[0] if split else 1, uniform="cards" if split else "")
            band.columnconfigure(1, weight=ratio[1] if split else 0, uniform="cards" if split else "")
            left.grid(row=0, column=0, sticky="nsew", padx=px((0, 7)) if split else 0)
            right.grid(row=0 if split else 1, column=1 if split else 0, sticky="nsew", padx=px((7, 0)) if split else 0)

        on_width(band, 840, arrange)
        return left, right

    def card(self, title=None, parent=None, *, icon=None, stretch=False, side=None):
        card = tk.Frame(parent or self.body, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        if side:
            card.pack(side=side, fill="both", expand=True, padx=px((0, 14)) if side == "left" else 0)
        else:
            card.pack(fill="both" if stretch else "x", expand=stretch, pady=px((0, 14)))
        card.tools = None
        if title is not None:
            head = tk.Frame(card, bg=SURFACE)
            head.pack(fill="x", padx=px(14), pady=px((11, 4)))
            if icon:
                self.badge(head, icon).pack(side="left", padx=px((0, 9)))
            self.text(head, title, 10, INK, SURFACE, bold=True).pack(side="left")
            card.tools = tk.Frame(head, bg=SURFACE)
            card.tools.pack(side="right")
        card.first_row = True
        return card

    def badge(self, parent, icon, tone="muted"):
        box = tk.Label(parent, image=self.icon(icon, tone), bg=RAISED, width=px(26), height=px(26))
        return box

    def tag(self, parent, text, tone="muted"):
        colour = {"muted": (RAISED, MUTED), "mod": ("#2A2418", MOD), "accent": (ACCENT_SOFT, ACCENT),
                  "ok": ("#16291F", OK)}[tone]
        return tk.Label(parent, text=text, bg=colour[0], fg=colour[1], font=self.font(8, True), padx=px(6), pady=px(1))

    def slot_map(self, parent, index, panel, colour=ACCENT):
        """Mark a position on the physical four rows of three, counted from top left."""
        tile = tk.Canvas(parent, width=px(24), height=px(29), highlightthickness=0, bg=SURFACE)
        draw = tile.create_oval if panel == "kb" else tile.create_rectangle
        for i in range(12):
            x, y = 2 + i % 3 * 7, 2 + i // 3 * 7
            draw(px(x), px(y), px(x + 5), px(y + 5), outline="", fill=colour if i == index else "#42536A")
        return tile

    def row(self, card, key, title=None, description=None, icon=None):
        meta = field_meta(key) if key else (title, description, icon, None)
        title = title or meta[0]
        description = description if description is not None else meta[1]
        icon = icon or meta[2]
        if not card.first_row:
            tk.Frame(card, bg=LINE, height=1).pack(fill="x")
        card.first_row = False
        frame = tk.Frame(card, bg=SURFACE, padx=px(14), pady=px(7))
        frame.pack(fill="x")
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(2, minsize=px(22))
        frame.columnconfigure(5, minsize=px(34))
        frame.badge = self.badge(frame, icon)
        frame.badge.grid(row=0, column=0, padx=px((0, 10)))
        frame.icon_name = icon
        label = self.text(frame, title, 10, INK, SURFACE, bold=True)
        label.grid(row=0, column=1, sticky="w")
        if description:
            Tip(label, description, self)
            Tip(frame.badge, description, self)
        frame.mark = tk.Label(frame, image=self.img("dot-mod"), bg=SURFACE)
        if key:
            self.row_widgets[key] = frame
        return frame

    def mark_row(self, frame, key):
        try:
            modified = self.parse(key) != self.defaults[key]
        except ValueError:
            modified = True
        if not frame.winfo_exists():
            return modified
        frame.badge.configure(image=self.icon(frame.icon_name, "mod" if modified else "muted"))
        if modified:
            frame.mark.grid(row=0, column=2, padx=px((0, 8)))
        else:
            frame.mark.grid_remove()
        return modified

    def number(self, card, key, title=None, description=None, increment=None):
        frame = self.row(card, key, title, description)
        step = increment or field_meta(key)[3] or 1
        variable = self.variables[key]
        slider = frame.slider = Slider(frame, self, key, step, SURFACE)
        slider.grid(row=0, column=3, padx=px((0, 8)))
        entry = tk.Entry(frame, textvariable=variable, width=6, justify="right", bg=GROUND, fg=INK,
                         insertbackground=INK, relief="flat", font=self.font(9, mono=True), highlightthickness=1,
                         highlightbackground=LINE, highlightcolor=ACCENT, bd=0)
        entry.grid(row=0, column=4, ipady=px(4), ipadx=px(4))
        reset = self.icon_button(frame, "reset", lambda: slider.glide_to(self.defaults[key]),
                                 "Back to default", bg=SURFACE)
        reset.grid(row=0, column=5, padx=px((6, 0)))

        def refresh(*_):
            if not frame.winfo_exists():
                return
            modified = self.mark_row(frame, key)
            try:
                self.parse(key)
                entry.configure(highlightbackground=MOD if modified else LINE)
            except ValueError:
                entry.configure(highlightbackground="#E5534B")
            reset.configure(state="normal" if modified else "disabled")
            if modified:
                reset.grid()
            else:
                reset.grid_remove()

        entry.bind("<Up>", lambda _: slider.nudge(1))
        entry.bind("<Down>", lambda _: slider.nudge(-1))
        token = variable.trace_add("write", refresh)
        entry.bind("<Destroy>", lambda _: variable.trace_remove("write", token))
        refresh()
        return frame

    def check(self, card, key, title=None, description=None, *, rebuild=False):
        frame = self.row(card, key, title, description)
        variable = self.variables[key]
        switch = tk.Label(frame, bg=SURFACE, cursor="hand2", takefocus=True)
        switch.grid(row=0, column=3, sticky="e")
        switch.position = float(variable.get())

        def flip(_=None):
            variable.set(not variable.get())
            if rebuild:
                self.show_page(self.page)

        def refresh(*_):
            if switch.winfo_exists():
                start, end = switch.position, float(variable.get())

                def slide(t):
                    switch.position = start + (end - start) * t
                    switch.configure(image=self.switch_image(switch.position))

                if start == end or rebuild:
                    self.motion.cancel(switch, "slide")
                    slide(1.0)
                else:
                    self.motion.start(switch, "slide", slide, 140)
                self.mark_row(frame, key)

        for sequence in ("<Button-1>", "<space>", "<Return>"):
            switch.bind(sequence, flip)
        token = variable.trace_add("write", refresh)
        switch.bind("<Destroy>", lambda _: variable.trace_remove("write", token))
        refresh()
        return frame

    def flags(self, card, title, description, icon, keys):
        """One row of on/off chips, one per yes/no setting, for settings that belong together.
        Without a title the row continues the one above: no divider and no icon."""
        if not title:
            card.first_row = True
        frame = self.row(card, None, title, description, icon)
        if not title:
            frame.badge.grid_remove()
            frame.configure(pady=0)
        holder = tk.Frame(frame, bg=SURFACE)
        holder.grid(row=0, column=3, sticky="e")
        for key in keys:
            self.row_widgets[key] = frame

        def render(*_):
            if not holder.winfo_exists():
                return
            for widget in holder.winfo_children():
                widget.destroy()
            box = tk.Frame(holder, bg=GROUND, highlightbackground=LINE, highlightthickness=1, padx=px(3), pady=px(3))
            box.pack()
            for key in keys:
                on = bool(self.variables[key].get())
                changed = on != bool(self.defaults[key])
                chip = tk.Label(box, text=field_meta(key)[0], bg=ACCENT_SOFT if on else GROUND,
                                fg=INK if on else FAINT, font=self.font(9, on), padx=px(7), pady=px(4), cursor="hand2",
                                takefocus=True, highlightthickness=1,
                                highlightbackground=ACCENT if on else GROUND, highlightcolor=ACCENT)
                chip.pack(side="left", padx=px(1))
                if changed:
                    tk.Label(box, image=self.img("dot-mod"), bg=GROUND).pack(side="left", padx=px((0, 3)))
                Tip(chip, field_meta(key)[1], self)
                flip = (lambda _=None, k=key: self.variables[k].set(not self.variables[k].get()))
                for sequence in ("<Button-1>", "<space>", "<Return>"):
                    chip.bind(sequence, flip)
            changed = any(bool(self.variables[key].get()) != bool(self.defaults[key]) for key in keys)
            if title:
                frame.badge.configure(image=self.icon(icon, "mod" if changed else "muted"))

        tokens = [(key, self.variables[key].trace_add("write", render)) for key in keys]
        holder.bind("<Destroy>", lambda _: [self.variables[k].trace_remove("write", t) for k, t in tokens])
        render()
        return frame

    def desk_order(self, card):
        """The panels as chips, left to right. Clicking one moves it one place left (the first wraps to the end)."""
        key = "desk_order"
        frame = self.row(card, key)
        holder = tk.Frame(frame, bg=SURFACE)
        holder.grid(row=0, column=3, sticky="e")

        def move(name):
            order = self.parse(key).split(",")
            index = order.index(name)
            if index == 0:
                order = order[1:] + order[:1]
            else:
                order[index - 1], order[index] = order[index], order[index - 1]
            self.set_value(key, ",".join(order))

        def render(*_):
            if not holder.winfo_exists():
                return
            for widget in holder.winfo_children():
                widget.destroy()
            order = self.parse(key).split(",")
            self.segmented(holder, [(name, name.capitalize(), None, False) for name in order], None, move,
                           small=True).pack()
            self.mark_row(frame, key)

        token = self.variables[key].trace_add("write", render)
        holder.bind("<Destroy>", lambda _: self.variables[key].trace_remove("write", token))
        render()
        return frame

    def choice(self, card, key, options=None, *, small=False, title=None, rebuild=False, short=None, below=False):
        """A segmented control bound to a named setting such as the Tk layout (below: on its own line)."""
        frame = self.row(card, key, title)
        holder = tk.Frame(frame, bg=SURFACE)
        if below:
            holder.grid(row=1, column=1, columnspan=5, sticky="w", pady=px((6, 0)))
        else:
            holder.grid(row=0, column=3, sticky="e")
        values = options or tuple(SETTING_CHOICES[key].values())

        def pick(value):
            if self.variables[key].get() == value:
                return
            self.variables[key].set(value)
            if rebuild:
                self.show_page(self.page)

        # Keep the button under the pointer alive for the entire click, including
        # double clicks and keyboard repeats. These choices have no marker widgets.
        bar = self.segmented(holder, [(value, (short or {}).get(value, value), None, False) for value in values],
                             self.variables[key].get(), pick, small=small)
        bar.pack()

        def render(*_):
            if not holder.winfo_exists():
                return
            current = self.variables[key].get()
            for value, cell in zip(values, bar.winfo_children()):
                on = value == current
                if cell.selected != on:
                    cell.selected = on
                    cell.configure(font=self.font(9, on), highlightbackground=LINE2 if on else GROUND)
                    self.motion.tint(cell, "bg", RAISED if on else GROUND)
                    self.motion.tint(cell, "fg", INK if on else MUTED)
            self.mark_row(frame, key)

        token = self.variables[key].trace_add("write", render)
        holder.bind("<Destroy>", lambda _: self.variables[key].trace_remove("write", token))
        render()
        return frame

    def link_row(self, card, title, value, icon, command, description=""):
        frame = self.row(card, None, title, description, icon)
        self.button(frame, value, command, icon="chev").grid(row=0, column=3, sticky="e")
        return frame

    def heading_button(self, icon, command, tip):
        self.icon_button(self.heading_tools, icon, command, tip).pack(side="right", padx=px((6, 0)))

    # Navigation ----------------------------------------------------------------------------------------------

    def update_scroll_region(self, event):
        if event.widget is self.scroll:
            self.scroll.itemconfigure(self.window, width=max(1, event.width - px(18)))
        bounds = self.scroll.bbox(self.window)
        if bounds:
            x, y, right, bottom = bounds
            # Only the empty footer can be clipped. Restore it while Apply overlays the page.
            if not self.bar.winfo_ismapped():
                bottom = max(1, bottom - px(APPLY_SPACE) + px(10))
            self.scroll.configure(scrollregion=(x, y, right, max(bottom, self.scroll.winfo_height())))

    def fit_page(self, *, opening=False):
        """Grow to fit the measured page until the user moves or resizes Settings."""
        root = self.root
        if not opening and (self.auto_geometry is None or root.geometry() != self.auto_geometry):
            self.auto_geometry = None
            return
        # The desk, cards and columns reflow after Tk gives them their final width.
        root.update_idletasks()
        height = root.winfo_height()
        overflow = self.body.winfo_reqheight() - self.scroll.winfo_height()
        target = min(self.height_limit, height + overflow)
        if target > height:
            y = self.opening_top + (self.height_limit - target) // 3 if opening else min(
                root.winfo_y(), self.opening_top + self.height_limit - target)
            root.geometry(f"{root.winfo_width()}x{target}+{root.winfo_x()}+{y}")
            root.update_idletasks()
        self.auto_geometry = root.geometry()

    def show_page(self, page):
        page_changed = page != self.page
        if page == OFX_PAGE and page_changed and self.fx_snapshot is None:
            self.fx_snapshot = self.fx_history()
        elif page != OFX_PAGE:
            self.fx_snapshot = self.fx_selected = self.fx_group = None
            self.fx_follow = True
            self.fx_help = False
            self.fx_page_number = 0
        keep_position = page == OFX_PAGE and self.page == OFX_PAGE
        position = self.scroll.yview()[0] if keep_position else 0
        self.page = page
        self.chart = None
        self.preset_buttons = {}
        self.row_widgets = {}
        self.home_job = None
        for widget in self.body.winfo_children():
            widget.destroy()
        for widget in self.heading_tools.winfo_children():
            widget.destroy()
        for name, (link, marker) in self.all_nav().items():
            selected = page == name
            link.configure(fg=INK if selected else INK2, font=self.font(10, selected),
                           image=self.icon(PAGE_ICONS.get(name, "plug"), "accent" if selected else "muted"))
        self.title.configure(text=page)
        context = PAGE_CONTEXT.get(page, "")
        if self.ripple and page in ("Grading", "Edit", "Capture One"):
            context = f"{context} · Ripple" if context else "Ripple"
        if context:
            self.context.configure(text=context)
            self.context.pack(side="left", padx=px((12, 0)), pady=px((6, 0)))
        else:
            self.context.pack_forget()
        if page not in (HOME, OFX_PAGE):
            self.heading_button("reset", self.reset_page,
                                "Reset this bank" if page == "Assignments" else "Reset page to defaults")
        if page == HOME:
            self.home_page()
        elif page in self.control:
            self.motion_page("resolve" if page == "Grading" else "capture")
        elif page == "Edit":
            self.edit_page()
        elif page == "Assignments":
            self.assignment_page()
        elif page == OFX_PAGE:
            self.ofx_page()
        else:
            self.displays_page()
        tk.Frame(self.body, bg=GROUND, height=px(APPLY_SPACE)).pack(fill="x")
        if page_changed:
            self.fit_page()
        if keep_position:
            self.root.update_idletasks()
        self.scroll.yview_moveto(position)
        for name, (link, marker) in self.all_nav().items():
            self.motion.tint(link, "bg", RAISED if name == page else RAIL, 140)
            self.motion.tint(marker, "bg", ACCENT if name == page else RAIL, 140)
        if page_changed:
            # Move only the heading. The controls are clickable in their final
            # positions from the very first frame, even during fast navigation.
            def heading(t):
                self.title.configure(fg=blend("#ACBDD3", INK, t))
                self.title.pack_configure(padx=(round(px(4) * (1 - t)), 0))

            self.motion.start(self.title, "page", heading, 160)

    def goto(self, page, control=None, key=None, choice=None):
        if page == "Assignments" and choice == OFX_BANK:
            # Keep the last real Kb bank for the trip back from the plug-in editor.
            if OFX_PAGE in self.all_nav():
                self.show_effect()
                return
            choice = ("Color", "kb", "")
        if page == OFX_PAGE:
            effect, index = choice or (None, None)
            self.show_effect(effect, index)
            if key in self.row_widgets:
                self.flash(self.row_widgets[key])
            return
        if control and page in self.control:
            self.control[page] = control
        if choice:
            self.assignment_choice = choice
        self.show_page(page)
        if key in self.row_widgets:
            self.root.update_idletasks()
            self.flash(self.row_widgets[key])

    def flash(self, frame):
        total = max(1, self.body.winfo_height())
        y = frame.winfo_rooty() - self.body.winfo_rooty()
        if y > self.scroll.winfo_height() - 60:
            self.scroll.yview_moveto(max(0, (y - 80) / total))

        def paint(colour):
            if frame.winfo_exists():
                for widget in (frame, *frame.winfo_children()):
                    try:
                        if widget.cget("bg") in (SURFACE, "#22344B"):
                            widget.configure(bg=colour)
                    except tk.TclError:
                        pass

        paint("#22344B")
        self.root.after(1400, lambda: paint(SURFACE))

    def escape(self, _=None):
        if self.search_window is not None:
            self.close_search()
        else:
            self.close()

    @property
    def ripple(self):
        return "ripple" in self.devices

    def has_element(self, name):
        return not self.ripple or name in self.devices

    def refresh_devices(self):
        devices = self.detect_devices()
        if devices == self.devices:
            return False
        if self.calibration is not None:
            self.dismiss_dialog()
            self.notify("Panels changed. Start calibration again.")
        self.devices = devices
        page = self.page
        if "Displays" in self.nav:
            row = self.nav["Displays"][0].master
            if devices == {"ripple"}:
                row.grid_remove()
                if page == "Displays":
                    page = HOME
            elif not row.winfo_manager():
                row.grid()
        self.update_chips()
        self.show_page(page)
        return True

    def motion_groups(self, app):
        groups = {}
        if self.has_element("kb"):
            groups["Knobs"] = app + "_knobs"
            if app == "resolve" and sys.platform == "win32":
                groups["RGB LGG"] = "resolve_rgb"
        wheel = app + ("_ripple_" if self.ripple else "_")
        groups.update({"Trackballs": wheel + "balls", "Dials" if self.ripple else "Rings": wheel + "rings"})
        if app == "resolve" and self.has_element("mf"):
            groups["Mf Offset"] = "resolve_offset"
        return groups

    def current_control(self, page):
        groups = self.motion_groups("resolve" if page == "Grading" else "capture")
        current = self.control[page]
        if current not in groups:
            current = "Dials" if self.ripple and current == "Rings" else (
                "Rings" if not self.ripple and current == "Dials" else next(iter(groups)))
            self.control[page] = current
        return current

    @property
    def motion_group(self):
        page = "Capture One" if self.page == "Capture One" else "Grading"
        return self.motion_groups("resolve" if page == "Grading" else "capture")[self.current_control(page)]

    # Home ----------------------------------------------------------------------------------------------------

    def curve(self, prefix, values=None):
        try:
            curve = MotionResponse(**{key: (values or {}).get(key, self.parse(prefix + key))
                                      for key in asdict(MotionResponse())})
        except ValueError:
            return None
        rate = [i * 45 for i in range(41)]
        shaped = [(max(0, item - curve.deadzone * 40), item) for item in rate]
        return [base * response_gain(speed, curve) for base, speed in shaped], curve

    def draw_mini(self, canvas, prefix, colour=ACCENT, values=None):
        canvas.delete("all")
        result = self.curve(prefix, values)
        width, height = int(canvas["width"]), int(canvas["height"])
        if canvas.winfo_ismapped():
            width = max(6, canvas.winfo_width())
        if result is None:
            return
        output, _ = result
        maximum = max(1900, max(output) * 1.05)
        canvas.create_line(2, height - 2, width - 2, height - 2 - (height - 4) * 1800 / maximum, fill="#3A475A",
                           dash=(3, 4))
        points = [c for i, value in enumerate(output)
                  for c in (2 + (width - 4) * i / 40, height - 2 - (height - 4) * value / maximum)]
        canvas.create_line(*points, fill=colour, width=2, smooth=True)

    def preset_name(self, prefix):
        result = self.curve(prefix)
        if result is None:
            return None
        current = replace(result[1], inverted=False)
        return next((name for name, preset in PRESETS.items() if preset == current), None)

    def home_page(self):
        panels = self.card()
        strip = tk.Frame(panels, bg=SURFACE)
        strip.pack(fill="x", padx=px(16), pady=px((14, 4)))
        self.desk_strip(strip)
        count = sum(1 for name in (*PANEL_ORDER, "kb2") if name in self.devices)
        foot = tk.Frame(panels, bg=SURFACE)
        foot.pack(fill="x", padx=px(16), pady=px((0, 12)))
        self.text(foot, "↔  Drag to reorder    ·    Click to assign", 9, MUTED, SURFACE).pack(side="left")
        self.tag(foot, f"{count} connected", "ok" if count else "muted").pack(side="right")

        feel = tk.Frame(self.body, bg=GROUND)
        feel.pack(fill="x", pady=px((0, 14)))
        shown = [(name, key) for name, key in self.motion_groups("resolve").items()
                 if name not in ("RGB LGG", "Mf Offset")][:3]
        cards = []
        for index, (name, key) in enumerate(shown):
            feel.columnconfigure(index, weight=1, uniform="feel")
            card = tk.Frame(feel, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
            card.grid(row=0, column=index, sticky="nsew", padx=px((0 if index == 0 else 7, 0 if index == len(shown) - 1 else 7)))
            head = tk.Frame(card, bg=SURFACE)
            head.pack(fill="x", padx=px(14), pady=px((11, 0)))
            self.badge(head, GROUP_ICONS.get(name, "knob")).pack(side="left", padx=px((0, 9)))
            self.text(head, name, 10, INK, SURFACE, bold=True).pack(side="left")
            self.icon_button(head, "chev", lambda n=name: self.goto("Grading", n), f"Tune {name}",
                             bg=SURFACE).pack(side="right")
            preset = self.preset_name(key + ".")
            if preset is None:
                self.tag(head, "Custom", "mod").pack(side="right", padx=px(6))
            mini = tk.Canvas(card, width=px(220), height=px(46), bg=SURFACE, highlightthickness=0)
            mini.pack(fill="x", padx=px(14), pady=px(8))
            mini.bind("<Configure>", lambda _, c=mini, k=key: self.draw_mini(c, k + "."))
            options = [(item, item, None, False) for item in PRESETS]
            presets = self.segmented(card, options, preset,
                                     lambda value, k=key, n=name: self.home_preset(k, n, value), small=True)
            presets.pack(padx=px(12), pady=px((0, 12)), anchor="w")
            cards.append((card, head, mini, presets))

        def arrange(wide):
            for i, (card, head, mini, presets) in enumerate(cards):
                feel.columnconfigure(i, weight=1 if wide or not i else 0, uniform="feel" if wide else "")
                card.grid_configure(row=0 if wide else i, column=i if wide else 0,
                                    padx=px((0 if not wide or i == 0 else 7, 0 if not wide or i == len(cards) - 1 else 7)),
                                    pady=0 if wide else px(3))
                head.pack_configure(side="top" if wide else "left", pady=px((11, 0)) if wide else px(8))
                presets.pack_configure(side="bottom" if wide else "right", before=mini,
                                       pady=px((0, 12)) if wide else px(8))
                mini.configure(height=px(46 if wide else 28))
                mini.pack_configure(side="top" if wide else "left", expand=True)

        on_width(feel, 840, arrange)
        left, right = self.columns(ratio=(5, 4))
        if "Assignments" in self.nav and sys.platform == "win32":
            self.extras_card(left)
        changes = self.changed_settings()
        card = self.card("Changed", left, icon="reset")
        self.tag(card.tools, str(len(changes)), "mod" if changes else "muted").pack(side="left")
        if len(changes) > 7:
            self.button(card.tools, "Less" if self.show_all_changes else "All", self.toggle_changes, kind="ghost").pack(
                side="left", padx=px((6, 0)))
        if not changes:
            empty = self.row(card, None, "All defaults", "", "check")
            empty.badge.configure(image=self.icon("check", "accent"))
        for label, old, new, icon, target in changes if self.show_all_changes else changes[:7]:
            frame = self.row(card, None, label, "", icon)
            frame.badge.configure(image=self.icon(icon, "mod"))
            self.text(frame, old, 9, FAINT, SURFACE, mono=True).grid(row=0, column=3, padx=px((8, 4)))
            tk.Label(frame, image=self.icon("chev"), bg=SURFACE).grid(row=0, column=4)
            self.text(frame, new, 9, MOD, SURFACE, mono=True).grid(row=0, column=5, padx=px((4, 0)), sticky="w")
            frame.columnconfigure(5, minsize=px(120))
            for widget in (frame, *frame.winfo_children()):
                widget.bind("<Button-1>", lambda _, t=target: self.goto(*t))
                widget.configure(cursor="hand2")

        quick = self.card("Quick", right, icon="power")
        if "Assignments" in self.nav:
            self.choice(quick, "tk_layout", small=True, rebuild=True,
                        short={"Nudge default": "Nudge", "Baselight-style": "Baselight"})
            if self.parse("tk_layout") == "standard" and self.has_element("tk"):
                self.choice(quick, "tk_a_action", self.tk_a_options(), small=True,
                            short={"LGG / Offset": "Offset"})
        if self.mf_cursor_offered():
            self.choice(quick, "mf_cursor", small=True, short={"Outside Resolve": "Outside"}, below=True)
            self.choice(quick, "mf_cursor_feel", small=True)
            if self.parse("mf_cursor") in ("on", "scroll"):
                hint = ("Ball moves pointer · Ring scrolls" if self.parse("mf_cursor") == "scroll"
                        else "Ball moves pointer · Ring keeps its job")
                self.text(quick, hint,
                          9, MOD, SURFACE, wrap=310).pack(fill="x", padx=px(14), pady=px((0, 8)))
        if OFX_PAGE in self.all_nav():
            self.check(quick, "ofx_auto")
        if sys.platform == "win32" and self.has_element("kb") and "Grading" in self.nav:
            self.choice(quick, "palette_follow", small=True, short={"HDR page": "HDR", "All palettes": "All"})
            self.check(quick, "palette_open")
        if sys.platform == "win32" and self.has_element("mf") and "Edit" in self.nav:
            self.check(quick, "mf_playback_shortcuts")
        if "Displays" in self.nav and self.devices != {"ripple"}:
            self.check(quick, "screensaver")
        if self.warp_shortcuts:
            assigned = [self.short_slot(group, index) for key, (group, index) in assignment_slots().items()
                        if group.page == "Global" and self.assignments.get(key)]
            self.link_row(quick, "Warp", ", ".join(assigned) or "Set", "warp",
                          lambda: self.goto_panel(next((g.panel for k, (g, _) in assignment_slots().items()
                                                        if g.page == "Global" and self.assignments.get(k)), None),
                                                  page="Global"),
                          "Assign a panel button that hands the controls to Tangent Hub.")
        buttons = self.heading_tools
        self.button(buttons, "Import", self.import_profile, icon="import",
                    tip="Import a profile into the draft. Review it, then Apply.").pack(side="left")
        self.button(buttons, "Export", self.export_profile, icon="export",
                    tip="Save the whole draft, including unapplied edits, as a JSON file.").pack(side="left", padx=px(8))

    # (title, description, (page, panel, bank), action, preferred slot, panel needed)
    EXTRAS = (
        ("Black Offset", "HDR Black Offset on a Kb knob in every Color bank.",
         ("Color", "kb", HDR_GROUP), HDR_BLACK_OFFSET, 4, "kb"),
        ("RGB LGG", "A Bt tool that opens Kb's RGB Lift Gamma Gain page.", ("Color", "bt", "Tools"), RGB_LGG, 11, "bt"),
        ("OFX Knobs", "A Bt tool that puts the node's effect on Kb.", ("Color", "bt", "Tools"), OFX_KNOBS, 10, "bt"),
    )

    def extra_slot(self, bank, action):
        """Where an extra sits now (index or None)."""
        group = groups()[bank]
        return next((index for index in group.slots if group.configured(self.assignments, index) == action), None)

    def extras_card(self, parent):
        """Turn the extras on in one click each, seeing where they land before Apply."""
        card = self.card("Extras", parent, icon="assign")
        for title, description, bank, action, preferred, panel in self.EXTRAS:
            group = groups()[bank]
            current = self.extra_slot(bank, action)
            frame = self.row(card, None, title, description, "assign")
            slot = current if current is not None else preferred
            frame.badge.grid_remove()
            location = self.slot_map(frame, slot, panel, ACCENT if current is not None else MUTED)
            location.grid(row=0, column=0, padx=px((0, 10)))
            location.configure(cursor="hand2", takefocus=True)
            Tip(location, f"{group.slots[slot]} · Open assignment", self)

            def open_slot(_, g=group, i=slot):
                self.assignment_slot[f"{g.page}/{g.panel}/{g.title}"] = i
                self.goto("Assignments", choice=(g.page, g.panel, g.title))

            replaced = group.name(group.configured(self.assignments, slot)) if current is None else None
            where = f"{PANEL_SHORT[panel]} {slot + 1}" + (f" · was {replaced}" if replaced and replaced != "Disabled"
                                                           and replaced != "Unassigned" else "")
            self.text(frame, where, 8, MOD if current is not None else MUTED, SURFACE).grid(row=0, column=3,
                                                                                             padx=px((0, 8)))
            switch = tk.Label(frame, bg=SURFACE, cursor="hand2", takefocus=True,
                              image=self.img("toggle-on" if current is not None else "toggle-off"))
            switch.grid(row=0, column=4, sticky="e")
            for sequence in ("<Button-1>", "<space>", "<Return>"):
                switch.bind(sequence, lambda _, b=bank, a=action, p=preferred: self.toggle_extra(b, a, p))
                location.bind(sequence, open_slot)

    def toggle_extra(self, bank, action, preferred):
        group = groups()[bank]
        assignments = self.assignments.copy()
        current = self.extra_slot(bank, action)
        if current is not None:
            key = group.key(current)
            # Back to what the slot did before (its default), or off if the default was this extra.
            if group.defaults.get(current) == action:
                assignments[key] = OFF
            else:
                assignments.pop(key, None)
        else:
            assignments[group.key(preferred)] = action
        self.set_value("assignments", assignments)

    def toggle_changes(self):
        self.show_all_changes = not self.show_all_changes
        self.show_page(HOME)

    def home_preset(self, key, name, value):
        if value == "Custom":
            self.goto("Grading", name)
            return
        for field, setting in asdict(PRESETS[value]).items():
            if field != "inverted":
                self.set_value(f"{key}.{field}", setting)
        self.show_page(HOME)

    def desk_strip(self, parent):
        """The Element panels left to right as they sit on the desk. Drag one sideways to reorder them
        (this is the Desk order setting); a click without a drag opens its assignments. Ripple is
        a trackball, not part of the OLED desk, so it stays put at the end."""
        gap, pad, caption = px(18), px(4), px(26)
        order = self.parse("desk_order").split(",")
        names = order + ["ripple"]
        images = {name: self.img(f"panel-{name}" + ("" if name in self.devices else "-off")) for name in names}
        height = max(image.height() for image in images.values()) + caption + pad * 2
        width = sum(image.width() for image in images.values()) + gap * (len(names) - 1) + pad * 2
        canvas = tk.Canvas(parent, width=width, height=height, bg=SURFACE, highlightthickness=0)
        canvas.pack(side="left", fill="x", expand=True)
        state = {"drag": None}
        original = images.copy()

        def fit(wide):
            nonlocal height, width, gap
            state["drag"] = None
            gap = px(18 if wide else 10)
            for name, image in original.items():
                images[name] = image if wide else image.zoom(2).subsample(3)
            height = max(image.height() for image in images.values()) + caption + pad * 2
            width = sum(image.width() for image in images.values()) + gap * (len(names) - 1) + pad * 2
            canvas.configure(height=height)
            draw(order_now())

        def slots(sequence):
            x, result = pad, {}
            for name in sequence:
                result[name] = x
                x += images[name].width() + gap
            return result

        def draw(sequence, lifted=None, lifted_x=None):
            canvas.delete("all")
            for name, x in slots(sequence).items():
                if name == lifted:
                    # Where the panel will land: a dashed outline in its slot.
                    canvas.create_rectangle(x, pad, x + images[name].width(), height - caption - pad + px(2),
                                            outline=LINE2, dash=(3, 3))
                    continue
                draw_panel(name, x)
            if lifted is not None:
                draw_panel(lifted, lifted_x, lifted=True)

        def draw_panel(name, x, lifted=False):
            image = images[name]
            on = name in self.devices
            top = pad + (height - caption - pad * 2 - image.height())
            if lifted:
                canvas.create_rectangle(x - px(6), top - px(6), x + image.width() + px(6), height - 1,
                                        fill=SURFACE, outline="", tags=(name,))
                canvas.create_rectangle(x - px(3), top - px(3), x + image.width() + px(3), top + image.height() + px(3),
                                        outline=ACCENT, width=2, tags=(name,))
            canvas.create_image(x, top, image=image, anchor="nw", tags=(name,))
            label = PANEL_SHORT[name] if image is not original[name] else PANELS[name].replace("Tangent ", "")
            centre = x + image.width() / 2
            if on:
                canvas.create_image(centre - px(len(label) * 3.6 + 8), height - caption / 2 - px(2), image=self.img("dot-ok"),
                                    tags=(name,))
            canvas.create_text(centre, height - caption / 2 - px(2), text=label, fill=INK if on else FAINT,
                               font=self.font(9, True), tags=(name,))

        def hit(event):
            for name, x in slots(order_now()).items():
                if x <= event.x <= x + images[name].width():
                    return name
            return None

        def order_now():
            return self.parse("desk_order").split(",") + ["ripple"]

        def press(event):
            name = hit(event)
            if name is not None:
                state["drag"] = (name, event.x, slots(order_now())[name], False)

        def motion(event):
            if state["drag"] is None:
                return
            name, start, origin, moved = state["drag"]
            if name == "ripple":
                return
            if not moved and abs(event.x - start) < px(6):
                return
            state["drag"] = (name, start, origin, True)
            canvas.configure(cursor="fleur")
            free_x = origin + event.x - start
            x = max(pad, min(width - pad - images[name].width(), free_x))
            rest = [item for item in order_now()[:-1] if item != name]
            centre = free_x + images[name].width() / 2
            index = sum(1 for item, slot in slots(rest).items() if slot + images[item].width() / 2 < centre)
            draw(rest[:index] + [name] + rest[index:] + ["ripple"], lifted=name, lifted_x=x)
            state["preview"] = rest[:index] + [name] + rest[index:]

        def release(event):
            if state["drag"] is None:
                return
            name, _, _, moved = state["drag"]
            state["drag"] = None
            canvas.configure(cursor="hand2")
            if not moved:
                self.goto_panel(name)
                return
            sequence = state.pop("preview", None)
            if sequence and ",".join(sequence) != self.parse("desk_order"):
                self.set_value("desk_order", ",".join(sequence))
            draw(order_now())

        canvas.configure(cursor="hand2")
        canvas.bind("<ButtonPress-1>", press)
        canvas.bind("<B1-Motion>", motion)
        canvas.bind("<ButtonRelease-1>", release)
        on_width(parent, width / SCALE, fit)
        token = self.variables["desk_order"].trace_add("write", lambda *_: canvas.winfo_exists() and draw(order_now()))
        canvas.bind("<Destroy>", lambda _: self.variables["desk_order"].trace_remove("write", token))
        draw(names)
        Tip(canvas, "Drag a panel left or right to match your desk · click one to assign its buttons", self)
        return canvas

    def goto_panel(self, panel, page=None):
        if panel is None:
            panel = next((name for name in ("bt", "mf", "kb", "tk", "ripple") if name in self.devices), "bt")
        current = self.assignment_choice[0] if self.assignment_choice else "Color"
        page = page or (current if current != "Global" else "Color")
        banks = [title for (context, hardware, title) in groups() if (context, hardware) == (page, panel)]
        if not banks:
            page = "Color"
            banks = [title for (context, hardware, title) in groups() if (context, hardware) == (page, panel)]
        self.goto("Assignments", choice=(page, panel, banks[0] if banks else ""))

    def display_value(self, key, value):
        if type(value) is bool:
            return "On" if value else "Off"
        if key in SETTING_CHOICES:
            return SETTING_CHOICES[key].get(value, str(value))
        return f"{value:g}" if isinstance(value, float) else str(value)

    def changed_settings(self):
        rows = []
        for key, variable in self.variables.items():
            try:
                value = self.parse(key)
            except ValueError:
                continue
            if value == self.defaults[key]:
                continue
            group, _, name = key.partition(".")
            label, _, icon, _ = field_meta(key)
            if name:
                page, control = GROUP_PLACES[group]
                if group.startswith("capture"):
                    label = f"C1 {control} · {label}"
                elif control:
                    label = f"{'Ripple ' if '_ripple_' in group else ''}{control} · {label}"
                else:
                    label = {"jog": "Jog", "navigation": "Tk nav", "ripple_navigation": "Ripple nav"}[group] + f" · {label}"
                target = (page, control, key)
            else:
                page = FIELD_PAGES.get(key, "Edit" if key in ("navigation_spacing", "ripple_navigation_spacing",
                                                               "reframe_speed", "ripple_reframe_speed",
                                                               "legacy_clip_at_playhead", "mf_playback_shortcuts")
                                       else "Displays")
                control = "Mf Offset" if key in ("offset_speed", "mf_color_offset", "offset_ball_speed") else None
                if page not in self.nav and page != HOME:
                    page = HOME
                target = (page, control, key)
            rows.append((label, self.display_value(key, self.defaults[key]), self.display_value(key, value), icon, target))
        slots = assignment_slots()
        for key, action in sorted(self.assignments.items()):
            if OFX_PAGE in self.all_nav() and (button := fx_button(key)):
                effect, index = button
                label = action.partition("|")[2].rsplit("/", 1)[-1]
                reserved = fx_reserved(self.assignments, index)
                rows.append((f"{effect[:20]} · Bt {index + 1}", "Tools",
                             f"{reserved} wins" if reserved else label[:18], "fx",
                             (OFX_PAGE, None, None, (effect, action))))
                continue
            if OFX_PAGE in self.all_nav() and (tuning := fx_tuning(key)):
                effect, row = tuning
                slider = row.startswith("slider|")
                name = row.partition("|")[2].rsplit("/", 1)[-1]
                rows.append((f"{effect[:16]} · {name[:18]}", "1×" if slider else f"{OPTION_STEPS} steps",
                             f"{action}×" if slider else f"{action} steps", "knob",
                             (OFX_PAGE, None, None, tuning)))
                continue
            if OFX_PAGE in self.all_nav() and (pin := fx_slot(key)):
                effect, index = pin
                rows.append((f"{effect[:20]} · Kb {index + 1}", "Auto", action.rsplit("/", 1)[-1].split("|")[-1][:16], "fx",
                             (OFX_PAGE, None, None, pin)))
                continue
            if key not in slots:
                continue
            group, index = slots[key]
            old = group.name(group.defaults.get(index, DEFAULT) or DEFAULT)
            if group.page == "Global":
                old = "Normal"
            label = f"{group.page if group.page != 'Global' else 'Warp'} · {self.short_slot(group, index)}"
            if group.page not in ("Global",):
                label = f"{self.short_slot(group, index)} · {group.title}"
            binding = custom_key(action)
            changed = f"{binding[2]} · {chord(*binding[:2])}" if binding else group.name(action)
            rows.append((label, old, changed, "assign",
                         ("Assignments", None, None, (group.page, group.panel, group.title))))
        return rows

    def short_slot(self, group, index):
        name = group.slots[index]
        number = name.split(" · ")[0].split(" ")[-1]
        if number.isdigit():
            return f"{PANEL_SHORT[group.panel]} {number}"
        return f"{PANEL_SHORT[group.panel]} {name}"

    # Grading and Capture One ---------------------------------------------------------------------------------

    def group_modified(self, prefix):
        return any(self.safe(prefix + field) != self.defaults[prefix + field] for field in asdict(MotionResponse()))

    def safe(self, key):
        try:
            return self.parse(key)
        except ValueError:
            return None

    def motion_page(self, app):
        page = self.page
        if app == "capture":
            connection = self.card()
            frame = self.choice(connection, "capture_mode", tuple(CAPTURE_MODES.values()), small=True)
            self.tag(frame, "Restart to switch", "muted").grid(row=0, column=2, padx=px((0, 10)))
        groups = self.motion_groups(app)
        current = self.current_control(page)
        selector = tk.Frame(self.body, bg=GROUND)
        selector.pack(fill="x", pady=px((0, 14)))

        def select(name):
            if name != self.control[page]:
                self.control[page] = name
                self.show_page(page)

        options = [(name, name, GROUP_ICONS.get(name, "knob"), self.group_modified(key + "."))
                   for name, key in groups.items()]
        self.segmented(selector, options, current, select).pack(side="left")

        left, right = self.columns(ratio=(11, 10))
        preview = self.card(current, left, icon=GROUP_ICONS.get(current, "knob"), stretch=True)
        legend = card_legend = preview.tools
        for colour, label, dash in ((ACCENT, "Draft", None), (MOD, "Applied", (4, 3)), ("#6A7A90", "Linear", (2, 3))):
            mark = tk.Canvas(legend, width=px(16), height=px(8), bg=SURFACE, highlightthickness=0)
            mark.create_line(0, px(4), px(16), px(4), fill=colour, width=2, dash=dash)
            mark.pack(side="left", padx=px((8, 3)))
            self.text(card_legend, label, 8, MUTED, SURFACE).pack(side="left")
        self.chart = tk.Canvas(preview, bg=PLOT, height=px(190), highlightthickness=1, highlightbackground=LINE)
        self.chart.pack(fill="both", expand=True, padx=px(14), pady=px((6, 10)))
        self.chart.bind("<Configure>", lambda _: self.schedule_chart())
        tiles = tk.Frame(preview, bg=SURFACE)
        tiles.pack(fill="x", padx=px(14), pady=px((0, 14)))
        for index, name in enumerate((*PRESETS, "Custom")):
            tiles.columnconfigure(index, weight=1, uniform="presets")
            tile = tk.Frame(tiles, bg=GROUND, highlightthickness=1, highlightbackground=LINE, cursor="hand2",
                            padx=px(8), pady=px(7))
            tile.grid(row=0, column=index, sticky="ew", padx=px((0 if index == 0 else 4, 0)))
            mini = tk.Canvas(tile, width=px(80), height=px(24), bg=GROUND, highlightthickness=0)
            mini.pack(fill="x")
            label = self.text(tile, name, 9, MUTED, GROUND, bold=True)
            label.pack(anchor="w", pady=px((5, 0)))
            tile.parts = mini, label
            tile.preset = PRESETS.get(name)
            if name in PRESETS:
                for widget in (tile, mini, label):
                    widget.bind("<Button-1>", lambda _, response=PRESETS[name]: self.use_preset(response))
            self.preset_buttons[name] = tile

        motion = self.card("Motion", right, stretch=True)
        if app == "resolve":
            self.calibration_button(motion, self.motion_group)
        prefix = self.motion_group + "."
        for field in ("sensitivity", "acceleration", "rolloff", "deadzone"):
            self.number(motion, prefix + field)
        self.check(motion, prefix + "inverted")

        extras = []
        if self.motion_group == "resolve_offset":
            if self.parse("mf_cursor") in ("on", "scroll"):
                self.text(motion, "RGB Offset needs Home → Mf cursor → Outside or Off.",
                          9, MOD, SURFACE, wrap=340).pack(anchor="w", padx=px(14), pady=px(8))
            extras += [("offset_speed", self.number), ("mf_color_offset", self.check), ("offset_ball_speed", self.number)]
        if app == "resolve" and self.ripple:
            extras.append(("ripple_fine", self.number))
        if app == "resolve" and self.has_element("kb"):
            extras += [("resolve_fine", self.number), ("wipe_speed", self.number)]
        elif app == "capture" and self.has_element("kb"):
            extras.append(("capture_fine", self.number))
        if extras:
            band = tk.Frame(self.body, bg=GROUND)
            band.pack(fill="x")
            per_row = 2
            for index, (key, build) in enumerate(extras):
                if index % per_row == 0:
                    line = tk.Frame(band, bg=GROUND)
                    line.pack(fill="x")
                    holders = []
                holder = self.card(None, line, side="left")
                build(holder, key)

    # Edit ----------------------------------------------------------------------------------------------------

    def edit_page(self):
        left, right = self.columns()
        if self.ripple or self.has_element("mf"):
            card = self.card("Timeline jog" if self.ripple else "Mf jog", left, icon="ring")
            self.jog_curve(card, "jog")
            self.number(card, "jog.fast_seconds", description="Seconds per count while holding A. Ripple jogs with "
                        "the left ball." if self.ripple else None)
            self.number(card, "jog.fast_max_seconds")
            self.number(card, "jog.max_frames")
        group = "ripple_navigation" if self.ripple else "navigation"
        navigation = self.card("Ripple navigation" if self.ripple else "Tk navigation", right, icon="jump")
        self.jog_curve(navigation, group)
        self.number(navigation, group + "_spacing")
        playback = self.card("Playback and clips", right if (self.ripple or self.has_element("mf")) else left,
                             icon="play")
        if sys.platform == "win32" and self.has_element("mf"):
            self.check(playback, "mf_playback_shortcuts")
        if self.has_element("kb") or self.has_element("tk"):
            self.number(playback, "reframe_speed", title="Reframe · Element")
        if self.ripple:
            self.number(playback, "ripple_reframe_speed", title="Reframe · Ripple")
        if self.has_element("kb") or self.has_element("mf") or self.has_element("tk") or self.ripple:
            self.check(playback, "legacy_clip_at_playhead")

    def jog_curve(self, card, group):
        self.calibration_button(card, group)
        for field in ("nudge_counts", "sweep_counts", "acceleration", "rolloff"):
            self.number(card, f"{group}.{field}")
        self.check(card, group + ".inverted")

    # Displays ------------------------------------------------------------------------------------------------

    def display_preview(self):
        """A simulated four-panel desk. Reuse the live placement rules without reading the host."""
        card = self.card("Desk preview", icon="disp")
        controls = ("Lift", "Gain", "Contrast")
        desk = tk.Frame(card, bg=SURFACE)
        desk.pack(fill="x", padx=px(14), pady=px((6, 12)))
        for i in range(4):
            desk.columnconfigure(i, weight=1, uniform="panels")
        tiles = [tk.Canvas(desk, bg=GROUND, highlightthickness=0, width=px(110), height=px(62))
                 for _ in range(4)]
        for i, tile in enumerate(tiles):
            tile.grid(row=0, column=i, sticky="ew", padx=px((5 if i else 0, 0)))

        def draw(*_):
            if not desk.winfo_exists():
                return
            control = self.sample_control.lower()
            source = "kb" if control == "contrast" else "tk"
            sample = ({"contrast": 1.24} if source == "kb" else
                      {f"{control}_{c}": v + int(control == "gain") for c, v in zip("rgb", (.12, .04, -.03))})
            order = self.parse("desk_order")
            values = not self.labels_only() and bool(self.safe("feedback_hold"))
            pictures = {}
            if values and self.parse("panel_focus") and self.parse("display_style") != "classic":
                # Other pages may have a half-typed number. Only read the display choices.
                options = ReadoutOptions.from_preferences(Preferences(**{
                    key: self.parse(key) for key in (*READOUT_SCENES, *READOUT_EXTRAS, *READOUT_CHOICES)}))
                pictures = {panel: picture for (panel, _), picture in
                            spread(desk_route(order), source, tuple(sample), sample, options).items()}
            for tile, panel in zip(tiles, order.split(",")):
                tile.delete("all")
                width = max(110, tile.winfo_width() / SCALE)
                active = panel == source
                tile.configure(bg=ACCENT_SOFT if active else GROUND)
                tile.create_text(12, 16, text=PANEL_SHORT[panel], font=self.font(9, True),
                                 fill=ACCENT if active else MUTED, anchor="w", tags="panel")
                picture = pictures.get(panel)
                if picture is None:
                    label = self.sample_control if active else "Labels"
                    if active and values:
                        label += "  1.240" if source == "kb" else "  RGB"
                    tile.create_text(12, 40, text=label, font=self.font(10, active),
                                     fill=INK if active else FAINT, anchor="w", tags="source" if active else "labels")
                else:
                    self.draw_readout(tile, picture, width)
                scale_canvas(tile)

        def choose(control):
            self.sample_control = control
            for widget in card.tools.winfo_children():
                widget.destroy()
            self.segmented(card.tools, [(c, c, None, False) for c in controls], control, choose, small=True).pack()
            draw()

        choose(self.sample_control)
        for tile in tiles:
            Tip(tile, "Sample desk in your panel order. No changes are sent to Resolve.", self)
        tiles[0].bind("<Configure>", draw)
        keys = ("desk_order", "labels_only", "feedback_hold", "panel_focus", "display_style",
                *READOUT_SCENES, *READOUT_EXTRAS, *READOUT_CHOICES)
        tokens = [(key, self.variables[key].trace_add("write", draw)) for key in keys]
        desk.bind("<Destroy>", lambda _: [self.variables[k].trace_remove("write", t) for k, t in tokens])
        self.preview_tiles = tiles

    def draw_readout(self, tile, picture, width):
        # Grid controls supply a title. Kb renders the same title as plain text in its first row.
        lines, _ = picture.text_lines() if isinstance(picture, GridPicture) else picture
        title = lines[0].strip().decode("ascii", "ignore").lower()
        curve = not isinstance(picture, GridPicture) and any((v & 127) in CURVE_MARKS for v in lines[-1])
        if curve:
            for y, line in enumerate(lines):
                for x, value in enumerate(line):
                    sub = CURVE_MARKS.find(bytes([value & 127]))
                    if sub >= 0:
                        a = 12 + x * (width - 24) / len(line)
                        b = 29 + (y * 4 + sub) * 1.25
                        tile.create_line(a, b, a + (width - 24) / len(line), b, fill=ACCENT, width=px(2))
            label = "Curve"
        elif title.endswith("rgb") or title == "contrast":
            label = "Values"
            numbers = (lines[1][22:].strip().decode("ascii") if title == "contrast"
                       else " ".join(line[2:7].decode("ascii") for line in lines[1:4]))
            tile.create_text(12, 40, text=numbers, fill=ACCENT, font=self.font(8, mono=True), anchor="w")
        else:
            label = "Balance"
            for i, line in enumerate(lines[1:4]):
                for j, char in enumerate(line[11:]):
                    if char == 0xA0:
                        x = 12 + j * (width - 24) / 21
                        tile.create_rectangle(x, 28 + i * 9, x + (width - 24) / 21, 33 + i * 9,
                                              fill=ACCENT, outline="")
            tile.create_line(width / 2, 26, width / 2, 54, fill=MUTED)
        tile.create_text(width - 12, 16, text=label, anchor="e", fill=INK2, font=self.font(8), tags="picture")

    def displays_page(self):
        self.display_preview()
        left, right = self.columns()
        idle = self.card("Idle", left, icon="moon")
        self.check(idle, "screensaver")
        timeline = tk.Canvas(idle, height=px(44), bg=SURFACE, highlightthickness=0)
        timeline.pack(fill="x", padx=px(14), pady=px((2, 4)))

        def draw_timeline(*_):
            if not timeline.winfo_exists():
                return
            timeline.delete("all")
            width = max(200, timeline.winfo_width() / SCALE)  # drawn at 100%, then scaled
            start, blank = self.safe("idle_minutes") or 2, self.safe("standby_minutes")
            blank = 15 if blank is None else blank
            enabled = self.variables["screensaver"].get()
            span = max(start, blank) * (1.08 if blank else 1.6)
            left_x, right_x = 4, width - 4
            to_x = lambda minutes: left_x + (right_x - left_x) * minutes / span
            timeline.create_rectangle(left_x, 12, right_x, 18, fill="#1F2A38", outline="")
            timeline.create_rectangle(left_x, 12, to_x(start) if enabled else right_x, 18, fill="#3A4A60", outline="")
            if enabled and (not blank or blank > start):
                end = to_x(blank) if blank else right_x
                timeline.create_rectangle(to_x(start), 12, end, 18, fill=ACCENT, outline="")
            if enabled:
                # The idle engine clamps an early blank time to the start, skipping the animation.
                for minutes in {start, max(start, blank)}:
                    x = to_x(minutes)
                    timeline.create_rectangle(x - 1, 6, x + 1, 24, fill=INK, outline="")
            first = ("Labels" if not enabled or (blank and blank <= start) else f"▶  {start:g} min")
            last = (f"Blank  {max(start, blank):g} min" if blank else "Loop  ∞") if enabled else "Off"
            timeline.create_text(left_x, 34, text=first, fill=MUTED, font=self.font(8), anchor="w")
            timeline.create_text(right_x, 34, text=last, fill=MUTED, font=self.font(8), anchor="e")
            scale_canvas(timeline)

        timeline.bind("<Configure>", draw_timeline)
        tokens = [(name, self.variables[name].trace_add("write", draw_timeline))
                  for name in ("idle_minutes", "standby_minutes", "screensaver")]
        timeline.bind("<Destroy>", lambda _: [self.variables[n].trace_remove("write", t) for n, t in tokens])
        tk.Frame(idle, bg=LINE, height=1).pack(fill="x")
        idle.first_row = True
        self.number(idle, "idle_minutes")
        self.number(idle, "standby_minutes")
        self.check(idle, "startup_animation")
        feedback = self.card("Feedback", left, icon="eye")
        self.check(feedback, "labels_only", rebuild=True)
        if not self.labels_only():
            self.number(feedback, "feedback_hold")
            self.check(feedback, "panel_focus")
        self.desk_order(feedback)
        if not self.labels_only():
            readouts = self.card("Nearby readouts", left, icon="gauge")
            self.flags(readouts, "Show for", "Which controls borrow the panels beside them.", "eye",
                       READOUT_SCENES[:3])
            self.flags(readouts, "", "Which controls borrow the panels beside them.", "eye", READOUT_SCENES[3:])
            self.flags(readouts, "Draw", "Extras drawn around the numbers.", "grade", READOUT_EXTRAS[:2])
            self.flags(readouts, "", "Extras drawn around the numbers.", "grade", READOUT_EXTRAS[2:])
            for key in self.readout_choices():
                self.choice(readouts, key, small=True, rebuild=key == "readout_layout")
        look = self.card("Look", left, icon="disp")
        self.choice(look, "display_style", small=True, rebuild=True)
        self.check(look, "theatre_mode")
        sample = self.text(look.tools, "  Pivot  ", 9, INK, GROUND, mono=True)
        sample.pack(side="right")
        theatre = self.variables["theatre_mode"]

        def show_label(*_):
            foreground, background = (INK, "#000000") if theatre.get() else ("#000000", INK)
            sample.configure(fg=foreground, bg=background)

        show_label()
        token = theatre.trace_add("write", show_label)
        sample.bind("<Destroy>", lambda _: theatre.trace_remove("write", token))

        pattern = self.card(self.variables["screensaver_pattern"].get(), right, icon="pattern")
        if self.parse("screensaver_pattern") != self.defaults["screensaver_pattern"]:
            self.tag(pattern.tools, "Changed", "mod").pack(side="right")
        self.row_widgets["screensaver_pattern"] = pattern
        grid = tk.Frame(pattern, bg=SURFACE)
        grid.pack(fill="x", padx=px(14), pady=px((6, 10)))
        current = self.parse("screensaver_pattern")
        classic = self.parse("display_style") == "classic"
        for index, (key, title) in enumerate(SETTING_CHOICES["screensaver_pattern"].items()):
            grid.columnconfigure(index % 3, weight=1, uniform="patterns")
            on = key == current
            swapped = classic and SCREENSAVER_PATTERNS[key].glyphs is not None
            tile = tk.Frame(grid, bg=ACCENT_SOFT if on else GROUND, highlightthickness=1,
                            highlightbackground=ACCENT if on else LINE, padx=px(7), pady=px(4), cursor="hand2")
            tile.grid(row=index // 3, column=index % 3, sticky="ew", padx=px(4), pady=px(2))
            picture = tk.Label(tile, image=self.img(f"pattern-{key}") if f"pattern-{key}" in IMAGES else "",
                               bg=tile["bg"])
            picture.pack()
            label = self.text(tile, title, 9, ACCENT if on else MUTED if swapped else INK2, tile["bg"], bold=True)
            label.pack(anchor="w", pady=px((3, 0)))
            if swapped:
                Tip(tile, "Classic Nudge plays Split Pulse in place of this pattern.", self)
            for widget in (tile, picture, label):
                widget.bind("<Button-1>", lambda _, name=key: (self.set_value("screensaver_pattern", name),
                                                                self.show_page("Displays")))
        pattern.first_row = True
        tk.Frame(pattern, bg=LINE, height=1).pack(fill="x")
        self.number(pattern, "animation_speed")
        self.number(pattern, "animation_gap")
        self.check(pattern, "screensaver_signature")
        self.brand_card(right)

    BRAND_FIELDS = ("brand_text", "brand_tagline", *BRAND_CHOICES, *SCREEN_FIELDS)
    BRAND_SHORT = {"Across the desk": "Desk", "Every screen": "Every", "After NUDGE": "After",
                   "Instead of NUDGE": "Instead", "Screensavers": "Savers", "Junk fill": "Junk",
                   "On static": "Static", "Inverted": "Invert"}

    def brand_card(self, parent):
        """Your name on the panels: what it says, how it looks, and a Test button that shows it on them now."""
        card = self.card("Signature", parent, icon="disp")
        self.preview_status = self.tag(card.tools, "", "accent")
        test = self.button(card.tools, "Test", self.test_brand, icon="play", kind="primary",
                           tip="Show it on the panels now. Keep typing to see each change.")
        test.pack(side="right")
        self.choice(card, "brand_spread", small=True, short=self.BRAND_SHORT)
        redraw = self.signature_desk(card)
        for key in BRAND_CHOICES:
            if key != "brand_spread":
                self.choice(card, key, small=True, short=self.BRAND_SHORT, below=key == "brand_style")

        def changed(*_):
            redraw()
            self.brand_changed()

        tokens = [(key, self.variables[key].trace_add("write", changed)) for key in (*self.BRAND_FIELDS, "desk_order")]

        def detach(_):
            self.cancel_brand_update()
            for key, token in tokens:
                self.variables[key].trace_remove("write", token)

        card.bind("<Destroy>", detach)
        return card

    def signature_desk(self, card):
        """One tile for each physical display, in the draft desk order."""
        strip = tk.Frame(card, bg=SURFACE)
        strip.pack(fill="x", padx=px(12), pady=px((2, 5)))
        fields = tk.Frame(card, bg=SURFACE)
        fields.pack(fill="x")
        editors, tiles = {}, {}
        for screen, key in [(None, "brand_text"), *SCREEN_KEYS.items()]:
            editor = editors[screen] = tk.Frame(fields, bg=SURFACE)
            editor.first_row = True
            self.text_row(editor, key)
            self.text_row(editor, key + "_tagline" if screen else "brand_tagline")

        def choose(screen):
            if self.parse("brand_spread") == "custom":
                self.brand_screen = screen
                redraw()
                self.row_widgets[SCREEN_KEYS[screen]].entry.focus_set()

        for index, screen in enumerate(SCREEN_KEYS):
            strip.columnconfigure(index, weight=1, uniform="signature")
            tile = tiles[screen] = tk.Canvas(strip, width=px(64), height=px(56), bg=GROUND,
                                            highlightthickness=1, highlightcolor=ACCENT)
            for event in ("<Button-1>", "<Return>", "<space>"):
                tile.bind(event, lambda _, s=screen: choose(s))

        def redraw(*_):
            order = desk_route(self.parse("desk_order"))
            options = BrandOptions.from_preferences(self.brand_options())
            custom = options.spread == "custom"
            if self.brand_screen is None:
                self.brand_screen = order[0]
            active = self.brand_screen if custom else None
            for screen, editor in editors.items():
                if screen == active:
                    if not editor.winfo_manager():
                        editor.pack(fill="x")
                elif editor.winfo_manager():
                    editor.pack_forget()
            settled = brand_layout(order, options)
            for index, screen in enumerate(order):
                tile = tiles[screen]
                tile.grid(row=0, column=index, sticky="ew", padx=px(2))
                selected = screen == active
                tile.configure(highlightbackground=ACCENT if selected else LINE, takefocus=custom,
                               bg=ACCENT_SOFT if selected else GROUND, cursor="hand2" if custom else "")
                tile.delete("all")
                mid = tile.winfo_width() / 2
                tile.create_text(mid, px(12), text=SCREEN_LABELS[screen], font=self.font(8, True),
                                 fill=ACCENT if selected else MUTED)
                lines = settled[screen]
                if not any(any(line) for line in lines):
                    tile.create_text(mid, px(37), text="+" if custom else "—", fill=FAINT, font=self.font(10))
                for y, line in enumerate(lines):
                    if LIT in line:
                        for x, code in enumerate(line):
                            if code == LIT:
                                tile.create_rectangle(mid + px(2*x - 32), px(27 + y*4),
                                                      mid + px(2*x - 30), px(31 + y*4), fill=ACCENT, outline="")
                    elif any(line):
                        text = "".join(chr(c or 32) for c in line).strip()
                        tile.create_text(mid, px(37 + (y-2)*13), text=text if len(text) <= 10 else text[:9] + "…",
                                         font=self.font(8, mono=True), fill=ACCENT)

        strip.bind("<Configure>", redraw)
        redraw()
        return redraw

    def text_row(self, card, key):
        frame = self.row(card, key)
        variable = self.variables[key]
        entry = tk.Entry(frame, textvariable=variable, width=24, bg=GROUND, fg=INK, insertbackground=INK,
                         relief="flat", font=self.font(9, mono=True), highlightthickness=1, highlightbackground=LINE,
                         highlightcolor=ACCENT, bd=0)
        entry.grid(row=0, column=3, sticky="e", ipady=px(4), ipadx=px(4))
        frame.entry = entry
        limit = TEXT_SETTINGS[key]

        def refresh(*_):
            if frame.winfo_exists():
                if len(variable.get()) > limit:
                    variable.set(variable.get()[:limit])
                self.mark_row(frame, key)

        token = variable.trace_add("write", refresh)
        entry.bind("<Destroy>", lambda _: variable.trace_remove("write", token))
        refresh()
        return frame

    def brand_options(self):
        """The name settings as drafted (unsaved), for the panels' preview."""
        return {key: self.parse(key) for key in (*self.BRAND_FIELDS, "desk_order")}

    def cancel_brand_update(self):
        if self.preview_job is not None:
            self.root.after_cancel(self.preview_job)
            self.preview_job = None

    def test_brand(self, replay=True):
        self.cancel_brand_update()
        if self.preview is None:
            return
        options = self.brand_options()
        if not BrandOptions.from_preferences(options).has_content:
            if replay:
                self.notify("Type on a screen first." if options["brand_spread"] == "custom" else "Type your name first.")
            return
        self.preview(options, replay)
        self.preview_until = monotonic() + PREVIEW_SECONDS - 0.3

    def brand_changed(self, *_):
        # One pending draft per burst. Read the fields after their write traces
        # finish, so typing and fast preset changes only render the final choice.
        if self.preview is not None and not self.closed and monotonic() < self.preview_until:
            self.cancel_brand_update()
            self.preview_job = self.root.after(80, self.test_brand, False)

    # Assignments ---------------------------------------------------------------------------------------------

    def assignment_pages(self):
        pages = ["Color", "Edit"]
        if "Capture One" in self.nav:
            pages.append("Capture One")
        if self.warp_shortcuts:
            pages.append("Global")
        return pages

    def assignment_page(self):
        choices = groups()
        if sys.platform != "win32":
            choices = {k: g for k, g in choices.items() if k[1:] != ("mf", MF_DOTS)}
        if OFX_PAGE not in self.all_nav():
            choices = {bank: group for bank, group in choices.items() if bank != OFX_BANK}
        pages = self.assignment_pages()
        if self.assignment_choice is None:
            panel = next((name for name in ("ripple", "kb", "tk", "mf", "bt") if name in self.devices), "bt")
            self.assignment_choice = "Color", panel, ""
        page, panel, group = self.assignment_choice
        if page not in pages:
            page = "Color"
        banks = [title for context, hardware, title in choices if (context, hardware) == (page, panel)]
        if not banks:
            panel = next(hardware for context, hardware, _ in choices if context == page)
            banks = [title for context, hardware, title in choices if (context, hardware) == (page, panel)]
        if group not in banks:
            group = banks[0]
        self.assignment_choice = page, panel, group

        bar = tk.Frame(self.body, bg=GROUND)
        bar.pack(fill="x", pady=px((0, 12)))

        def choose(field, value):
            updated = list(self.assignment_choice)
            updated[field] = value
            if field < 2:
                updated[2] = ""
            self.goto("Assignments", choice=tuple(updated))

        contexts = self.segmented(bar, [(name, ASSIGN_PAGES[name][1], ASSIGN_PAGES[name][0], False) for name in pages],
                                  page, lambda value: choose(0, value))
        contexts.grid(row=0, column=0, sticky="w")
        bar.columnconfigure(2, weight=1)
        panels = [hardware for hardware in PANELS if (page, hardware) in {(c, h) for c, h, _ in choices}]
        box = self.segmented(bar, [(hardware, PANEL_SHORT[hardware], None, False) for hardware in panels], panel,
                             lambda value: choose(1, value))
        box.grid(row=0, column=1, sticky="w", padx=px(12))
        on_width(bar, 855, lambda wide: box.grid_configure(row=0 if wide else 1, column=1 if wide else 0,
                                                         columnspan=1 if wide else 2, padx=px(12) if wide else 0,
                                                         pady=0 if wide else px((6, 0))))
        for cell, hardware in zip([w for w in box.winfo_children() if isinstance(w, tk.Label) and w.cget("text")],
                                  panels):
            cell.configure(image=self.img("dot-ok" if hardware in self.devices else "dot-off"), compound="left",
                           text=" " + PANEL_SHORT[hardware])
        self.button(bar, "Reset all", self.reset_all_assignments, kind="ghost", icon="reset", bg=GROUND,
                    tip="Restore every panel and bank and the Tk layout").grid(row=0, column=2, sticky="e")
        self.assignment_editor(choices[self.assignment_choice], banks,
                               lambda bank: choose(2, bank))

    def assignment_editor(self, group, banks, choose_bank):
        band = tk.Frame(self.body, bg=GROUND)
        band.pack(fill="both", expand=True)
        drawing = self.card(PANELS[group.panel], band, icon="panel", side="left")
        connected = group.panel in self.devices
        self.tag(drawing.tools, "Connected" if connected else "Offline", "ok" if connected else "muted").pack(
            side="right", padx=px((8, 0)))
        if len(banks) > 1:
            chips = tk.Frame(drawing, bg=SURFACE)
            chips.pack(fill="x", padx=px(14), pady=px((4, 0)))
            for bank in banks:
                on = bank == group.title
                chip = tk.Label(chips, text=bank, bg=ACCENT_SOFT if on else RAISED, fg=ACCENT if on else INK2,
                                font=self.font(9, on), padx=px(9), pady=px(3), cursor="hand2",
                                highlightthickness=1, highlightbackground=ACCENT if on else LINE2)
                chip.pack(side="left", padx=px((0, 5)), pady=px(2))
                chip.bind("<Button-1>", lambda _, b=bank: choose_bank(b))
        if group.panel == "tk" and group.page in ("Color", "Edit"):
            layout = tk.Frame(drawing, bg=SURFACE)
            layout.pack(fill="x", padx=px(14), pady=px((8, 0)))
            holder = tk.Frame(layout, bg=SURFACE)
            holder.pack(side="left")
            holder.first_row = True
            self.layout_switch(holder)
            if group.page == "Color" and self.parse("tk_layout") == "standard":
                second = tk.Frame(drawing, bg=SURFACE)
                second.pack(fill="x", padx=px(14), pady=px((8, 0)))
                self.tk_a_switch(second)
        notes = []
        if group.page == "OFX":
            if group.page_count > 1:
                self.fx_pager(drawing.tools, group)
            if not group.page_count:
                notes.append("Saved settings only. Read this effect in Resolve to see the layout.")
        if group.title == HDR_GROUP:
            notes.append("All Color banks · Keep HDR Wheels visible" +
                         (" · Needs Remote Panel and desktop accessibility" if sys.platform.startswith("linux") else ""))
        if group.page == "Color" and group.title == RGB_GROUP:
            notes.append("Windows · Knobs 10–12 start empty · RGB, Primaries or Black Offset")
        if group.panel == "mf" and group.title == MF_DOTS:
            notes.append("Hold to drag or hold a key · Default follows Mf cursor")
        if group.panel == "tk" and self.parse("tk_layout") == "baselight":
            scope = {"Edit": "middle and right controls on Edit",
                     "Color": "rings and the right ball on Primary A"}.get(group.page)
            if scope:
                notes.append(f"Baselight-style overrides the {scope}.")
        if group.page == "Global":
            notes.append("Overrides every bank · Close Settings to use Warp")
        if group.panel == "kb" and group.page == "Color" and group.title.startswith("Primary"):
            notes.append("Switch banks with Bt" if "bt" in self.devices else "Connect Bt to switch banks")
        for note in notes:
            line = tk.Label(drawing, text=" " + note, image=self.icon("eye"), compound="left", bg=SURFACE, fg=MUTED,
                            font=self.font(8), anchor="w", justify="left", wraplength=px(520))
            line.pack(fill="x", padx=px(14), pady=px((6, 0)))

        stage = tk.Frame(drawing, bg=SURFACE)
        stage.pack(fill="both", expand=True, padx=px(14), pady=px(14))
        key_name = "/".join((group.page, group.panel, group.title))
        indexes = list(group.slots)
        selected = self.assignment_slot.get(key_name, indexes[0])
        if selected not in group.slots:
            selected = indexes[0]
        if group.page == "OFX" and selected not in group.rows and (group.page_index or selected == BLEND_KNOB):
            selected = next(iter(group.rows), indexes[0])
        self.assignment_slot[key_name] = selected
        self.draw_panel(stage, group, selected, key_name)
        self.assignment_inspector(band, group, selected, key_name, drawing)

    def layout_switch(self, holder):
        def pick(value):
            self.variables["tk_layout"].set(value)
            self.show_page(self.page)
        values = tuple(SETTING_CHOICES["tk_layout"].values())
        tk.Label(holder, text=" Tk layout ", image=self.icon("layout"), compound="left", bg=SURFACE, fg=INK2,
                 font=self.font(9, True)).pack(side="left", padx=px((0, 8)))
        self.segmented(holder, [(value, value, None, False) for value in values], self.variables["tk_layout"].get(),
                       pick, small=True).pack(side="left")

    def mf_cursor_offered(self):
        """The pointer is Windows-only; elsewhere the row only shows to switch a copied profile's choice off."""
        return self.has_element("mf") and (sys.platform == "win32" or self.parse("mf_cursor") != "off")

    def labels_only(self):
        """Labels only hides the value settings: with it on they do nothing."""
        return bool(self.variables["labels_only"].get())

    def readout_choices(self):
        """Fixed panels shows where each picture goes; Nearby shows how far and which way they spread."""
        hidden = (("readout_reach", "readout_sides", "readout_ties") if self.parse("readout_layout") == "fixed"
                  else ("readout_numbers", "readout_graphics"))
        return tuple(key for key in READOUT_CHOICES if key not in hidden)

    def tk_a_options(self):
        # 1.3.2 retires Tk A Cursor (Mf cursor covers mouse work without a latched mode on the grading balls).
        # Anyone who already uses it keeps it.
        kept = self.baseline.get("tk_a_action") == "cursor" or self.parse("tk_a_action") == "cursor"
        return tuple(title for key, title in SETTING_CHOICES["tk_a_action"].items() if key != "cursor" or kept)

    def tk_a_switch(self, parent):
        def pick(value):
            self.variables["tk_a_action"].set(value)
            self.show_page(self.page)
        holder = tk.Frame(parent, bg=SURFACE)
        holder.pack(side="left")
        label = tk.Label(holder, text=" Tk A ", image=self.icon("ball"), compound="left", bg=SURFACE, fg=INK2,
                         font=self.font(9, True))
        label.pack(side="left", padx=px((0, 8)))
        Tip(label, FIELDS["tk_a_action"][1], self)
        self.segmented(holder, [(value, value, None, False) for value in self.tk_a_options()],
                       self.variables["tk_a_action"].get(), pick, small=True).pack(side="left")

    def slot_options(self, group, index):
        actions = sorted(group.actions.items(), key=lambda entry: entry[1].casefold())
        if group.page == "OFX":
            return [("Default · Automatic placement", DEFAULT)] + [
                (f"Page {int(label.partition(' · ')[0])} · {label.partition(' · ')[2]}", action)
                for action, label in actions]
        if sys.platform.startswith("linux") and (group.page, group.panel) == ("Color", "bt"):
            actions = [(action, label if action not in WINDOWS_COLOR_ACTIONS else label + " · Windows")
                       for action, label in actions]
        default = ("Default · Normal button action" if group.page == "Global" or (group.panel, group.title) == ("mf", MF_DOTS)
                   else f"Default · {group.name(group.defaults.get(index, DEFAULT) or DEFAULT)}")
        if (group.page, group.panel, group.title) == ("Color", "bt", "Keys"):
            default = "Default · Resolve key"
        if group.title == HDR_GROUP:
            default = "Default · Normal knob action"
        options = [(default, DEFAULT)]
        if group.page != "Global" and group.title != HDR_GROUP:
            options.append(("Disabled", OFF))
        return options + [(label, action) for action, label in actions]

    def slot_label(self, group, index):
        current = group.selected(self.assignments, index)
        if group.page == "OFX":
            if group.page_index:
                return group.preview.get(index, "—"), False
            fallback = "Missing" if group.page_count else "Saved"
            return group.preview.get(index, fallback if current else "—"), bool(current)
        if current == DEFAULT:
            if group.page == "Global" or (group.panel, group.title) == ("mf", MF_DOTS):
                return "Normal", False
            if (group.page, group.panel, group.title) == ("Color", "bt", "Keys"):
                return "Resolve key", False
            name = group.name(group.defaults.get(index, DEFAULT) or DEFAULT)
            return ("—" if name == "Unassigned" else name), False
        return group.name(current), True

    def draw_panel(self, stage, group, selected, key_name):
        names = group.slots
        grid_slots = {}
        for index, name in names.items():
            if "row " in name and "column " in name:
                part = name.split("row ")[1]
                row, column = part.split(", column ")
                grid_slots[index] = int(row) - 1, int(column) - 1
        holder = tk.Frame(stage, bg="#18212D", highlightthickness=1, highlightbackground=LINE2, padx=px(14), pady=px(14))
        holder.pack(anchor="center", expand=True)
        for column in range(3):
            holder.columnconfigure(column, uniform="slots", minsize=px(118))

        def tile(parent, index, kind):
            label, changed = self.slot_label(group, index)
            on = index == selected
            border = ACCENT if on else (MOD if changed else LINE2)
            frame = tk.Frame(parent, bg=ACCENT_SOFT if on else SURFACE, highlightthickness=2 if on or changed else 1,
                             highlightbackground=border, cursor="hand2", padx=px(8), pady=px(6))
            parts = []
            if kind == "button" and not grid_slots:
                strip = tk.Frame(frame, bg=ACCENT if on else LINE2, height=px(4), width=px(96))
                strip.pack(fill="x", pady=px((0, 6)))
                parts.append(strip)
            elif kind in ("knob", "ring"):
                image = self.img(("knob" if kind == "knob" else "ring") + ("-on" if on else ""))
                parts.append(tk.Label(frame, image=image, bg=frame["bg"]))
                parts[-1].pack()
            title = self.text(frame, label, 9, INK, frame["bg"], bold=True)
            title.configure(wraplength=px(78), anchor="center" if kind != "button" else "w",
                            justify="center" if kind != "button" else "left")
            title.pack(fill="x")
            parts.append(title)
            if grid_slots:
                # The grid gives the row and column. Keep one small position marker.
                note = self.text(frame, str(index + 1), 8, MOD if changed else MUTED, frame["bg"], mono=True)
                if kind == "knob":
                    note.place(x=0, y=0)
                else:
                    note.pack(before=title, anchor="w")
                parts.append(note)
            elif changed and (group.panel, group.title) != ("mf", MF_DOTS):
                was = group.name(group.defaults.get(index, DEFAULT) or DEFAULT) if group.page != "Global" else "Normal"
                note = self.text(frame, f"was {was}", 8, MOD, frame["bg"])
                note.configure(anchor="center" if kind != "button" else "w")
                note.pack(fill="x")
                parts.append(note)
            else:
                caption = names[index].split(" · ")[0] if kind != "ring" else names[index]
                caption = caption.replace(" filled dot", " \u25cf").replace(" hollow dot", " \u25cb")
                note = self.text(frame, caption, 8, FAINT, frame["bg"])
                note.configure(anchor="center" if kind != "button" else "w")
                note.pack(fill="x")
                parts.append(note)
            if group.page == "OFX" and (group.page_index or index == BLEND_KNOB) and index not in group.rows:
                frame.configure(cursor="")
            else:
                for widget in (frame, *parts):
                    widget.bind("<Button-1>", lambda _, i=index: self.select_slot(key_name, i))
            hint = names[index]
            if group.page == "OFX":
                row = group.rows.get(index, "")
                if row:
                    hint += "\n" + row.partition("|")[2]
                if changed:
                    hint += " · Pinned"
            elif changed and grid_slots:
                hint += "\n" + self.slot_options(group, index)[0][0]
            for widget in (frame, *parts):
                Tip(widget, hint, self)
            return frame

        if grid_slots:
            kind = "knob" if group.panel == "kb" else "button"
            for index, (row, column) in grid_slots.items():
                tile(holder, index, kind).grid(row=row, column=column, padx=px(5), pady=px(5), sticky="nsew")
            return
        rings = [i for i, n in names.items() if n.endswith((" ring", " dial")) or n == "Ring"]
        dots = [i for i, n in names.items() if n.endswith(("filled dot", "hollow dot"))]
        others = [i for i in names if i not in rings and i not in dots]
        column = 0
        if rings:
            line = tk.Frame(holder, bg=holder["bg"])
            line.pack()
            for index in rings:
                tile(line, index, "ring").pack(side="left", padx=px(8), pady=px(4))
        if dots or others:
            line = tk.Frame(holder, bg=holder["bg"])
            line.pack(pady=px((10 if rings else 0, 0)))
            for position in range(6):
                line.columnconfigure(position, uniform="dots", minsize=px(76))
            left_items = [i for i in others if names[i] in ("A", "Tap A")]
            right_items = [i for i in others if i not in left_items]
            for index in left_items:
                tile(line, index, "dot").grid(row=0, column=column, rowspan=2, padx=px(5), pady=px(5), sticky="ns")
                column += 1
            positions = {"Left": 0, "Middle": 1, "Right": 2}
            for index in dots:
                side, kind = names[index].split(" ")[:2]
                tile(line, index, "dot").grid(row=0 if kind == "filled" else 1, column=column + positions[side],
                                              padx=px(5), pady=px(5), sticky="nsew")
            column += 3 if dots else 0
            for index in right_items:
                tile(line, index, "dot").grid(row=0, column=column, rowspan=2, padx=px(5), pady=px(5), sticky="ns")
                column += 1

    def select_slot(self, key_name, index):
        if self.page == OFX_PAGE:
            self.hold_effect()
        self.assignment_slot[key_name] = index
        self.show_page(self.page)

    def assignment_inspector(self, band, group, index, key_name, drawing):
        panel = tk.Frame(band, bg=SURFACE, highlightbackground=LINE, highlightthickness=1, width=px(320), height=px(480))
        panel.pack(side="right", fill="y", before=drawing)
        drawing.pack_configure(padx=px((0, 14)))

        def arrange(wide):
            drawing.pack_configure(side="left" if wide else "top", padx=px((0, 14)) if wide else 0)
            panel.pack_configure(side="right" if wide else "bottom", fill="y" if wide else "x",
                                 pady=0 if wide else px((12, 0)))

        on_width(band, 835, arrange)
        panel.pack_propagate(False)
        head = tk.Frame(panel, bg=SURFACE)
        head.pack(fill="x", padx=px(14), pady=px((12, 8)))
        slot = group.slots[index]
        summary = tk.Frame(head, bg=SURFACE)
        summary.pack(fill="x")
        if " · row " in slot:
            location = self.slot_map(summary, index, group.panel)
            location.pack(side="right", anchor="n")
            Tip(location, slot, self)
        self.text(summary, slot.partition(" · row ")[0], 8, MUTED, SURFACE).pack(anchor="w")
        label, changed = self.slot_label(group, index)
        title = tk.Frame(summary, bg=SURFACE)
        title.pack(fill="x", pady=px((3, 0)))
        name = self.text(title, label, 13, INK, SURFACE, bold=True)
        name.pack(side="left")
        if group.page == "OFX" and index in group.rows:
            Tip(name, group.rows[index].partition("|")[2], self)
        if changed:
            self.tag(title, "Pinned" if group.page == "OFX" else "Changed", "mod").pack(side="left", padx=px(8))
        if group.page == "OFX":
            self.fx_inspector(head, group, index)
            if group.page_index or index == BLEND_KNOB:
                return
        binding = custom_key(group.selected(self.assignments, index))
        if binding:
            self.text(head, chord(*binding[:2]), 9, ACCENT, SURFACE, mono=True).pack(anchor="w", pady=px((3, 0)))
        if (group.allows_shortcut and self.warp_shortcuts and
                self.assignments.get(f"Global/{group.panel}/{WARP_GROUP}/{index}") == WARP_SHORTCUT):
            self.text(head, "Warp takes priority on this button.", 9, MOD, SURFACE).pack(anchor="w")
        options = self.slot_options(group, index)
        if group.page == "OFX":
            # Short names where unique. Keep the whole path for search and ambiguous names.
            leaves = {}
            for _, action in options:
                leaf = action.partition("|")[2].rsplit("/", 1)[-1].casefold()
                leaves[leaf] = leaves.get(leaf, 0) + 1
        query = tk.StringVar(panel)
        search = tk.Frame(head, bg=GROUND, highlightthickness=1, highlightbackground=ACCENT)
        search.pack(fill="x", pady=px((10, 0)))
        tk.Label(search, image=self.icon("search"), bg=GROUND).pack(side="left", padx=px((8, 4)))
        entry = tk.Entry(search, textvariable=query, bg=GROUND, fg=INK, insertbackground=INK, relief="flat",
                         font=self.font(9), bd=0, highlightthickness=0)
        entry.pack(side="left", fill="x", expand=True, ipady=px(6))
        placeholder = tk.Label(search, text=f"{len(options) - 1} choices", bg=GROUND, fg=FAINT, font=self.font(9))
        placeholder.place(x=px(30), rely=.5, anchor="w")
        entry.bind("<FocusIn>", lambda _: placeholder.place_forget())
        if group.page == "OFX":
            entry.bind("<FocusIn>", lambda _: self.hold_effect(), add="+")

        holder = tk.Frame(panel, bg=SURFACE)
        holder.pack(fill="both", expand=True, padx=px(6))
        canvas = tk.Canvas(holder, bg=SURFACE, highlightthickness=0, bd=0)
        canvas.assignment_choices = True
        canvas.pack(fill="both", expand=True)
        listing = tk.Frame(canvas, bg=SURFACE)
        item = canvas.create_window(0, 0, window=listing, anchor="nw")
        listing.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(item, width=event.width))
        current = group.selected(self.assignments, index)

        def render(*_):
            for widget in listing.winfo_children():
                widget.destroy()
            text = query.get().casefold()
            last_section = None
            for label, action in options:
                if text and text not in label.casefold():
                    continue
                section = label.split(" · ")[0] if " · " in label and action not in (DEFAULT,) else None
                if section and section != last_section and section not in ("Default",):
                    self.text(listing, section.upper(), 7, FAINT, SURFACE, bold=True).pack(anchor="w", padx=px(10),
                                                                                           pady=px((8, 2)))
                last_section = section
                on = action == current
                shown = label.split(" · ", 1)[1] if section and section != "Default" else label
                if group.page == "OFX" and action:
                    leaf = shown.rsplit("/", 1)[-1]
                    if leaves.get(leaf.casefold()) == 1:
                        shown = leaf
                row = tk.Label(listing, text=shown, bg=ACCENT_SOFT if on else SURFACE, fg=ACCENT if on else INK2,
                               font=self.font(9, on), anchor="w", padx=px(10), pady=px(5), cursor="hand2")
                if group.page == "OFX":
                    row.configure(wraplength=px(238), justify="left")
                    if action:
                        kind, _, full_name = action.partition("|")
                        icon, hint = {"slider": ("knob", "Turn to adjust · press to reset"),
                                      "toggle": ("power", "Press to switch on or off"),
                                      "option": ("step", "Turn to step through choices")}[kind]
                        row.configure(image=self.icon(icon), compound="left", text="  " + shown, wraplength=px(219))
                        Tip(row, f"{full_name}\n{hint}", self)
                if on:
                    row.configure(image=self.icon("check", "accent"), compound="right")
                row.pack(fill="x", pady=0)
                row.bind("<Button-1>", lambda _, a=action: self.set_assignment(group.key(index), a, refresh=True), add="+")
                row.bind("<Enter>", lambda _, w=row, o=on: self.motion.tint(w, "bg", ACCENT_SOFT if o else RAISED), add="+")
                row.bind("<Leave>", lambda _, w=row, o=on: self.motion.tint(w, "bg", ACCENT_SOFT if o else SURFACE), add="+")
            canvas.yview_moveto(0)

        query.trace_add("write", render)
        render()
        foot = tk.Frame(panel, bg=SURFACE)
        foot.pack(fill="x", side="bottom", before=holder, padx=px(12), pady=px(10))
        tk.Frame(panel, bg=LINE, height=1).pack(fill="x", side="bottom", before=holder)
        self.button(foot, "Default", lambda: self.set_assignment(group.key(index), DEFAULT, refresh=True),
                    icon="reset").pack(side="left")
        self.button(foot, "Clear pins" if group.page == "OFX" else "Bank", self.reset_page, kind="ghost", icon="reset",
                    tip="Remove pins for this effect" if group.page == "OFX" else "Reset every control in this bank"
                    ).pack(side="left", padx=px(6))
        if group.allows_shortcut and sys.platform == "win32":
            self.button(foot, "Shortcut…", lambda: self.shortcut_dialog(group, index),
                        tip=chord(*binding[:2]) if binding else "Assign your own Resolve shortcut").pack(side="right")

    def open_dialog(self, heading, subtitle):
        top = self.dialog = tk.Toplevel(self.root, bg=SURFACE)
        top.withdraw()
        top.transient(self.root)
        top.title("Nudge")
        top.resizable(False, False)
        top.protocol("WM_DELETE_WINDOW", self.dismiss_dialog)
        top.bind("<Escape>", lambda _: self.dismiss_dialog())
        body = tk.Frame(top, bg=SURFACE, padx=px(24), pady=px(20))
        body.pack(fill="both", expand=True)
        self.text(body, subtitle.upper(), 8, ACCENT, SURFACE, bold=True).pack(anchor="w")
        self.text(body, heading, 15, INK, SURFACE, bold=True).pack(anchor="w", pady=px((4, 12)))
        return body

    def present_dialog(self, focus):
        top = self.dialog
        top.update_idletasks()
        width = max(px(440), top.winfo_reqwidth())
        height = top.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        top.geometry(f"{width}x{height}+{x}+{y}")
        top.deiconify()
        top.grab_set()
        focus.focus_set()

    def dismiss_dialog(self):
        if self.calibration is not None:
            self.calibration_end = monotonic()
            self.calibration = None
            self.dialog.after_cancel(self.calibration_job)
        if self.dialog is not None:
            self.dialog.destroy()
            self.dialog = None

    def calibration_button(self, card, group):
        if self.live_calibration:
            self.button(card.tools, "Calibrate…", lambda: self.calibration_dialog(group),
                        tip="Measure three small movements on your panel").pack(side="right")

    def calibration_dialog(self, group):
        from element_calibration import Calibration
        if self.dialog or not self.live_calibration:
            return
        if self.pending:
            self.notify("Wait for your settings to finish saving.")
            return
        try:
            draft = self.draft()
        except ValueError as error:
            self.notify(str(error))
            return
        measure = Calibration(group, self.ripple, monotonic())
        if measure.panel not in self.devices:
            self.notify(f"Connect {PANELS[measure.panel]} to calibrate.")
            return
        self.calibration = measure
        grade = measure.field == "sensitivity"
        field = "Sensitivity" if grade else "First step"
        key = group + "." + measure.field
        before = getattr(getattr(draft, group), measure.field)
        body = self.open_dialog("Calibrate the " + measure.label, self.page + "   /   " + field)
        move = "Roll right" if measure.axis == 0 and measure.panel != "kb" else "Turn clockwise"
        amount = "one fine adjustment" if grade else "one frame" if group == "jog" else "one jump"
        cue = tk.Frame(body, bg=SURFACE)
        cue.pack(fill="x")
        self.text(cue, ("→" if move == "Roll right" else "↻"), 20, ACCENT, SURFACE).pack(side="left")
        self.text(cue, f"{move} for {amount}", 10, INK2, SURFACE).pack(side="left", padx=px(10))
        steps = tk.Frame(body, bg=SURFACE)
        steps.pack(fill="x", pady=px((10, 0)))
        bars = []
        for i in range(3):
            bar = tk.Frame(steps, bg=LINE2, height=px(4))
            bar.pack(side="left", fill="x", expand=True, padx=px((4 if i else 0, 0)))
            bars.append(bar)
        status = self.text(body, "", 12, ACCENT, GROUND, bold=True)
        status.configure(padx=px(12), pady=px(12), width=38)
        status.pack(fill="x", pady=px((14, 8)))
        strength = tk.IntVar(master=body, value=3)
        if grade:
            row = tk.Frame(body, bg=SURFACE)
            row.pack(fill="x", pady=px(4))
            self.text(row, "Response", 9, MUTED, SURFACE).pack(side="left")
            for label, value in (("Fine", 1), ("Normal", 3), ("Bold", 6)):
                tk.Radiobutton(row, text=label, variable=strength, value=value, font=self.font(9), bg=SURFACE,
                               fg=INK, selectcolor=GROUND, activebackground=SURFACE, activeforeground=ACCENT,
                               command=lambda: update()).pack(side="left", padx=px((10, 0)))
        detail = self.text(body, "", 9, INK2, SURFACE)
        detail.configure(height=2, wraplength=px(390))
        detail.pack(fill="x")
        self.text(body, "Ⅱ  Panel output paused", 9, MUTED, SURFACE).pack(anchor="w")
        foot = tk.Frame(body, bg=SURFACE)
        foot.pack(fill="x", pady=px((18, 0)))
        proposed = None
        last_view = None

        def update():
            nonlocal proposed, last_view
            samples, moving, error = measure.snapshot(monotonic())
            view = (measure, len(samples), moving, error, strength.get())
            if view == last_view:
                return
            last_view = view
            proposed = None
            for i, bar in enumerate(bars):
                bar.configure(bg=OK if i < len(samples) else ACCENT if moving and i == len(samples) else LINE2)
            if len(samples) == 3 and not error:
                try:
                    proposed = measure.recommend(samples, draft, strength.get())
                except ValueError as exc:
                    error = str(exc)
            if error:
                status.configure(text="Try again", fg=MOD)
                detail.configure(text=error)
            elif proposed is not None:
                status.configure(text=f"{field}     {before:g}   →   {proposed:g}", fg=ACCENT)
                detail.configure(text="Use this value, then Apply to save.")
            else:
                status.configure(text=f"{len(samples)} of 3    " + ("Pause now…" if moving else "Ready"), fg=ACCENT)
                detail.configure(text="Pause for a second between moves.")
            use.configure(state="normal" if proposed is not None else "disabled")

        def poll():
            if self.calibration is not measure:
                return
            update()
            self.calibration_job = self.dialog.after(100, poll)

        def retry():
            nonlocal measure
            measure = self.calibration = Calibration(group, self.ripple, monotonic())
            update()

        def accept():
            if proposed is None or self.refresh_devices() or measure.snapshot(monotonic())[2]:
                return
            self.dismiss_dialog()
            self.set_value(key, proposed)
            self.show_page(self.page)
            self.notify("Calibration ready. Choose Apply to save.")

        cancel = self.button(foot, "Cancel", self.dismiss_dialog, kind="ghost")
        cancel.pack(side="left")
        use = self.button(foot, "Use setting", accept, kind="primary")
        use.pack(side="right")
        self.button(foot, "Start again", retry).pack(side="right", padx=px(8))
        poll()
        self.present_dialog(cancel)

    def shortcut_dialog(self, group, index):
        if self.dialog or not group.allows_shortcut:
            return
        old = custom_key(group.selected(self.assignments, index))
        selected = old[:2] if old else None
        title = f"{group.page}   /   {PANEL_SHORT[group.panel]}   /   {group.title}   /   {group.slots[index].split(' · ')[0]}"
        body = self.open_dialog("Custom shortcut", title)
        self.text(body, "Select the box and press your Resolve shortcut.", 10, INK2, SURFACE).pack(anchor="w")
        if group.panel == "tk":
            self.text(body, "Reframe reset buttons keep priority in the Baselight layout.", 9, MUTED, SURFACE).pack(anchor="w")
        capture = tk.Label(body, bg=GROUND, fg=ACCENT, font=self.font(14, True), cursor="hand2",
                           text=chord(*selected) if selected else "Press keys…", pady=px(14), takefocus=True,
                           highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACCENT)
        capture.pack(fill="x", pady=px((10, 15)))
        capture.bind("<Button-1>", lambda _: capture.focus_set())
        self.text(body, f"Panel label   ·   up to {SHORTCUT_LABEL_LIMIT} characters", 9, MUTED, SURFACE).pack(anchor="w")
        entry = tk.Entry(body, bg=GROUND, fg=INK, insertbackground=INK, relief="flat", font=self.font(11),
                         highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACCENT)
        entry.pack(fill="x", ipady=px(6), pady=px((5, 6)))
        if old:
            entry.insert(0, old[2])
        hint = ("A/B taps send the shortcut on release." if group.title == "A/B taps"
                else "Hold the button to hold the shortcut in Resolve.")
        info = self.text(body, hint, 9, MUTED, SURFACE)
        info.pack(anchor="w")

        def record(event):
            nonlocal selected
            if event.keysym == "Escape":
                self.dismiss_dialog()
                return "break"
            if event.keycode in (16, 17, 18, 160, 161, 162, 163, 164, 165):
                return "break"
            selected = recorded_key(event)
            capture.configure(text=chord(*selected) if selected else "Choose another shortcut")
            return "break"

        def save():
            action = make_custom(*selected, entry.get().strip()) if selected else None
            if action is None:
                info.configure(text="Use a shortcut and a short label in plain ASCII.", fg=MOD)
                return
            self.dismiss_dialog()
            self.set_assignment(group.key(index), action, refresh=True)

        capture.bind("<KeyPress>", record)
        entry.bind("<Return>", lambda _: save())
        foot = tk.Frame(body, bg=SURFACE)
        foot.pack(fill="x", pady=px((20, 0)))
        self.button(foot, "Cancel", self.dismiss_dialog, kind="ghost").pack(side="left")
        self.button(foot, "Use shortcut", save, kind="primary").pack(side="right")
        self.present_dialog(capture)

    def show_warp_assignments(self):
        _, panel, _ = self.assignment_choice or ("Color", "bt", "")
        self.assignment_choice = "Global", panel, "Warp shortcut"
        self.show_page("Assignments")

    def set_assignment(self, key, action, refresh=False):
        if self.page == OFX_PAGE:
            self.hold_effect()
        position = fx_button if fx_button(key) else fx_slot
        if action and (pin := position(key)):
            for other, value in list(self.assignments.items()):
                if value == action and (old := position(other)) and old[0] == pin[0]:
                    self.assignments.pop(other)
        if action:
            self.assignments[key] = action
        else:
            self.assignments.pop(key, None)
        self.draft_changed()
        if refresh:
            self.show_page(self.page)

    def reset_all_assignments(self):
        if (self.assignments or self.parse("tk_layout") != "standard" or self.parse("tk_a_action") != "resolve") \
                and messagebox.askyesno(
                "Reset all assignments", "Restore the original controls for every panel and page?",
                parent=self.root):
            self.assignments.clear()
            self.set_value("tk_layout", "standard")
            self.set_value("tk_a_action", "resolve")
            self.show_page(self.page if self.page in ("Assignments", OFX_PAGE, HOME) else "Assignments")
            self.draft_changed()

    # Resolve OFX ---------------------------------------------------------------------------------------------

    def fx_pager(self, parent, group):
        bar = tk.Frame(parent, bg=SURFACE)
        bar.pack(side="left")
        for step, text in ((-1, "‹"), (1, "›")):
            if step == 1:
                self.text(bar, f"{group.page_index + 1} / {group.page_count}", 9, INK2, SURFACE).pack(
                    side="left", padx=px(8))
            self.button(bar, text, lambda s=step: self.browse_fx((group.page_index + s) % group.page_count),
                        tip="Previous page" if step < 0 else "Next page").pack(side="left")

    def browse_fx(self, page):
        self.hold_effect()
        self.fx_page_number = page
        self.show_page(OFX_PAGE)

    def fx_menu(self, parent, label, items):
        picker = tk.Menubutton(parent, text=label + "   ▾", bg=RAISED, fg=INK, relief="flat",
                               font=self.font(9, True), activebackground=HOVER, activeforeground=INK,
                               padx=px(10), pady=px(5), cursor="hand2")
        menu = tk.Menu(picker, tearoff=False, bg=SURFACE, fg=INK, activebackground=ACCENT_SOFT,
                       activeforeground=ACCENT, font=self.font(9))
        picker.configure(menu=menu)
        for text, command in items:
            menu.add_command(label=text, command=command, state="normal" if command else "disabled")
        return picker

    def fx_pin(self, group, row, index):
        if row not in group.actions or not 0 <= index < BLEND_KNOB:
            return
        self.assignment_slot[f"OFX/kb/{group.title}"] = index
        self.fx_page_number = 0
        self.set_assignment(group.key(index), row, refresh=True)

    def fx_button_picker(self, head, effect, row):
        tools = groups()["Color", "bt", "Tools"]
        keys = [f"{FX_BT}{effect}/{i}" for i in tools.slots]
        selected = next((i for i, key in enumerate(keys) if self.assignments.get(key) == row), None)
        items = []
        if selected is not None:
            items.append(("Remove from Bt", lambda: self.set_assignment(keys[selected], DEFAULT, refresh=True)))
        for i, key in enumerate(keys):
            position = f"Bt {i + 1}   ·   row {i // 3 + 1}, column {i % 3 + 1}"
            reserved = fx_reserved(self.assignments, i)
            if reserved:
                items.append((f"{position}   ·   {reserved} (reserved)", None))
                continue
            other = self.assignments.get(key)
            label = tools.name(tools.configured(self.assignments, i))
            detail = ("Selected" if i == selected else f"Replace {other.partition('|')[2]}" if other
                      else f"In place of {label}")
            items.append((f"{position}   ·   {detail}", lambda k=key: self.set_assignment(k, row, refresh=True)))
        text = f"Bt button {selected + 1}" if selected is not None else "Assign Bt button"
        line = tk.Frame(head, bg=SURFACE)
        line.pack(fill="x", pady=px((8, 0)))
        self.fx_menu(line, text, items).pack(side="left")
        if selected is not None:
            reserved = fx_reserved(self.assignments, selected)
            diagram = self.slot_map(line, selected, "bt", MOD if reserved else ACCENT)
            diagram.pack(side="left", padx=px(10))
            Tip(diagram, tools.slots[selected], self)
            label = tools.name(tools.configured(self.assignments, selected))
            note = (f"{reserved} takes priority. Pick another button." if reserved
                    else f"Overrides {label} · {effect} only")
            self.text(head, note, 9, MOD if reserved else MUTED, SURFACE, wrap=260).pack(anchor="w", pady=px((5, 0)))

    def fx_inspector(self, head, group, index):
        row = group.rows.get(index)
        if not row and not group.page_index:
            row = group.selected(self.assignments, index)
        if not row:
            return
        kind, _, key = row.partition("|")
        what = {"slider": "Turn · press to reset", "toggle": "Press to switch", "option": "Turn to step"}[kind]
        label = self.text(head, what, 9, MUTED, SURFACE)
        label.pack(anchor="w", pady=px((3, 0)))
        Tip(label, key, self)
        if kind == "toggle":
            self.fx_button_picker(head, group.title, row)
        else:
            tune = fx_tune_key(group.title, row)
            slider = kind == "slider"
            normal = "1" if slider else str(OPTION_STEPS)
            values = sorted([normal, *(FX_SPEEDS if slider else FX_SPACING)], key=float)
            current = self.assignments.get(tune, normal)
            unit = "×" if slider else ""
            items = [(v + unit + ("   ·   Default" if v == normal else ""),
                      lambda value=v: self.set_assignment(tune, DEFAULT if value == normal else value, refresh=True))
                     for v in values]
            line = tk.Frame(head, bg=SURFACE)
            line.pack(fill="x", pady=px((8, 0)))
            self.text(line, "Slider speed" if slider else "Steps per choice", 9, INK2, SURFACE).pack(side="left")
            if current != normal:
                self.icon_button(line, "reset", lambda: self.set_assignment(tune, DEFAULT, refresh=True),
                                 "Use default response", bg=SURFACE).pack(side="right", padx=px((4, 0)))
            self.fx_menu(line, current + unit, items).pack(side="right")
        if group.page_index or index == BLEND_KNOB:
            if row in group.actions:
                first = self.fx_map(group.title, 0)
                items = [(f"Knob {i + 1}   ·   {self.slot_label(first, i)[0]}",
                          lambda j=i: self.fx_pin(group, row, j)) for i in range(BLEND_KNOB)]
                self.fx_menu(head, "Pin to page 1", items).pack(anchor="w", pady=px((15, 0)))
            else:
                self.text(head, "Blend · all pages", 9, MUTED, SURFACE,
                          wrap=250).pack(anchor="w", pady=px((15, 0)))

    def fx_map(self, effect, page):
        layout = self.fx_snapshot.catalogue().get(effect)
        return effect_group(effect, layout, self.assignments, self.parse("ofx_curated"),
                            self.parse("ofx_blend_last"), page)

    def show_effect(self, effect=None, index=None):
        self.fx_snapshot = self.fx_history()
        self.fx_selected = effect
        self.fx_follow = effect is None
        self.fx_help = False
        self.fx_page_number = 0
        if isinstance(index, str):
            self.fx_page_number, index = self.fx_map(effect, 0).locations.get(index, (0, None))
        if index is not None:
            self.assignment_slot[f"OFX/kb/{effect}"] = index
        same_page = self.page == OFX_PAGE
        self.show_page(OFX_PAGE)
        if same_page:
            self.scroll.yview_moveto(0)
            self.fit_page()

    def hold_effect(self):
        # A newly read inspector must never redirect an edit in progress.
        self.fx_follow = False

    def refresh_fx_history(self):
        if self.page != OFX_PAGE or not self.fx_follow or self.dialog or self.search_window:
            return
        history = self.fx_history()
        if history.recent and history.recent[0].params and history.recent[:1] != self.fx_snapshot.recent[:1]:
            self.show_effect()

    def fx_picker(self, parent, effect, saved):
        count = len(set(self.fx_snapshot.catalogue()) | saved)
        picker = self.fx_menu(parent, f"{effect[:30]}    ·    {count} effects", [])
        picker.configure(bg=ACCENT_SOFT, fg=ACCENT, font=self.font(10, True))
        menu = picker.nametowidget(picker.cget("menu"))

        def populate():
            # Keep the menu current even when the editor is held on an older effect.
            self.hold_effect()
            history = self.fx_history()
            recent = [item.effect for item in history.recent if item.params]
            available = history.catalogue()
            menu.delete(0, "end")
            seen = set()
            for names, source in ((recent, "Recent"), (built_in_layouts(), "Built-in"),
                                  (available, "Learned"), (saved, "Saved")):
                options = names if source == "Recent" else sorted(set(names) - seen, key=str.casefold)
                if options and seen:
                    menu.add_separator()
                for name in options:
                    label = "Latest" if not seen and recent else source
                    menu.add_command(label=f"{name}   ·   {label}", command=lambda n=name: self.show_effect(n))
                    seen.add(name)

        menu.configure(postcommand=populate)
        picker.pack(side="left", padx=px((0, 8)))

    def toggle_fx_guide(self):
        self.fx_help = not self.fx_help
        self.fx_follow = self.fx_help
        self.show_page(OFX_PAGE)
        if self.fx_help:
            self.fit_page()

    def fx_guide(self, shortcut):
        card = self.card("Add from Resolve", icon="fx")
        auto = self.parse("ofx_auto")
        steps = (("Color", "Select a node with an effect"),
                 ("Effects  →  Settings", "Leave the controls visible"),
                 ("Element Kb", "Wait for the effect name" if auto else
                  f"Press {shortcut}" if shortcut else "Turn on Auto-load and apply"))
        row = tk.Frame(card, bg=SURFACE)
        row.pack(fill="x", padx=px(12), pady=px((12, 20)))
        for i, (title, caption) in enumerate(steps):
            row.columnconfigure(i * 2, weight=1, uniform="steps")
            if i:
                self.text(row, "→", 16, MUTED, SURFACE).grid(row=0, column=i * 2 - 1)
            tile = tk.Canvas(row, bg=PLOT, width=px(156), height=px(106), highlightthickness=0)
            tile.grid(row=0, column=i * 2)
            self.text(row, title, 10, INK, SURFACE, bold=True).grid(row=1, column=i * 2, pady=px((10, 4)))
            self.text(row, caption, 9, INK2, SURFACE, wrap=160).grid(row=2, column=i * 2, sticky="n")
            if i == 0:
                tile.create_line(0, 54, 156, 54, fill=MUTED)
                for x in (-19, 51, 121):
                    tile.create_rectangle(x, 35, x + 54, 73, fill=RAISED,
                                          outline=ACCENT if x == 51 else LINE2, width=px(2))
                    tile.create_rectangle(x + 2, 60, x + 52, 71, fill=GROUND, outline="")
                    for port in (x, x + 54):
                        tile.create_rectangle(port - 2, 52, port + 2, 56, fill=OK, outline="")
                tile.create_text(78, 48, text="FX", fill=ACCENT, font=self.font(11, True))
            elif i == 1:
                tile.create_text(78, 20, text="Settings", fill=ACCENT, font=self.font(9, True))
                tile.create_line(48, 31, 108, 31, fill=ACCENT, width=px(2))
                for y, stop in ((48, 68), (66, 104), (84, 49)):
                    tile.create_line(27, y, 129, y, fill=LINE2, width=px(2))
                    tile.create_line(27, y, stop, y, fill=ACCENT, width=px(2))
                    tile.create_oval(stop-4, y-4, stop+4, y+4, fill=INK, outline="")
            else:
                for n in range(12):
                    x, y = 52 + 26 * (n % 3), 20 + 22 * (n // 3)
                    tone = ACCENT if n == 0 else MUTED
                    tile.create_oval(x-8, y-8, x+8, y+8, fill=ACCENT_SOFT if n == 0 else RAISED,
                                     outline=tone, width=px(2) if n == 0 else 1)
                    tile.create_line(x, y-7, x, y-3, fill=tone, width=px(2))
            scale_canvas(tile)
        if not {"kb", "bt"} <= self.devices:
            hint = "Connect Element Bt and Kb to load effects."
        elif auto != self.baseline["ofx_auto"]:
            hint = "Apply the Auto-load change before returning to Resolve."
        else:
            hint = "Nudge adds the controls to this list automatically."
        self.text(card, hint, 9, MUTED, SURFACE, wrap=540).pack(pady=px((0, 16)))

    def fx_page_button(self, parent):
        """Pick the physical load/page button here, independently of per-effect switches."""
        for title in ("Tools", "Keys"):
            bank = ("Color", "bt", title)
            slot = self.extra_slot(bank, OFX_KNOBS)
            if slot is not None:
                shortcut = f"Bt {title} · {slot + 1}"

                def open_button():
                    self.assignment_slot["/".join(bank)] = slot
                    self.goto("Assignments", choice=bank)

                self.button(parent, f"FX pages · {shortcut}", open_button, icon="assign",
                            tip="Open the assigned OFX Knobs button").pack(side="right")
                return shortcut

        group = groups()["Color", "bt", "Tools"]
        occupied = {pair[1] for key in self.assignments if (pair := fx_button(key))}
        items = []
        for i in group.slots:
            reserved = fx_reserved(self.assignments, i) or ("Effect switch" if i in occupied else None)
            if not reserved and (binding := custom_key(group.selected(self.assignments, i))):
                reserved = binding[2]
            label = reserved or group.name(group.configured(self.assignments, i))
            caption = f"Bt {i + 1}   ·   " + (f"{label} (reserved)" if reserved else f"Replace {label}")
            items.append((caption, None if reserved else
                          lambda k=group.key(i): self.set_assignment(k, OFX_KNOBS, refresh=True)))
        picker = self.fx_menu(parent, "Assign FX page button", items)
        picker.pack(side="right")
        Tip(picker, "Load the effect or turn the page with one Bt Tools button", self)
        return None

    def ofx_page(self):
        history = self.fx_snapshot or LayoutHistory()
        recent = {item.effect: item for item in history.recent if item.params}
        catalogue = history.catalogue()
        saved = {slot[0] for key in self.assignments if (slot := fx_slot(key))}
        buttons = {key: pair for key in self.assignments if (pair := fx_button(key))}
        saved.update(effect for effect, _ in buttons.values())
        tuned = {key: pair for key in self.assignments if (pair := fx_tuning(key))}
        saved.update(effect for effect, _ in tuned.values())
        if self.fx_selected not in catalogue and self.fx_selected not in saved:
            self.fx_selected = (next(iter(recent), None) or min(saved, default=None)
                                or (history.learned[0].effect if history.learned else "Gaussian Blur"))
            self.fx_follow = True
        effect = self.fx_selected
        self.heading_button("reset", self.reset_page, "Clear pins for this effect")
        band = tk.Frame(self.body, bg=GROUND)
        band.pack(fill="x", pady=px((0, 12)))
        self.fx_picker(band, effect, saved)
        self.button(band, "Hide guide" if self.fx_help else "Missing effect?", self.toggle_fx_guide,
                    kind="ghost", bg=GROUND, tip="Show how Nudge picks up new effects").pack(side="left")
        shortcut = self.fx_page_button(band)
        if self.fx_help:
            self.fx_guide(shortcut)
        elif not shortcut and not self.parse("ofx_auto"):
            self.text(self.body, "Turn on Auto-load or assign an FX page button to use these knobs.",
                      10, MOD, GROUND, wrap=660).pack(anchor="w", pady=px((0, 12)))
        if (history.recent and effect == history.recent[0].effect and
                (not history.recent[0].params or history.message.startswith(f"{effect} is disabled."))):
            self.text(self.body, history.message, 10, MOD, GROUND, wrap=660).pack(anchor="w", pady=px((0, 12)))
        pages = self.card()
        pages.tools = tk.Frame(pages, bg=SURFACE)
        switches = tk.Frame(pages, bg=SURFACE)
        switches.pack(fill="x")
        for key, title in zip(OFX_FIELDS, ("Auto-load", "Curated first page", "Blend on knob 12")):
            holder = tk.Frame(switches, bg=SURFACE)
            holder.first_row = True
            holder.pack(side="left", fill="x", expand=True)
            switch = self.check(holder, key, title, rebuild=True)
            switch.columnconfigure(2, minsize=px(12))
            switch.columnconfigure(5, minsize=0)
        def arrange(wide):
            for item in switches.winfo_children():
                item.pack_configure(side="left" if wide else "top")

        on_width(switches, 720, arrange)
        self.fx_group = self.fx_map(effect, self.fx_page_number)
        self.fx_page_number = self.fx_group.page_index
        items = [(f"Reset {row.partition('|')[2]}   ·   {self.assignments[key]}" +
                  ("×" if row.startswith("slider|") else " steps"),
                  lambda k=key: self.set_assignment(k, DEFAULT, refresh=True))
                 for key, (name, row) in tuned.items() if name == effect]
        if items:
            self.fx_menu(pages.tools, f"Reset tuning ({len(items)})", items).pack(side="right")
        buttons_here = [(f"Remove Bt {i + 1}   ·   {self.assignments[key].partition('|')[2]}",
                         lambda k=key: self.set_assignment(k, DEFAULT, refresh=True))
                        for key, (name, i) in sorted(buttons.items(), key=lambda entry: entry[1])
                        if name == effect]
        if buttons_here:
            self.fx_menu(pages.tools, f"Bt switches ({len(buttons_here)})", buttons_here).pack(
                side="right", padx=px((0, 8)))
        if items or buttons_here:
            pages.tools.pack(fill="x", padx=px(12), pady=px((0, 8)))
        self.assignment_editor(self.fx_group, [effect], lambda _: None)

    # Search --------------------------------------------------------------------------------------------------

    def search_index(self):
        entries = [(page, "", PAGE_ICONS.get(page, "plug"), (page, None, None)) for page in self.all_nav()
                   if page != "Displays" or self.devices != {"ripple"}]
        if "Grading" in self.nav or "Capture One" in self.nav:
            for page, app in (("Grading", "resolve"), ("Capture One", "capture")):
                if page not in self.nav:
                    continue
                for name, key in self.motion_groups(app).items():
                    if self.live_calibration and app == "resolve":
                        entries.append(("Calibrate " + name, page, "knob", (page, name, None)))
                    entries.append((f"{name}", page, GROUP_ICONS.get(name, "knob"), (page, name, None)))
                    for field, (label, description, icon, _) in MOTION_FIELDS.items():
                        entries.append((f"{label}", f"{page} · {name}", icon, (page, name, f"{key}.{field}"),
                                        description))
        nav = "ripple_navigation" if self.ripple else "navigation"
        kb, mf, tk_panel = self.has_element("kb"), self.has_element("mf"), self.has_element("tk")
        extra = {
            "Grading": [key for key, shown in (("ripple_fine", self.ripple), ("resolve_fine", kb), ("wipe_speed", kb),
                                               ("offset_speed", mf), ("mf_color_offset", mf),
                                               ("offset_ball_speed", mf)) if shown],
            "Capture One": ["capture_mode"] + (["capture_fine"] if kb else []),
            "Edit": ([f"jog.{field}" for field in JOG_FIELDS] if self.ripple or mf else [])
                    + [f"{nav}.{field}" for field in ("nudge_counts", "sweep_counts", "acceleration", "rolloff",
                                                      "inverted")]
                    + [nav + "_spacing"] + (["mf_playback_shortcuts"] if sys.platform == "win32" and mf else [])
                    + (["reframe_speed"] if kb or tk_panel else []) + (["ripple_reframe_speed"] if self.ripple else [])
                    + ["legacy_clip_at_playhead"],
            "Displays": ["screensaver", "idle_minutes", "standby_minutes", "startup_animation", "labels_only",
                         *([] if self.labels_only() else ["feedback_hold", "panel_focus"]), "desk_order",
                         *([] if self.labels_only() else [*READOUT_SCENES, *READOUT_EXTRAS,
                                                          *self.readout_choices()]),
                         "display_style", "theatre_mode", "screensaver_pattern", "animation_speed", "animation_gap",
                         "screensaver_signature", "brand_text", "brand_tagline", *BRAND_CHOICES]
                        if "Displays" in self.nav and self.devices != {"ripple"} else [],
            HOME: (["tk_layout", "tk_a_action"] if "Assignments" in self.nav else [])
                  + (["mf_cursor", "mf_cursor_feel"] if self.mf_cursor_offered() else [])
                  + (["palette_follow", "palette_open"] if sys.platform == "win32" and self.has_element("kb") else []),
            OFX_PAGE: list(OFX_FIELDS) if OFX_PAGE in self.all_nav() else [],
        }
        for page, keys in extra.items():
            if page not in self.all_nav():
                continue
            for key in keys:
                label, description, icon, _ = field_meta(key)
                control = "Mf Offset" if key in ("offset_speed", "mf_color_offset", "offset_ball_speed") else None
                where = page
                if key.startswith("jog."):
                    where = "Edit · Jog"
                elif key.startswith(nav):
                    where = "Edit · Navigation"
                entries.append((label, where, icon, (page, control, key), description))
        if "Assignments" in self.nav:
            if sys.platform == "win32":
                entries.append(("Custom keyboard shortcut", "Assignments", "assign", ("Assignments", None, None)))
            for (page, panel, title) in groups():
                if (page, panel, title) == OFX_BANK and OFX_PAGE not in self.all_nav():
                    continue
                if page in self.assignment_pages():
                    entries.append((f"{PANEL_SHORT[panel]} {title}", f"Assignments · {page}", "assign",
                                    ("Assignments", None, None, (page, panel, title))))
        if self.live_calibration and "Edit" in self.nav:
            entries.append(("Calibrate jog and navigation", "Edit", "ring", ("Edit", None, None)))
        if OFX_PAGE in self.all_nav():
            entries.append(("Pin effect controls", OFX_PAGE, "fx", (OFX_PAGE, None, None), "OFX favourite Kb knobs"))
            entries.append(("OFX switches on Bt", OFX_PAGE, "fx", (OFX_PAGE, None, None),
                            "effect checkbox button toggle"))
            entries.append(("Tune effect controls", OFX_PAGE, "knob", (OFX_PAGE, None, None),
                            "OFX slider speed sensitivity dropdown steps"))
        entries += [("Import profile", "Home", "import", ("import",)), ("Export profile", "Home", "export", ("export",))]
        return entries

    def open_search(self):
        if self.search_window is not None:
            self.search_entry.focus_set()
            return
        top = self.search_window = tk.Toplevel(self.root, bg=LINE2)
        top.overrideredirect(True)
        top.transient(self.root)
        width = px(560)
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + px(70)
        top.geometry(f"{width}x{px(420)}+{x}+{y}")
        inner = tk.Frame(top, bg="#18212E")
        inner.pack(fill="both", expand=True, padx=px(1), pady=px(1))
        head = tk.Frame(inner, bg="#18212E")
        head.pack(fill="x", padx=px(14), pady=px(10))
        tk.Label(head, image=self.icon("search"), bg="#18212E").pack(side="left")
        query = tk.StringVar(top)
        entry = self.search_entry = tk.Entry(head, textvariable=query, bg="#18212E", fg=INK, insertbackground=INK,
                                             relief="flat", bd=0, font=self.font(12), highlightthickness=0)
        entry.pack(side="left", fill="x", expand=True, padx=px(10), ipady=px(4))
        tk.Label(head, text="Esc", bg="#18212E", fg=FAINT, font=self.font(8, mono=True)).pack(side="right")
        tk.Frame(inner, bg=LINE, height=1).pack(fill="x")
        results = tk.Frame(inner, bg="#18212E")
        results.pack(fill="both", expand=True, padx=px(8), pady=px(8))
        index = self.search_index()
        state = {"items": [], "active": 0}

        def run(target):
            self.close_search()
            if target == ("import",):
                self.import_profile()
            elif target == ("export",):
                self.export_profile()
            else:
                self.goto(*target)

        def render(*_):
            for widget in results.winfo_children():
                widget.destroy()
            text = query.get().casefold().strip()
            found = []
            for entry_data in index:
                label, where = entry_data[0], entry_data[1]
                description = entry_data[4] if len(entry_data) > 4 else ""
                haystack = f"{label} {where} {description}".casefold()
                if not text or all(word in haystack for word in text.split()):
                    score = (0 if label.casefold().startswith(text) else 1, len(label)) if text else (0, len(found))
                    found.append((score, entry_data))
            found.sort(key=lambda item: item[0])
            state["items"] = [entry_data for _, entry_data in found[:9]]
            state["active"] = min(state["active"], max(0, len(state["items"]) - 1))
            for position, entry_data in enumerate(state["items"]):
                label, where, icon, target = entry_data[:4]
                on = position == state["active"]
                row = tk.Frame(results, bg=RAISED if on else "#18212E", cursor="hand2")
                row.pack(fill="x")
                parts = [tk.Label(row, image=self.icon(icon, "accent" if on else "muted"), bg=row["bg"]),
                         tk.Label(row, text=label, bg=row["bg"], fg=INK, font=self.font(10, True), anchor="w"),
                         tk.Label(row, text=where, bg=row["bg"], fg=MUTED, font=self.font(8))]
                parts[0].pack(side="left", padx=px((10, 8)), pady=px(7))
                parts[1].pack(side="left")
                parts[2].pack(side="right", padx=px(10))
                for widget in (row, *parts):
                    widget.bind("<Button-1>", lambda _, t=target: run(t))
            if not state["items"]:
                self.text(results, "No matching settings", 9, MUTED, "#18212E").pack(anchor="w", padx=px(10), pady=px(8))

        def move(step):
            if state["items"]:
                state["active"] = (state["active"] + step) % len(state["items"])
                render()
            return "break"

        def submit(_=None):
            if state["items"]:
                run(state["items"][state["active"]][3])

        query.trace_add("write", lambda *_: (state.__setitem__("active", 0), render()))
        entry.bind("<Down>", lambda _: move(1))
        entry.bind("<Up>", lambda _: move(-1))
        entry.bind("<Return>", submit)
        entry.bind("<Escape>", lambda _: self.close_search())
        top.bind("<FocusOut>", lambda _: self.root.after(150, self.check_search_focus))
        render()
        top.after(20, entry.focus_force)

    def check_search_focus(self):
        if self.search_window is None or self.closed:
            return
        focus = self.root.focus_get() if self.root.winfo_exists() else None
        if focus is None or not str(focus).startswith(str(self.search_window)):
            self.close_search()

    def close_search(self):
        if self.search_window is not None:
            self.search_window.destroy()
            self.search_window = None
            self.root.focus_force()

    # Draft logic ---------------------------------------------------------------------------------------------

    def use_preset(self, preset):
        for key, value in asdict(preset).items():
            if key != "inverted":
                field = self.motion_group + "." + key
                slider = getattr(self.row_widgets.get(field), "slider", None)
                if slider is None:
                    self.set_value(field, value)
                else:
                    slider.glide_to(value)

    def set_value(self, key, value):
        if key == "assignments":
            self.assignments = value.copy()
            if self.page in ("Assignments", OFX_PAGE, HOME):
                self.show_page(self.page)
            self.draft_changed()
            return
        self.variables[key].set(SETTING_CHOICES.get(key, {}).get(value, value))

    def parse(self, key):
        raw = self.variables[key].get()
        expected = self.defaults[key]
        if key in SETTING_CHOICES:
            return next((choice for choice, title in SETTING_CHOICES[key].items() if title == raw), expected)
        if key in TEXT_SETTINGS:
            return clean(raw, TEXT_SETTINGS[key])
        if type(expected) is bool:
            return raw
        low, high = settings_limits(key)
        try:
            value = type(expected)(raw)
        except ValueError as error:
            raise ValueError(f"Enter a value from {low:g} to {high:g}.") from error
        if not low <= value <= high:
            raise ValueError(f"Enter a value from {low:g} to {high:g}.")
        return value

    def changes(self):
        dirty = {}
        if self.assignments != self.baseline["assignments"]:
            dirty["assignments"] = self.assignments.copy()
        for key in self.variables:
            try:
                value = self.parse(key)
            except ValueError as error:
                field = key.rsplit(".", 1)[-1].replace("_", " ").capitalize()
                raise ValueError(f"{field} needs a valid number. {error}") from error
            if value != self.baseline[key]:
                dirty[key] = value
        return dirty

    def pending_count(self):
        try:
            changes = self.changes()
        except ValueError:
            return None
        count = len([key for key in changes if key != "assignments"])
        if "assignments" in changes:
            before, after = self.baseline["assignments"], changes["assignments"]
            count += len({key for key in before.keys() | after.keys() if before.get(key) != after.get(key)})
        return count

    def draft_changed(self, *_):
        if not hasattr(self, "bar"):
            return
        self.schedule_chart()
        count = self.pending_count()
        dirty = count is None or bool(count) or self.needs_save
        self.apply_button.configure(state="normal" if dirty and not self.pending else "disabled")
        if self.pending:
            self.show_bar("Applying…", True)
        elif self.notice:
            self.show_bar(self.notice, dirty)
        elif dirty:
            text = "Check a value" if count is None else (f"{count} unapplied" if count else "Not saved yet")
            self.show_bar(text, True)
        else:
            self.motion.cancel(self.content, "changes")
            self.bar.place_forget()
        if self.page == HOME and self.home_job is None and _:
            self.home_job = self.root.after(250, self.refresh_home)

    def refresh_home(self):
        self.home_job = None
        if self.page == HOME and not self.closed:
            position = self.scroll.yview()[0]
            self.show_page(HOME)
            self.scroll.yview_moveto(position)

    def discard(self):
        for key, value in self.baseline.items():
            if key == "assignments":
                self.assignments = value.copy()
            else:
                self.set_value(key, value)
        self.show_page(self.page)
        self.draft_changed()

    def schedule_chart(self):
        if self.chart is not None and self.chart_job is None:
            self.chart_job = self.root.after_idle(self.draw_chart)

    def draw_chart(self):
        self.chart_job = None
        if self.chart is None or not self.chart.winfo_exists():
            return
        chart = self.chart
        prefix = self.motion_group + "."
        result = self.curve(prefix)
        if result is None:
            return
        output, curve = result
        width, height = chart.winfo_width(), chart.winfo_height()
        if width < px(100) or height < px(90):
            return
        for name, tile in self.preset_buttons.items():
            active = (replace(curve, inverted=False) == tile.preset) if tile.preset else (
                not any(replace(curve, inverted=False) == preset for preset in PRESETS.values()))
            colour = ACCENT if active else MUTED
            tile.configure(highlightbackground=ACCENT if active else LINE, bg=ACCENT_SOFT if active else GROUND)
            mini, label = tile.parts
            mini.configure(bg=tile["bg"])
            label.configure(bg=tile["bg"], fg=colour)
            self.draw_mini(mini, prefix, colour, values=asdict(tile.preset) if tile.preset else None)
        chart.delete("all")
        applied = MotionResponse(**{key: self.baseline[prefix + key] for key in asdict(MotionResponse())})
        rate = [i * 45 for i in range(41)]
        applied_output = [base * response_gain(speed, applied)
                          for base, speed in [(max(0, item - applied.deadzone * 40), item) for item in rate]]
        maximum = max(1900, max(output) * 1.05, max(applied_output) * 1.05)
        left, right, top, bottom = px(14), width - px(14), px(14), height - px(26)
        scale = (bottom - top) / maximum
        for portion in (0.25, 0.5, 0.75):
            y = bottom - (bottom - top) * portion
            chart.create_line(left, y, right, y, fill="#1C2533")
            x = left + (right - left) * portion
            chart.create_line(x, top, x, bottom, fill="#1C2533")
        points = [c for i, value in enumerate(output) for c in (left + (right - left) * i / 40, bottom - scale * value)]
        chart.create_polygon(left, bottom, *points, right, bottom, fill="#16273B", outline="")
        chart.create_line(left, bottom, right, bottom - scale * 1800, fill="#5E6E84", dash=(3, 5))
        if applied != curve:
            old = [c for i, value in enumerate(applied_output)
                   for c in (left + (right - left) * i / 40, bottom - scale * value)]
            chart.create_line(*old, fill=MOD, width=1.6, dash=(5, 4), smooth=True)
        chart.create_line(*points, fill=ACCENT, width=2.5, smooth=True)
        font = self.font(8)
        chart.create_text(left, height - px(12), text="Slow turn", anchor="w", fill=MUTED, font=font)
        chart.create_text(right, height - px(12), text="Fast turn", anchor="e", fill=MUTED, font=font)

    def reset_page(self):
        fields = set()
        motion_groups = set()
        if self.page in self.control:
            app = "resolve" if self.page == "Grading" else "capture"
            motion_groups.update(self.motion_groups(app).values())
            if app == "resolve" and self.ripple:
                fields.add("ripple_fine")
            if self.has_element("kb"):
                fields.add(app + "_fine")
                if app == "resolve":
                    fields.add("wipe_speed")
            if app == "resolve" and self.has_element("mf"):
                fields.update(("mf_color_offset", "offset_speed", "offset_ball_speed"))
        elif self.page == "Edit":
            navigation = "ripple_navigation" if self.ripple else "navigation"
            motion_groups.add(navigation)
            fields.update((navigation + "_spacing", "legacy_clip_at_playhead"))
            if self.ripple or self.has_element("mf"):
                motion_groups.add("jog")
            if sys.platform == "win32" and self.has_element("mf"):
                fields.add("mf_playback_shortcuts")
            if self.ripple:
                fields.add("ripple_reframe_speed")
            if self.has_element("kb") or self.has_element("tk"):
                fields.add("reframe_speed")
        elif self.page in ("Assignments", OFX_PAGE):
            group = groups()[self.assignment_choice] if self.page == "Assignments" else self.fx_group
            if group is None:
                for key in OFX_FIELDS:
                    self.set_value(key, self.defaults[key])
                self.show_page(OFX_PAGE)
                return
            if self.page == OFX_PAGE:
                self.hold_effect()
            for index in group.slots:
                self.assignments.pop(group.key(index), None)
            self.show_page(self.page)
            self.draft_changed()
            return
        elif self.page == HOME:
            return
        else:
            fields.update(("display_style", "theatre_mode", "desk_order", "feedback_hold", "labels_only", "panel_focus", "screensaver", "screensaver_pattern", "startup_animation", "idle_minutes",
                           "standby_minutes", "animation_speed", "animation_gap", "screensaver_signature",
                           *self.BRAND_FIELDS, *READOUT_SCENES, *READOUT_EXTRAS, *READOUT_CHOICES))
        for key, value in self.defaults.items():
            if key in fields or key.partition(".")[0] in motion_groups:
                self.set_value(key, value)
        if self.page == "Displays":
            self.show_page(self.page)

    def import_profile(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Settings profile", "*.json")])
        if path:
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                if not isinstance(data, dict) or not data.keys() & asdict(Preferences()).keys():
                    raise ValueError("This file does not contain recognized settings.")
                self.load_profile(data)
                self.notify("Profile loaded. Apply to use it.")
            except (OSError, ValueError, RecursionError) as error:
                messagebox.showerror("Import settings", str(error), parent=self.root)

    def load_profile(self, data):
        for key, value in flat_settings(read_profile(data)).items():
            self.set_value(key, value)
        self.show_page(self.page)

    def draft(self):
        return apply_changes(apply_changes(Preferences(), self.baseline), self.changes())

    def export_profile(self):
        try:
            draft = self.draft()
        except ValueError as error:
            messagebox.showerror("Export settings", str(error), parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                            filetypes=[("Settings profile", "*.json")], initialfile="Panel settings.json")
        if path:
            try:
                save_preferences(Path(path), draft)
                self.notify("Profile exported")
            except OSError as error:
                messagebox.showerror("Export settings", str(error), parent=self.root)

    def apply(self):
        if self.pending:
            return
        try:
            changes = self.changes()
        except ValueError as error:
            messagebox.showerror("Check settings", str(error), parent=self.root)
            return
        if changes or self.needs_save:
            self.pending = True
            self.draft_changed()
            results = self.results
            self.submit(changes, lambda preferences, saved: results.put((changes, preferences, saved)))

    def panel_pressed(self, panel, index):
        """Called from Nudge's panel loop (another thread): a desk control was pressed."""
        self.presses.put((panel, index))

    def wants_presses(self):
        return self.page == "Assignments" and not self.closed

    def take_presses(self):
        """Select the pressed control in the Assignments drawing, so nobody has to hunt for it."""
        latest = None
        while True:
            try:
                latest = self.presses.get_nowait()
            except Empty:
                break
        if latest is None or self.dialog or self.page != "Assignments" or self.assignment_choice is None:
            return
        panel, index = latest
        page, current_panel, current = self.assignment_choice
        if page == "Global":
            page = "Color"
        banks = [title for (context, hardware, title) in groups() if (context, hardware) == (page, panel)]
        if current_panel == panel and current in banks:
            banks.remove(current)
            banks.insert(0, current)
        for title in banks:
            group = groups()[page, panel, title]
            if index in group.slots:
                self.assignment_slot["/".join((page, panel, title))] = index
                self.goto("Assignments", choice=(page, panel, title))
                return

    def poll(self):
        self.poll_job = None
        if self.exiting.is_set():
            self.close()
            return
        self.refresh_devices()
        self.take_presses()
        self.refresh_fx_history()
        try:
            changes, preferences, saved = self.results.get_nowait()
        except Empty:
            pass
        else:
            self.pending = False
            self.needs_save = not saved
            try:
                modified = self.changes()
            except ValueError:
                modified = {**self.variables, "assignments": self.assignments}
            self.baseline = flat_settings(preferences)
            for key, value in self.baseline.items():
                if key not in modified or modified[key] == changes.get(key):
                    self.set_value(key, value)
            self.notify(("Mode saved. Restart to switch." if "capture_mode" in changes else "Settings applied")
                        if saved else "Applied. Could not save to disk.")
            if self.page in (HOME, "Grading", "Capture One"):
                self.show_page(self.page)
        self.poll_job = self.root.after(80, self.poll)

    def close(self):
        if not self.closed:
            self.closed = True
            self.motion.stop()
            self.cancel_brand_update()
            # Variable traces outlive root.destroy(). Release their bound window
            # on the Tk thread, even when a save is still in the tray queue.
            for variable, token in self.draft_traces:
                variable.trace_remove("write", token)
            self.draft_traces.clear()
            self.dismiss_dialog()
            if self.search_window is not None:
                self.search_window.destroy()
                self.search_window = None
            # This window owns a separate Tk interpreter. Cancel one-shot search flashes,
            # caption setup and focus callbacks as well as the recurring polling jobs.
            for job in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                try:
                    self.root.tk.call("after", "cancel", job)
                except tk.TclError:
                    pass
            self.root.destroy()

    def lift(self):
        if not self.closed:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

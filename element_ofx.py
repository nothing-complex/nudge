"""Experimental: map the effect in Resolve's OFX inspector onto the 12 Element Kb knobs.

The Windows helper reads every slider, checkbox and dropdown of the visible effect
(``--probe-ofx-params``) as ``Group/Label`` keys. A curated map places the useful ones for known
effects on the first page; every other row follows on further pages in inspector order, so nothing
in an effect is out of reach. An effect without a curated map gets all its rows in inspector order.
Knob 12 (bottom right) is the effect's Blend on every page, so mix-back sits in the same place for
every effect. Pressing OFX Knobs again while an effect is bound turns to the next page.

Knob behaviour by kind: a slider turns (drag) and resets on press; a checkbox toggles on press; a
dropdown steps one option per few detents of a turn.
"""

from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import json

from element_assignments import (FX_BT, FX_PREFIX, FX_SPACING, FX_SPEEDS, Group, OFX_GROUP, OFX_STRENGTH,
                                 fx_reserved, fx_slot, fx_tune_key, groups, slots, valid_fx_row)

KNOBS = 12
BLEND_KNOB = 11
LABEL_WIDTH = 10
NAME_WIDTH = 22  # the centred middle of a Kb title row, as on the grading pages

# Resolve OFX sliders move 0.0008 per dragged pixel against 0.001 for Primaries (live, 21.0.4.5).
DRAG_SCALE = 1.25
HELPER_STEP = 0.001  # helper pixels per knob step, as for the HDR and Strength writes
# Knob steps (helper pixels) per dropdown option, so a turn doesn't skip through long lists.
OPTION_STEPS = 6

SLIDER, TOGGLE, OPTION = "slider", "toggle", "option"
KINDS = (SLIDER, TOGGLE, OPTION)

# Curated first pages: (key, short label) per knob in Kb order (rows of three, top left first).
# Keys are "Group/Label" as the helper reports them; a bare label matches when it is unique in the
# effect. None leaves a knob empty. Rows were read live from Resolve Studio 21.0.4.5 (Dec 8 2026),
# see docs/OFX-EFFECTS.md. Every row a map leaves out still appears on the following pages.
EFFECT_MAPS = {
    "Color Compressor": (
        ("Compress Hue", "Hue"), ("Compress Saturation", "Saturation"), ("Compress Luminance", "Luminance"),
    ),
    "Gaussian Blur": (
        ("Strength", "Strength"), ("Split Horizontal and Vertical", "Split H/V"), None,
        ("Horizontal Channel Adjustment/Red", "H Red"), ("Horizontal Channel Adjustment/Green", "H Green"),
        ("Horizontal Channel Adjustment/Blue", "H Blue"),
        ("Vertical Channel Adjustment/Red", "V Red"), ("Vertical Channel Adjustment/Green", "V Green"),
        ("Vertical Channel Adjustment/Blue", "V Blue"),
        ("Advanced Controls/Border Type", "Border"), ("Advanced Controls/Blur Alpha", "Blur Alpha"),
    ),
    "Vignette": (
        ("Shape/Size", "Size"), ("Appearance/Softness", "Softness"), ("Shape/Anamorphism", "Anamorph"),
        ("Operating Mode", "Mode"),
    ),
    "Film Grain": (
        ("Opacity", "Opacity"), ("Grain Params/Grain Strength", "Strength"), ("Grain Params/Grain Size", "Size"),
        ("Grain Params/Texture", "Texture"), ("Grain Params/Softness", "Softness"),
        ("Grain Params/Saturation", "Sat"),
        ("Grain Params/Grain Aspect Ratio", "Aspect"), ("Grain Params/Offset", "Offset"),
        ("Grain Params/Symmetry", "Symmetry"),
        ("Film Grain Presets", "Preset"), ("Composite Type", "Composite"),
    ),
    "Sharpen": (
        ("Sharpen Amount", "Amount"), ("Detail Levels/Fine Detail Size", "Fine Size"), ("Chroma/Sharpen Chroma", "Chroma"),
        ("Detail Levels/Fine Details", "Fine"), ("Detail Levels/Medium Details", "Medium"),
        ("Detail Levels/Large Details", "Large"),
    ),
    "Glow": (
        ("Shine Threshold", "Threshold"), ("Shape And Spread/Spread", "Spread"), ("Color and Composite/Gain", "Gain"),
        ("Color and Composite/Gamma", "Gamma"), ("Color and Composite/Saturation", "Sat"),
        ("Shape And Spread/H vs V Ratio", "H/V Ratio"),
        ("Shape And Spread/Relative Spread Red", "Spread R"), ("Shape And Spread/Relative Spread Green", "Spread G"),
        ("Shape And Spread/Relative Spread Blue", "Spread B"),
        ("Secondary Glow/Add Secondary Glow", "2nd Glow"), ("Secondary Glow/Gain", "2nd Gain"),
    ),
    "Halation": (
        ("Isolation/Threshold", "Threshold"), ("Dye Layer Reflections/Strength", "Strength"),
        ("Dye Layer Reflections/Spread", "Spread"),
        ("Dye Layer Reflections/Gamma", "Gamma"), ("Dye Layer Reflections/Saturation", "Sat"),
        ("Isolation/Normalization", "Normalize"),
        ("Isolation/Film Saturation Level", "Film Sat"), ("Global Adjustments/Reduce Highlights", "Reduce Hi"),
        ("Global Adjustments/Detail Loss", "Det Loss"),
        ("Isolation/View Isolated Regions", "Isolate"), ("Global Adjustments/View Glow Alone", "Glow Only"),
    ),
    "Lens Blur": (
        ("Controls/Blur Size", "Size"), ("Controls/Blade Curvature", "Curvature"), ("Controls/Rotation", "Rotation"),
        ("Controls/Anamorphism", "Anamorph"), ("Controls/Chroma Shift", "Chroma"), ("Controls/Highlights", "Highlights"),
        ("Controls/Apodization", "Apodize"), ("Controls/Catadioptric", "Catadiopt"), ("Shape/Aperture Shape", "Aperture"),
        ("Shape/Shape Type", "Shape"), ("Speed Options/Quality", "Quality"),
    ),
    "Mosaic Blur": (
        ("Pixel Frequency", "Frequency"), ("Aliasing", "Aliasing"), ("Cell Shape", "Cell"),
        ("Advanced Controls/X Offset", "X Offset"), ("Advanced Controls/Y Offset", "Y Offset"),
        ("Advanced Controls/Aspect", "Aspect"),
        ("Advanced Controls/Antialias Result", "Antialias"), ("Advanced Controls/Whole Cells Only", "Whole Only"),
        ("Advanced Controls/Blur Alpha", "Blur Alpha"),
    ),
    "Color Space Transform": (
        ("Color Space Transform/Input Color Space", "In Space"), ("Color Space Transform/Input Gamma", "In Gamma"),
        ("Tone Mapping/Tone Mapping Method", "Tone Map"),
        ("Color Space Transform/Output Color Space", "Out Space"), ("Color Space Transform/Output Gamma", "Out Gamma"),
        ("Gamut Mapping/Gamut Mapping Method", "Gamut Map"),
        ("Tone Mapping/Max. Input (nits)", "Max In"), ("Tone Mapping/Max. Output (nits)", "Max Out"),
        ("Tone Mapping/Adaptation", "Adaptation"),
        ("Tone Mapping/Use Custom Max. Input", "Custom In"), ("Tone Mapping/Use Custom Max. Output", "Custom Out"),
    ),
}

# Luka's own plug-ins, from their source (Dec 2026), not yet read live. Bare labels: each is unique in
# its effect. Rows hidden in Simple view are skipped and the rest close up, so Advanced view adds knobs.
EFFECT_MAPS.update({
    "Canopy Chroma": (
        ("Muted Contrast (%)", "Muted"), ("Vivid Contrast (%)", "Vivid"), ("Saturation Split (%)", "Sat Split"),
        ("Feather (%)", "Feather"), ("Response Blend (%)", "Resp Blend"), ("Contrast Range", "Range"),
        ("Skin Tones", "Skin"), ("Tone Range", "Tones"), ("Viewer Preview", "Preview"),
        ("Inspector View", "View"), ("Input Color Space", "Input CS"),
    ),
    "Canopy Cohesion": (
        ("Consistent Contrast (%)", "Consistent"), ("Mixed Contrast (%)", "Mixed"),
        ("Neighbourhood (% of height)", "Neighbour"),
        ("Feather (%)", "Feather"), ("Response Blend (%)", "Resp Blend"), ("Pivot (stops)", "Pivot"),
        ("Skin Tones", "Skin"), ("Tone Range", "Tones"), ("Viewer Preview", "Preview"),
        ("Inspector View", "View"), ("Input Color Space", "Input CS"),
    ),
    "CanopyForm": (
        ("Ridge Lift (stops)", "Ridge Lift"), ("Form Contrast (%)", "Form Con"), ("Shadow Depth (stops)", "Shad Depth"),
        ("Detection Reach (%)", "Reach"), ("Lift Feather (%)", "Lift Feath"), ("Connect Lift (%)", "Connect"),
        ("Temporal Stability (%)", "Temporal"), ("Skin Tones", "Skin"), ("Tone Range", "Tones"),
        ("Hue Range", "Hues"), ("Viewer Preview", "Preview"),
    ),
    "Canopy Turn": (
        ("Light Transition (%)", "Transition"), ("Area Feather (%)", "Feather"), ("Apply To", "Apply To"),
        ("Skin Tones", "Skin"), ("Tone Range", "Tones"), ("Tonal Protection", "Protect"),
        ("Shadow Cutoff (stops)", "Shad Cut"), ("Highlight Cutoff (stops)", "Hi Cut"),
        ("Tone Feather (stops)", "Tone Feath"),
        ("Viewer Preview", "Preview"), ("Inspector View", "View"),
    ),
    "CanopyPivot": (
        ("Contrast Pivot (stops)", "Pivot"), ("A Minus B (stops)", "A - B"), ("Colour Feather (%)", "Feather"),
        ("Colour Transition (%)", "Transition"), ("Saturation Roll-Off (%)", "Sat Roll"), ("Hold", "Hold"),
        ("Skin Tones", "Skin"), ("Tone Range", "Tones"), ("Tonal Protection", "Protect"),
        ("Viewer Preview", "Preview"), ("Inspector View", "View"),
    ),
    "Petal": (
        ("Effect Amount (%)", "Amount"), ("Hue Turn (deg)", "Hue Turn"), ("Saturation Rollback (%)", "Sat Roll"),
        ("Hue Angle (deg)", "Hue Angle"), ("Hue Width per Side (deg)", "Hue Width"), ("Hue Edge Feather (%)", "Edge Feath"),
        ("Start (%)", "Start"), ("Peak (%)", "Peak"), ("Tightness", "Tightness"),
        ("Sensitivity (×)", "Sensitive"), ("Preserve Luminance (%)", "Keep Luma"),
    ),
    "PetalSpin": (
        ("Effect Amount (%)", "Amount"), ("Sweep (deg)", "Sweep"), ("Return Depth (%)", "Return"),
        ("Hue Angle (deg)", "Hue Angle"), ("Hue Width per Side (deg)", "Hue Width"), ("Hue Edge Feather (%)", "Edge Feath"),
        ("Start (%)", "Start"), ("Peak (%)", "Peak"), ("Tightness", "Tightness"),
        ("Hue Cohesion/Amount (%)", "Cohesion"), ("Toward Hue (deg)", "Toward"),
    ),
    "Petalhue": (
        ("Effect Amount (%)", "Amount"), ("Low Twist (deg)", "Low Twist"), ("High Twist (deg)", "High Twist"),
        ("Global Saturation Gain (%)", "Sat Gain"), ("Low Fan (%)", "Low Fan"), ("High Fan (%)", "High Fan"),
        ("Hue Adjustment", "Adjust"), ("Curve Type", "Curve"), ("Change Range (%)", "Chg Range"),
        ("Sensitivity (×)", "Sensitive"), ("Preserve Luminance (%)", "Keep Luma"),
    ),
})
COMPRESSOR_LABELS = dict(EFFECT_MAPS["Color Compressor"])
LIVE_EFFECTS = ("Gaussian Blur", "Vignette", "Film Grain", "Sharpen", "Glow", "Halation", "Lens Blur", "Mosaic Blur",
                "Color Space Transform")


def effect_map(effect):
    """The curated map for an inspector header, ignoring case and spaces ("Canopy Pivot" = "CanopyPivot")."""
    wanted = "".join(effect.split()).casefold()
    return next((entries for name, entries in EFFECT_MAPS.items() if "".join(name.split()).casefold() == wanted),
                None)

# Whole-label, phrase and per-word abbreviations so generic rows fit a 10-character knob label.
SHORT = {"Saturation": "Sat", "Anamorphism": "Anamorph", "Normalization": "Normalize",
         "Composite Type": "Composite", "Aspect Ratio": "Aspect"}
PHRASES = {"Color Space": "CS", "White Point": "WP", "Fine Tune": "Fine", "Color Filter": "Filter",
           "H vs V": "HvsV", "On Every": "", "Grain Internally": "Grain"}
WORDS = {"Strength": "Str", "Saturation": "Sat", "Threshold": "Thresh", "Highlights": "Hi", "Midtones": "Mid",
         "Shadows": "Shad", "Relative": "Rel", "Spread": "Sprd", "Details": "Det", "Detail": "Det",
         "Composite": "Comp", "Rotation": "Rot", "Horizontal": "H", "Vertical": "V", "Frequency": "Freq",
         "Amount": "Amt", "Opacity": "Opac", "Contrast": "Con", "Softness": "Soft", "Brightness": "Bright",
         "Position": "Pos", "Radius": "Rad", "Intensity": "Int", "Distance": "Dist", "Direction": "Dir",
         "Secondary": "2nd", "Advanced": "Adv", "Adjustment": "", "Adjustments": "", "Channel": "",
         "Controls": "", "Color": "Col", "Colour": "Col", "Amplitude": "Amp", "Temperature": "Temp",
         "Luminance": "Lum", "Maximum": "Max", "Minimum": "Min", "Red": "R", "Green": "G", "Blue": "B",
         "Alpha": "A", "and": "&", "Use": "", "Apply": "", "Custom": "Cust", "Method": "", "Enable": "",
         "Show": "", "Add": "", "Append": "+", "Effect": "", "Nits": "", "Forward": "Fwd", "Inverse": "Inv",
         "Standard": "Std", "Conversions": "Conv", "Diffuse": "Dif", "White": "Wht", "Processing": "Proc",
         "Preview": "Prev", "Source": "Src", "Recovery": "Recov", "Adaptation": "Adapt", "Animate": "Anim",
         "Refresh": "Refresh", "Framing": "Framing", "Reflections": "Refl", "Isolated": "Iso", "Regions": "",
         "Correction": "Corr", "Compression": "Comp", "Transform": "Xform", "Reduction": "Red",
         "Smoothing": "Smooth", "Sharpness": "Sharp", "Background": "BG", "Foreground": "FG",
         "Horizontal/Vertical": "H/V", "Percentage": "%", "Level": "Lvl", "Levels": "Lvls"}

STATUS = {
    "busy": "FX busy", "automation_unavailable": "FX busy",
    "fx_inspector_closed": "No FX", "fx_unavailable": "No FX", "fx_disabled": "FX off",
    "fx_param_hidden": "Open group", "fx_param_keyed": "Keyframed", "fx_param_missing": "Re-arm FX",
    "fx_target_changed": "Re-arm FX", "hdr_editing": "Close edit", "hdr_expired": "Turn again",
    "hdr_no_change": "No change", "wrong_foreground_window": "Re-arm FX",
    "fx_param_disabled": "Disabled", "field_unavailable": "Disabled", "fx_param_ambiguous": "Re-arm FX",
    "fx_param_offscreen": "Scroll FX", "fx_option_open": "Close list", "fx_option_end": "End of list",
    "fx_press_to_toggle": "Press", "hdr_read_only": "No reset",
}


@dataclass(frozen=True)
class FxParam:
    key: str
    group: str
    label: str
    value: Decimal
    visible: bool = True
    keyed: bool = False
    enabled: bool = True
    kind: str = SLIDER
    text: str = ""
    collapsed: bool = False

    @property
    def display(self):
        """What the knob shows for the current value."""
        if self.kind == TOGGLE:
            return "On" if self.value else "Off"
        if self.kind == OPTION:
            return self.text[:LABEL_WIDTH] if self.text else "?"
        return format(self.value, "f")


@dataclass(frozen=True)
class FxBinding:
    effect: str
    enabled: bool
    token: int
    tick: int
    params: tuple

    @property
    def title(self):
        return f"FX {self.effect}"


def parse_snapshot(payload):
    """Validate the helper's --probe-ofx-params JSON. Returns FxBinding or None."""
    if not isinstance(payload, dict):
        return None
    effect, token, tick = payload.get("effect"), payload.get("token"), payload.get("input_tick")
    if not isinstance(effect, str) or not effect.strip():
        return None
    try:
        token, tick = int(token), int(tick)
    except (TypeError, ValueError, OverflowError):
        return None
    if token <= 0 or tick <= 0 or not isinstance(payload.get("params", []), list):
        return None
    params = []
    for item in payload.get("params") or ():
        try:
            kind = str(item.get("kind", SLIDER))
            if kind not in KINDS:
                continue
            value = Decimal(str(item.get("value", "0")))
            if not value.is_finite():
                continue
            params.append(FxParam(str(item["key"]), str(item.get("group", "")), str(item["label"]), value,
                                  bool(item.get("visible", True)), bool(item.get("keyed", False)),
                                  bool(item.get("enabled", True)), kind, str(item.get("text") or ""),
                                  bool(item.get("collapsed", False))))
        except (KeyError, TypeError, AttributeError, InvalidOperation):
            continue
    return FxBinding(effect.strip(), bool(payload.get("enabled", True)), token, tick, tuple(params))


def short_label(text, width=LABEL_WIDTH, drop=()):
    """Fit a parameter label into one Kb knob label (``drop``: leading words to leave out, e.g. the effect)."""
    text = " ".join(text.replace("(", " ").replace(")", " ").split())
    if text in SHORT and len(SHORT[text]) <= width:
        return SHORT[text]
    if len(text) <= width:
        return text
    words = text.split()
    while len(words) > 1 and words[0] in drop:
        words = words[1:]
    text = " ".join(words)
    if len(text) <= width:
        return text
    for phrase, short in PHRASES.items():
        text = text.replace(phrase, short)
    words = [WORDS.get(word, word) for word in text.split()]
    words = [word for word in words if word] or [text[:width]]
    for candidate in (" ".join(words), "".join(words)):
        if len(candidate) <= width:
            return candidate
    while len(words) > 1 and len(" ".join(words)) > width:
        words = words[:-1]
    return " ".join(words)[:width]


def group_prefix(group):
    if group.split()[:1] == ["Secondary"]:
        return "2nd"
    words = [WORDS.get(word, word) for word in group.split() if word.lower() != "and"]
    words = [word for word in words if word]
    if not words:
        return ""
    return words[0][:3] if len(words) == 1 else "".join(word[0] for word in words).upper()


def find_param(params, wanted):
    """Match "Group/Label" exactly, else a bare label that is unique in the effect."""
    for param in params:
        if param.key == wanted:
            return param
    label = wanted.rsplit("/", 1)[-1]
    matches = [param for param in params if param.label == label]
    return matches[0] if len(matches) == 1 else None


def is_blend(param):
    return param.label == "Blend" and param.kind == SLIDER


def generic_label(param, params, effect=""):
    """Short label; a label repeated in the effect (Glow has two Gains) gets its group's initials."""
    if effect == "Color Compressor" and param.label in COMPRESSOR_LABELS:
        return COMPRESSOR_LABELS[param.label]
    drop = tuple(effect.split()[:1])
    if sum(1 for other in params if other.label == param.label) > 1 and param.group:
        prefix = group_prefix(param.group)
        return f"{prefix} {short_label(param.label, LABEL_WIDTH - len(prefix) - 1, drop)}".strip()
    label = short_label(param.label, drop=drop)
    # Keep the distinguishing word when a shared prefix fills the OLED cell.
    prefix, _, tail = param.label.partition(" ")
    if tail and label == prefix[:LABEL_WIDTH]:
        siblings = [p for p in params if p.label.startswith(prefix + " ")]
        if len(siblings) > 1:
            tails = [short_label(p.label.partition(" ")[2]) for p in siblings]
            if len(set(tails)) == len(tails):
                return short_label(tail)
    return label


def row_id(param):
    return f"{param.kind}|{param.key}"


def effect_pins(assignments, effect):
    pins = {}
    for index in range(BLEND_KNOB):
        action = assignments.get(f"{FX_PREFIX}{effect}/{index}")
        if valid_fx_row(action) and action not in pins.values():
            pins[index] = action
    return pins


def apply_pins(pages, pins, blend):
    """Swap rows in the normal map. Never redirect a missing favourite to a similar row."""
    width = BLEND_KNOB if blend else KNOBS
    first = pages[0]
    missing = []
    for index, wanted in pins.items():
        source = next(((page, i) for page in pages for i in range(width)
                       if i in page and row_id(page[i][0]) == wanted), None)
        if source is None:
            missing.append(index)
            continue
        page, i = source
        if page is first and index == i:
            continue
        chosen = page.pop(i)
        if index in first:
            page[i] = first[index]
        first[index] = chosen
    for item in [first.pop(i) for i in missing if i in first]:
        free = next(((page, i) for page in pages for i in range(width)
                     if i not in page and (page is not first or i not in pins)), None)
        if free is None:
            page = {BLEND_KNOB: first[BLEND_KNOB]} if blend else {}
            pages.append(page)
            free = page, 0
        page, i = free
        page[i] = item
    pages[:] = [first] + [page for page in pages[1:] if any(i < width for i in page)]


def knob_pages(binding, configured=None, curated=True, pin_blend=True, assignments=None):
    """Return a list of pages, each {knob index: (FxParam, short label)}, for the bound effect.

    ``configured(index)`` reads the saved Color > Kb > OFX assignment, so a profile that moved
    Gaussian Blur Strength to another knob keeps it there exactly as before.
    """
    counts = {}
    for param in binding.params:
        counts[param.key] = counts.get(param.key, 0) + 1
    # A key that appears twice can't be addressed safely (the helper refuses it), so leave it out.
    params = tuple(param for param in binding.params if counts[param.key] == 1 and param.kind in KINDS)
    blend = next((param for param in params if is_blend(param)), None) if pin_blend else None
    used = {blend.key} if blend is not None else set()
    first = {}

    if binding.effect == "Gaussian Blur" and configured is not None:
        strength = find_param(params, "Strength")
        if strength is not None:
            for index in range(BLEND_KNOB):
                if configured(index) == OFX_STRENGTH:
                    first[index] = strength, "Strength"
                    used.add(strength.key)
    curated = effect_map(binding.effect) if curated else None
    if curated is not None:
        free = (index for index in range(BLEND_KNOB) if index not in first)
        for entry in curated[:BLEND_KNOB]:
            if entry is not None:
                param = find_param(params, entry[0])
                if param is None or param.key in used:
                    continue
            index = next(free, None)
            if index is None:
                break
            if entry is not None:
                first[index] = param, entry[1]
                used.add(param.key)

    rest = [param for param in params if param.key not in used]
    pages = [first] if first else []
    # Without Blend pinned to the last knob, every page uses all twelve knobs.
    per_page = BLEND_KNOB if blend is not None else BLEND_KNOB + 1
    for start in range(0, len(rest), per_page):
        pages.append({index: (param, generic_label(param, params, binding.effect))
                      for index, param in enumerate(rest[start:start + per_page])})
    if not pages:
        pages.append({})
    if blend is not None:
        for page in pages:
            page[BLEND_KNOB] = blend, "Blend"
    if assignments and (pins := effect_pins(assignments, binding.effect)):
        apply_pins(pages, pins, blend)
    return pages


@dataclass(frozen=True)
class EffectLayout:
    """Names and controls only. Never transfer a live node token or grade into Settings."""
    effect: str
    params: tuple

    @classmethod
    def from_rows(cls, effect, rows):
        """Create an editor layout from control identities, without a binding or parameter values."""
        if not isinstance(effect, str) or not fx_slot(f"{FX_PREFIX}{effect}/0"):
            return None
        params = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3 or not all(isinstance(s, str) for s in row):
                return None
            group, label, kind = row
            key = f"{group}/{label}" if group else label
            if not label.strip() or kind not in KINDS or not valid_fx_row(f"{kind}|{key}"):
                return None
            params.append(FxParam(key, group, label, Decimal(0), kind=kind))
        return cls(effect, tuple(params)) if params else None

    def rows(self):
        return [(p.group, p.label, p.kind) for p in self.params]


@lru_cache(maxsize=1)
def built_in_layouts():
    # Windows Settings only. Linux routing does not import the Windows inspector catalogue.
    from fixture_ofx_rows import LIVE_ROWS
    layouts = {name: EffectLayout.from_rows(name, (row[:3] for row in rows if row[2] in KINDS))
               for name, rows in LIVE_ROWS.items()}
    # From the field recording. A real inspector read always takes precedence.
    layouts["Color Compressor"] = EffectLayout.from_rows("Color Compressor", [
        *(("", label, SLIDER) for label in COMPRESSOR_LABELS), ("Global Blend", "Blend", SLIDER)])
    return layouts


MAX_LEARNED = 64
MAX_LAYOUT_ROWS = 512
MAX_LIBRARY_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class LayoutHistory:
    recent: tuple = ()
    message: str = "Select an effect node on Color and press OFX Knobs on Bt."
    learned: tuple = ()

    def catalogue(self):
        layouts = built_in_layouts().copy()
        layouts.update((item.effect, item) for item in self.learned)
        layouts.update((item.effect, item) for item in self.recent if item.params)
        return layouts

    @classmethod
    def load(cls, path):
        """Only restore names and types. A saved layout is never a live selection."""
        try:
            with path.open("rb") as stream:
                data = stream.read(MAX_LIBRARY_BYTES + 1)
            if len(data) > MAX_LIBRARY_BYTES:
                return cls()
            entries = json.loads(data)
        except (OSError, ValueError, RecursionError):
            return cls()
        if not isinstance(entries, dict):
            return cls()
        learned = []
        for name, rows in entries.items():
            if isinstance(rows, list) and len(rows) <= MAX_LAYOUT_ROWS:
                item = EffectLayout.from_rows(name, rows)
                if item and name not in LIVE_EFFECTS:
                    learned.append(item)
            if len(learned) == MAX_LEARNED:
                break
        return cls(learned=tuple(learned))

    def save(self, path):
        from element_settings import save_json
        entries = {}
        remaining = MAX_LIBRARY_BYTES - 2
        for layout in self.learned:
            rows = layout.rows()
            size = len(json.dumps({layout.effect: rows}))
            if size <= remaining:
                entries[layout.effect] = rows
                remaining -= size
        save_json(path, entries)

    def observed(self, binding, reason):
        if binding is None:
            help_text = {
                "fx_inspector_closed": "Open Effects → Settings in Resolve, then press OFX Knobs.",
                "fx_unavailable": "Select a node with an effect, then press OFX Knobs.",
                "wrong_foreground_window": "Bring your Resolve project forward and press OFX Knobs.",
            }
            return replace(self, message=help_text.get(reason, "Resolve was busy. Press OFX Knobs to try again."))
        if not fx_slot(f"{FX_PREFIX}{binding.effect}/0"):
            return replace(self, message="This effect name cannot be saved.")
        item = EffectLayout(binding.effect, tuple(replace(p, value=Decimal(0), text="") for p in binding.params))
        others = tuple(old for old in self.recent if old.effect != item.effect)
        if not binding.enabled:
            message = f"{binding.effect} is disabled. Enable it in Resolve to adjust its controls."
        elif not item.params:
            message = f"No supported controls found for {binding.effect}. Check its inspector view."
        else:
            message = f"Last read · {binding.effect}. Press OFX Knobs on Bt to reload after applying."
        learned = self.learned
        if item.effect not in LIVE_EFFECTS and 0 < len(item.params) <= MAX_LAYOUT_ROWS:
            if learned and learned[0].effect == item.effect and learned[0].rows() == item.rows():
                return LayoutHistory((item,) + others[:7], message, learned)
            clean = EffectLayout.from_rows(item.effect, item.rows())
            if clean and all(a.key == b.key for a, b in zip(clean.params, item.params)):
                learned = (clean,) + tuple(old for old in learned if old.effect != item.effect)[:MAX_LEARNED - 1]
        return LayoutHistory((item,) + others[:7], message, learned)


@dataclass(frozen=True)
class EffectGroup(Group):
    preview: dict
    page_count: int
    page_index: int
    rows: dict
    locations: dict


def effect_group(effect, layout, assignments, curated, pin_blend, page=0):
    """Draw the selected Kb page. Keep absent pins removable while offline."""
    actions, preview, rows, locations = {}, {}, {}, {}
    pages = []
    if layout and effect == layout.effect:
        legacy = groups()["Color", "kb", OFX_GROUP]
        pages = knob_pages(layout, lambda i: legacy.configured(assignments, i), curated, pin_blend, assignments)
        page = min(max(0, page), len(pages) - 1)
        for number, bank in enumerate(pages, 1):
            for index, (param, label) in sorted(bank.items()):
                if number == page + 1:
                    preview[index] = label
                row = row_id(param)
                if not valid_fx_row(row):
                    continue
                locations.setdefault(row, (number - 1, index))
                if number == page + 1:
                    rows[index] = row
                if not (pin_blend and index == BLEND_KNOB and is_blend(param)):
                    actions[row] = f"{number:03} · {param.key}"
    return EffectGroup("OFX", "kb", effect, slots("Knob"), actions, {}, preview, len(pages),
                       page if pages else 0, rows, locations)


def knob_slots(binding, configured=None, page=0):
    """One page of :func:`knob_pages` (the first by default)."""
    pages = knob_pages(binding, configured)
    return pages[page % len(pages)]


def page_title(binding, page, count):
    """(name, pager) for the Kb title row, laid out like the grading pages: the name centred in the
    middle 22 characters (where Primary A sits), the page in the right corner ("2/3")."""
    suffix = "" if binding.enabled else " Off"
    name = f"{binding.effect[:NAME_WIDTH - len(suffix)]}{suffix}"
    return name, f"{page + 1}/{count}" if count > 1 else ""


@dataclass(frozen=True)
class FxSwitch:
    label: str
    key: str | None
    state: bool = False
    reason: str = ""

    def display(self, labels_only):
        if self.key is None:
            return self.reason
        if labels_only:
            return self.label
        return ("+ " if self.state else "- ") + self.label


SWITCH_NAMES = {
    "Add Atmosphere": "Atmos", "Add Secondary Glow": "2nd Glow", "Grain Only": "Grn Only",
    "Animate On Every Refresh": "Animate", "Preview Shape": "Preview", "Whole Cells Only": "Cells",
    "Antialias Result": "AA", "Append Grain Internally": "Grain",
    "Use Custom Max. Input": "Max In", "Use Custom Max. Output": "Max Out",
    "Use HDR Standard Conversions": "HDR Std", "Use HDR 203 Nits Diffuse White": "HDR 203",
    "Use White Point Adaptation": "WP Adapt", "Split Horizontal and Vertical": "Split HV",
}


def effect_switches(binding, pages, assignments):
    """Keep the original Kb map intact. Only unique controls in this exact read can be pressed."""
    switches = {}
    if not assignments or not fx_slot(f"{FX_PREFIX}{binding.effect}/0"):
        return switches
    # knob_pages already excludes duplicate keys, including duplicates of a different kind.
    choices = {row_id(p): (p, label) for page in pages for p, label in page.values() if p.kind == TOGGLE}
    for index in range(KNOBS):
        row = assignments.get(f"{FX_BT}{binding.effect}/{index}")
        if not valid_fx_row(row) or not row.startswith("toggle|") or fx_reserved(assignments, index):
            continue
        param, label = choices.get(row, (None, ""))
        reason = ("FX off" if not binding.enabled else "Missing" if param is None else
                  "Keyframed" if param.keyed else "Disabled" if not param.enabled else "")
        if reason:
            switches[index] = FxSwitch("", None, reason=reason)
        else:
            name = SWITCH_NAMES.get(param.label) or short_label(label, LABEL_WIDTH - 2)
            switches[index] = FxSwitch(name, param.key, bool(param.value))
    return switches


class FxSession:
    """Page and per-knob state for the bound effect, kept across re-reads of the same effect.

    Pressing OFX Knobs while an effect is bound asks for the next page; any other arm (first press,
    re-arm after mouse use, the automatic re-read after a checkbox or dropdown change) keeps the page
    when the effect is the same and starts at page one for a different effect.
    """

    def __init__(self):
        self.effect = None
        self.page = 0
        self.count = 1
        self.advance = False
        self.slots = {}
        self.switches = {}
        self.option_steps = {}
        self.option_spacing = {}
        self.slider_gains = {}
        self.echo = None  # key of a checkbox or dropdown just changed, shown again after the re-read
        self.binding = None
        self.current = {}  # key -> latest display text, from the last read and later writes
        self.turns = {}  # knob -> (display text when the turn started, time of its last change)

    def request(self, advance=False):
        self.advance = self.advance or advance

    def bind(self, binding, configured=None, curated=True, pin_blend=True, assignments=None):
        """Lay out the binding; returns ({index: (FxParam, label)}, (name, pager)) for Kb."""
        pages = knob_pages(binding, configured, curated, pin_blend, assignments)
        # A value shown for a previous slot must never become the reference for a new turn.
        self.turns.clear()
        if binding.effect != self.effect or (self.binding is not None and binding.token != self.binding.token
                                             and self.echo is None):
            self.page = 0
            self.echo = None
        elif self.advance:
            self.page += 1
        self.effect = binding.effect
        self.count = len(pages)
        self.page %= self.count
        self.advance = False
        self.option_steps.clear()
        self.slots = pages[self.page]
        self.switches = effect_switches(binding, pages, assignments)
        self.slider_gains.clear()
        self.option_spacing.clear()
        if assignments and fx_slot(f"{FX_PREFIX}{binding.effect}/0"):
            for index, (param, _) in self.slots.items():
                value = assignments.get(fx_tune_key(binding.effect, row_id(param)))
                if param.kind == SLIDER and value in FX_SPEEDS:
                    self.slider_gains[index] = float(value)
                elif param.kind == OPTION and value in FX_SPACING:
                    self.option_spacing[index] = int(value)
        self.binding = binding
        self.current = {param.key: param.display for param in binding.params}
        return self.slots, page_title(binding, self.page, self.count)

    def clear(self):
        self.__init__()

    def change(self, index, movement, captured=None):
        """Translate a knob turn (movement) or press (None) into a helper change, or (None, reason)."""
        param = self.slots.get(index, (None, ""))[0]
        if param is None:
            return None, "fx_param_missing"
        if param.kind == TOGGLE:
            return ("toggle", None) if movement is None else (None, "fx_press_to_toggle")
        if param.kind == OPTION:
            previous, at = self.option_steps.pop(index, (0, None))
            if movement is None:
                return None, None
            # A half turn from an earlier gesture must not nudge the next choice.
            if previous * movement < 0 or (at is not None and captured is not None
                                            and not 0 <= captured - at <= 0.3):
                previous = 0
            total = previous + movement
            if abs(total) < self.option_spacing.get(index, OPTION_STEPS):
                self.option_steps[index] = total, captured
                return None, None
            return ("next" if total > 0 else "prev"), None
        if movement is None:
            return "reset", None
        return f"{max(-1, min(1, movement * HELPER_STEP * DRAG_SCALE)):.9f}", None

    def rereads_after(self, index):
        """Checkboxes and dropdowns can rewrite the effect's other rows (presets, modes, enables)."""
        param = self.slots.get(index, (None, ""))[0]
        if param is not None and param.kind in (TOGGLE, OPTION):
            self.echo = param.key
            return True
        return False

    def changed(self, index, shown, now, hold):
        """Record a knob's new value (display text) and describe it for nearby-panel readouts.

        Returns a dict, or None when the knob is not on the page: source ("kb"), effect, page, count,
        index, label, short, group, kind, value and start (Decimals for a slider, display text for a
        checkbox or dropdown; start is the value when this turn began, and a turn ends ``hold``
        seconds after its last change), and others [(short label, display text)] for the rest of the
        page in knob order. Text values, like "1.00" or "On", are as Resolve shows them.
        """
        slot = self.slots.get(index)
        if slot is None or self.binding is None:
            return None
        param, short = slot
        before = self.current.get(param.key, param.display)
        start, last = self.turns.get(index, (before, None))
        if last is None or now - last > hold:
            start = before
        self.turns[index] = start, now
        self.current[param.key] = shown
        def typed(text):
            if param.kind != SLIDER:
                return text
            try:
                return Decimal(text)
            except (InvalidOperation, TypeError):
                return None

        return {"source": "kb", "effect": self.binding.effect, "page": self.page + 1, "count": self.count,
                "index": index, "label": param.label, "short": short, "group": param.group, "kind": param.kind,
                "value": typed(shown), "start": typed(start),
                "others": [(label, self.current.get(other.key, other.display))
                           for knob, (other, label) in sorted(self.slots.items()) if knob != index]}

    def echo_index(self):
        """Knob of the row changed before the last re-read, with the row, or None."""
        key, self.echo = self.echo, None
        for index, (param, _) in self.slots.items():
            if param.key == key:
                return index, param
        return None


def status_text(reason):
    return STATUS.get((reason or "").strip(), "Re-arm FX")


def leaves_bank(reason):
    """The selected node has no effect in the inspector: fall back to normal grading."""
    return (reason or "").strip() in ("fx_inspector_closed", "fx_unavailable")


AUTO_QUIET = 0.4  # seconds without mouse or keyboard use before a look at the inspector
AUTO_SETTLE = 0.35  # seconds after a panel press (Prev/Next Node, a tool) before a look
AUTO_INTERVAL = 0.6  # at most one look this often


class AutoLoad:
    """Decide when to look at Resolve's Effects inspector by itself, and what to do with the answer.

    Nudge looks after mouse or keyboard use has gone quiet (clicking a node, dropping an effect) or a
    panel press has settled, never on a timer, and only switches Kb to an effect it has not seen on the
    selected node yet. Leaving the pages on an effect node keeps them closed until the node or effect
    changes; Nudge's own clicks and drags don't count as use.
    """

    def __init__(self):
        self.seen_tick = None  # last mouse or keyboard tick already looked at
        self.hint_at = None  # a panel press waiting for a look
        self.next_at = 0.0
        self.retry_at = None
        self.retried = False
        self.signature = None  # (effect, inspector identity) last seen; None = no effect

    def hint(self, now):
        self.hint_at = now
        self.retry_at = None

    def navigated(self, now):
        # Resolve can reuse the same inspector widgets for adjacent nodes with the same effect.
        # The dispatch time matters: the native menu may have taken a while to open.
        self.signature = None
        self.hint(now)

    def own_input(self, tick):
        """A click or drag by Nudge itself (helper writes, opening the Effects panel)."""
        if tick:
            self.seen_tick = int(tick)
            self.hint_at = None
            self.retry_at = None

    def due(self, now, tick, idle):
        """tick: the last mouse or keyboard input tick; idle: seconds since then (None if unknown)."""
        if now < self.next_at:
            return False
        if self.hint_at is not None and now - self.hint_at < AUTO_SETTLE:
            return False
        typed = tick is not None and tick != self.seen_tick and idle is not None and idle >= AUTO_QUIET
        pressed = self.hint_at is not None and now - self.hint_at >= AUTO_SETTLE
        if typed or pressed:
            self.retried = False
        elif idle is not None and idle < AUTO_QUIET:
            return False
        if not (typed or pressed or self.retry_at is not None and now >= self.retry_at):
            return False
        self.retry_at = None
        if typed:
            self.seen_tick = tick
        self.hint_at = None
        self.next_at = now + AUTO_INTERVAL
        return True

    def retry_busy(self, now):
        """One retry per input, never a permanent polling loop or a replay of a knob write."""
        if self.hint_at is None and not self.retried:
            self.retried = True
            self.retry_at = now + AUTO_SETTLE

    def result(self, binding, reason, in_bank):
        """Returns "enter", "rebind", "leave" or None (nothing to do, or ask again later)."""
        if binding is None:
            if not leaves_bank(reason):
                return None  # Resolve busy, not in front, or input during the read
            self.signature = None
            return "leave" if in_bank else None
        self.own_input(binding.tick)
        signature = (binding.effect, binding.token)
        new = signature != self.signature
        self.signature = signature
        if in_bank:
            return "rebind"
        return "enter" if new else None

    def seen(self, binding):
        """A manual arm saw this effect: leaving its pages must not bring them straight back."""
        if binding is not None:
            self.signature = (binding.effect, binding.token)
            self.own_input(binding.tick)


__all__ = ["AutoLoad", "LayoutHistory", "effect_group", "row_id", "EFFECT_MAPS", "LIVE_EFFECTS", "effect_map", "FxBinding", "FxSession", "FxParam", "knob_pages", "knob_slots", "page_title", "parse_snapshot",
           "status_text", "leaves_bank", "OFX_GROUP", "BLEND_KNOB", "SLIDER", "TOGGLE", "OPTION", "OPTION_STEPS"]

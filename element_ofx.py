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

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from element_assignments import OFX_GROUP, OFX_STRENGTH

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
    except (TypeError, ValueError):
        return None
    if token <= 0 or tick <= 0:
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
    drop = tuple(effect.split()[:1])
    if sum(1 for other in params if other.label == param.label) > 1 and param.group:
        prefix = group_prefix(param.group)
        return f"{prefix} {short_label(param.label, LABEL_WIDTH - len(prefix) - 1, drop)}".strip()
    return short_label(param.label, drop=drop)


def knob_pages(binding, configured=None, curated=True, pin_blend=True):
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
    return pages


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
        self.option_steps = {}
        self.echo = None  # key of a checkbox or dropdown just changed, shown again after the re-read
        self.binding = None
        self.current = {}  # key -> latest display text, from the last read and later writes
        self.turns = {}  # knob -> (display text when the turn started, time of its last change)

    def request(self, advance=False):
        self.advance = self.advance or advance

    def bind(self, binding, configured=None, curated=True, pin_blend=True):
        """Lay out the binding; returns ({index: (FxParam, label)}, (name, pager)) for Kb."""
        pages = knob_pages(binding, configured, curated, pin_blend)
        if binding.effect != self.effect:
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
        self.binding = binding
        self.current = {param.key: param.display for param in binding.params}
        return self.slots, page_title(binding, self.page, self.count)

    def clear(self):
        self.__init__()

    def change(self, index, movement):
        """Translate a knob turn (movement) or press (None) into a helper change, or (None, reason)."""
        param = self.slots.get(index, (None, ""))[0]
        if param is None:
            return None, "fx_param_missing"
        if param.kind == TOGGLE:
            return ("toggle", None) if movement is None else (None, "fx_press_to_toggle")
        if param.kind == OPTION:
            if movement is None:
                return None, None
            total = self.option_steps.get(index, 0) + movement
            if abs(total) < OPTION_STEPS:
                self.option_steps[index] = total
                return None, None
            self.option_steps[index] = 0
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
        self.signature = None  # (effect, inspector identity) last seen; None = no effect

    def hint(self, now):
        self.hint_at = now

    def own_input(self, tick):
        """A click or drag by Nudge itself (helper writes, opening the Effects panel)."""
        if tick:
            self.seen_tick = int(tick)
            self.hint_at = None

    def due(self, now, tick, idle):
        """tick: the last mouse or keyboard input tick; idle: seconds since then (None if unknown)."""
        if now < self.next_at:
            return False
        typed = tick is not None and tick != self.seen_tick and idle is not None and idle >= AUTO_QUIET
        pressed = self.hint_at is not None and now - self.hint_at >= AUTO_SETTLE
        if not (typed or pressed):
            return False
        if typed:
            self.seen_tick = tick
        self.hint_at = None
        self.next_at = now + AUTO_INTERVAL
        return True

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


__all__ = ["AutoLoad", "EFFECT_MAPS", "LIVE_EFFECTS", "effect_map", "FxBinding", "FxSession", "FxParam", "knob_pages", "knob_slots", "page_title", "parse_snapshot",
           "status_text", "leaves_bank", "OFX_GROUP", "BLEND_KNOB", "SLIDER", "TOGGLE", "OPTION", "OPTION_STEPS"]

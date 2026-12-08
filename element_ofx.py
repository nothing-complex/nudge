"""Experimental: map the effect in Resolve's OFX inspector onto the 12 Element Kb knobs.

The Windows helper reads every numeric row of the visible effect (``--probe-ofx-params``) as
``Group/Label`` keys. A curated map places the useful ones for known effects; any other effect gets
its visible numeric rows in inspector order. Knob 12 (bottom right) is always the effect's Blend
when the effect has one, so mix-back sits in the same place for every effect.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from element_assignments import OFX_GROUP, OFX_STRENGTH

KNOBS = 12
BLEND_KNOB = 11
LABEL_WIDTH = 10

# Resolve OFX sliders move 0.0008 per dragged pixel against 0.001 for Primaries (live, 21.0.4.5).
DRAG_SCALE = 1.25

# label (optionally "Group/Label"), short label. None leaves a knob empty.
EFFECT_MAPS = {
    "Vignette": (
        ("Shape/Size", "Size"), ("Appearance/Softness", "Softness"), ("Shape/Anamorphism", "Anamorph"),
    ),
    "Film Grain": (
        ("Opacity", "Opacity"), ("Grain Params/Grain Strength", "Strength"), ("Grain Params/Grain Size", "Size"),
        ("Grain Params/Texture", "Texture"), ("Grain Params/Softness", "Softness"),
        ("Grain Params/Saturation", "Sat"),
        ("Grain Params/Grain Aspect Ratio", "Aspect"), ("Grain Params/Offset", "Offset"), ("Grain Params/Symmetry", "Symmetry"),
    ),
    "Sharpen": (
        ("Sharpen Amount", "Amount"), ("Detail Levels/Fine Detail Size", "Fine Size"), ("Sharpen Chroma", "Chroma"),
        ("Detail Levels/Fine Details", "Fine"), ("Detail Levels/Medium Details", "Medium"),
        ("Detail Levels/Large Details", "Large"),
    ),
    "Gaussian Blur": (("Strength", "Strength"),),
}

SHORT = {"Strength": "Strength", "Saturation": "Sat", "Threshold": "Thresh", "Highlights": "Highlight"}

STATUS = {
    "fx_inspector_closed": "No FX", "fx_unavailable": "No FX", "fx_disabled": "FX off",
    "fx_param_hidden": "Open group", "fx_param_keyed": "Keyframed", "fx_param_missing": "Re-arm FX",
    "fx_target_changed": "Re-arm FX", "hdr_editing": "Close edit", "hdr_expired": "Turn again",
    "hdr_no_change": "No change", "wrong_foreground_window": "Re-arm FX",
    "fx_param_disabled": "Disabled", "field_unavailable": "Disabled", "fx_param_ambiguous": "Re-arm FX",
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
            value = Decimal(str(item["value"]))
            if not value.is_finite():
                continue
            params.append(FxParam(str(item["key"]), str(item.get("group", "")), str(item["label"]), value,
                                  bool(item.get("visible", True)), bool(item.get("keyed", False)),
                                  bool(item.get("enabled", True))))
        except (KeyError, TypeError, InvalidOperation):
            continue
    return FxBinding(effect.strip(), bool(payload.get("enabled", True)), token, tick, tuple(params))


def short_label(text):
    text = SHORT.get(text, text)
    return text if len(text) <= LABEL_WIDTH else text[:LABEL_WIDTH]


def find_param(params, wanted):
    """Match "Group/Label" exactly, else a bare label that is unique in the effect."""
    for param in params:
        if param.key == wanted:
            return param
    label = wanted.rsplit("/", 1)[-1]
    matches = [param for param in params if param.label == label]
    return matches[0] if len(matches) == 1 else None


def is_blend(param):
    return param.label == "Blend"


def knob_slots(binding, configured=None):
    """Return {knob index: (FxParam, short label)} for the bound effect.

    ``configured(index)`` reads the saved Color > Kb > OFX assignment, so a profile that moved
    Gaussian Blur Strength to another knob keeps working exactly as before.
    """
    params = binding.params
    slots = {}
    curated = EFFECT_MAPS.get(binding.effect)
    if binding.effect == "Gaussian Blur" and configured is not None:
        strength = find_param(params, "Strength")
        for index in range(KNOBS):
            if strength is not None and configured(index) == OFX_STRENGTH:
                slots[index] = strength, "Strength"
    elif curated is not None:
        for index, entry in enumerate(curated[:BLEND_KNOB]):
            if entry is None:
                continue
            param = find_param(params, entry[0])
            if param is not None:
                slots[index] = param, entry[1]
    else:
        index = 0
        for param in params:
            if index >= BLEND_KNOB:
                break
            if is_blend(param) or not param.visible:
                continue
            slots[index] = param, short_label(param.label)
            index += 1
    blend = next((param for param in params if is_blend(param)), None)
    if blend is not None and BLEND_KNOB not in slots:
        slots[BLEND_KNOB] = blend, "Blend"
    return slots


def status_text(reason):
    return STATUS.get((reason or "").strip(), "Re-arm FX")


def leaves_bank(reason):
    """The selected node has no effect in the inspector: fall back to normal grading."""
    return (reason or "").strip() in ("fx_inspector_closed", "fx_unavailable")


__all__ = ["EFFECT_MAPS", "FxBinding", "FxParam", "knob_slots", "parse_snapshot", "status_text", "leaves_bank",
           "OFX_GROUP", "BLEND_KNOB"]

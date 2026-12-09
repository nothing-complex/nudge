"""OFX Knobs pages as panel scenes, drawn by the real layout code without Resolve.

The effect rows are the ones read live from Resolve Studio 21.0.4.5 (fixture_ofx_rows.py), laid out
by element_ofx exactly as Nudge lays out a live effect. Used by display_showcase.py; any tool that
can show a layout's feedback can use ``ofx_layout_scenes``.
"""

from decimal import Decimal
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from element_ofx import FxSession, knob_pages, parse_snapshot  # noqa: E402
from element_settings import Preferences  # noqa: E402
from fixture_ofx_rows import LIVE_ROWS  # noqa: E402

OFX_KEY = 11  # the Bt key the scenes assign OFX Knobs to (bottom right, normally HSL Fine)


def live_binding(effect, enabled=True):
    return parse_snapshot({"effect": effect, "enabled": enabled, "token": 1, "input_tick": 1, "params": [
        {"key": f"{g}/{l}" if g else l, "group": g, "label": l, "kind": kind, "value": v, "text": text,
         "visible": not closed, "collapsed": closed}
        for g, l, kind, v, text, closed in LIVE_ROWS[effect] if kind in ("slider", "toggle", "option")]})


def show_effect(layout, effect, page=0, enabled=True):
    """Put ``layout`` (already on the Color page) into OFX Knobs on ``effect``, at ``page``."""
    layout.apply_preferences(Preferences(assignments={f"Color/bt/Tools/{OFX_KEY}": "ofx-knobs"}))
    layout.resolve_color_action, layout.arm_ofx, layout.set_ofx_param = Mock(), Mock(), Mock()
    layout.open_bt_tool("ofx-knobs", 1)
    session, binding = FxSession(), live_binding(effect, enabled)
    for _ in range(page):
        session.bind(binding)
        session.request(True)
    slots, title = session.bind(binding)
    layout.bind_ofx_slots(*title, {i: (p.key, label) for i, (p, label) in slots.items()})
    return slots


def knob_of(slots, label):
    return next(index for index, (_, shown) in slots.items() if shown == label)


def ofx_layout_scenes(color_layout):
    """Yield (title, detail, layout). ``color_layout()`` returns a fresh layout on the Color page."""
    for effect in ("Glow", "Film Grain", "Halation", "Lens Blur", "Color Space Transform", "Vignette"):
        layout = color_layout()
        show_effect(layout, effect)
        pages = len(knob_pages(live_binding(effect)))
        yield "OFX Knobs", f"{effect}{f', page 1 of {pages}' if pages > 1 else ''}", layout
    for page in (1, 2):
        layout = color_layout()
        show_effect(layout, "Glow", page)
        yield "OFX Knobs", f"Glow, page {page + 1} of 3 (press OFX Knobs again)", layout

    layout = color_layout()
    slots = show_effect(layout, "Glow")
    layout.show_hdr_feedback(knob_of(slots, "Threshold"), Decimal("0.766"), "", 0)
    yield "OFX Knobs", "Glow, Threshold turning", layout
    layout.fine = True
    yield "OFX Knobs", "Glow, Kb A held for fine", layout

    layout = color_layout()
    slots = show_effect(layout, "Gaussian Blur")
    layout.show_hdr_feedback(knob_of(slots, "Split H/V"), None, "On", 0)
    yield "OFX Knobs", "Gaussian Blur, checkbox pressed", layout

    layout = color_layout()
    slots = show_effect(layout, "Film Grain")
    layout.show_hdr_feedback(knob_of(slots, "Preset"), None, "35mm 200T", 0)
    yield "OFX Knobs", "Film Grain, Preset dropdown turned", layout

    layout = color_layout()
    show_effect(layout, "Sharpen", enabled=False)
    yield "OFX Knobs", "Sharpen switched off in Resolve", layout

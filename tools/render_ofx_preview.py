"""Render the experimental OFX Kb pages from the real layout code (needs Pillow).

    python tools/render_ofx_preview.py OUTPUT.png

Parameter values are the live probe readings from Resolve Studio 21.0.4.5 (Dec 8 2026).
"""

import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402

from element_ofx import knob_slots, parse_snapshot  # noqa: E402
import render_spread_preview  # noqa: E402
from render_spread_preview import screen  # noqa: E402

render_spread_preview.DOT = 5
from test_element_layout import ElementLayoutTests  # noqa: E402


def probe(effect, rows):
    return parse_snapshot({"effect": effect, "token": 1, "input_tick": 1, "params": [
        {"key": f"{g}/{l}" if g else l, "group": g, "label": l, "value": v, "visible": vis} for g, l, v, vis in rows]})


BLEND = ("Global Blend", "Blend", "1.000", False)
EFFECTS = [
    probe("Vignette", [("Shape", "Size", "0.500", True), ("Shape", "Anamorphism", "1.780", True),
                       ("Appearance", "Softness", "0.500", True), BLEND]),
    probe("Film Grain", [("", "Opacity", "0.800", True)] + [("Grain Params", l, v, True) for l, v in (
        ("Texture", ".704"), ("Grain Size", ".900"), ("Grain Aspect Ratio", "1"), ("Grain Strength", ".170"),
        ("Offset", ".5"), ("Symmetry", ".5"), ("Softness", ".218"), ("Saturation", "0"))] + [BLEND]),
    probe("Sharpen", [("", "Sharpen Amount", "1.800", True), ("Detail Levels", "Fine Detail Size", ".050", True),
                      ("Detail Levels", "Fine Details", "1", True), ("Detail Levels", "Medium Details", "1", True),
                      ("Detail Levels", "Large Details", "1", True), ("Chroma", "Sharpen Chroma", "1", True), BLEND]),
]


def kb_rows(binding, turned=None):
    case = ElementLayoutTests("test_ofx_bank_requires_a_deliberate_button_and_one_supported_knob")
    case.setUp()
    case.primary()
    layout = case.layout
    layout.resolve_color_action, layout.arm_ofx, layout.set_ofx_param = Mock(), Mock(), Mock()
    layout.open_bt_tool("ofx-knobs", 1)
    slots = knob_slots(binding)
    layout.bind_ofx_slots(binding.title, {i: (p.key, label) for i, (p, label) in slots.items()})
    if turned is not None:
        layout.show_hdr_feedback(turned[0], Decimal(turned[1]), "", 1.0)
    return [layout.feedback("kb", 0, row) for row in range(5)]


def main(out):
    shots = [(kb_rows(b), f"Kb  {b.effect}") for b in EFFECTS]
    shots.insert(1, (kb_rows(EFFECTS[0], (0, "0.516")), "Kb  Vignette, Size knob turning (live value)"))
    images = [screen(rows, (), caption, False) for rows, caption in shots]
    width = max(i.width for i in images)
    sheet = Image.new("RGB", (width + 32, sum(i.height + 12 for i in images) + 60), (8, 9, 12))
    pen = ImageDraw.Draw(sheet)
    pen.text((16, 14), "Experimental OFX bank. Kb A or B returns to normal grading on the same node.",
             fill=(200, 210, 230))
    y = 44
    for image in images:
        sheet.paste(image, (16, y))
        y += image.height + 12
    sheet.save(out)


if __name__ == "__main__":
    main(sys.argv[1])

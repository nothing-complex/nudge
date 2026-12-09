"""Render the experimental OFX Kb pages from the real layout code (needs Pillow).

    python tools/render_ofx_preview.py OUTPUT.png

Rows are the live readings from Resolve Studio 21.0.4.5 (Dec 8 2026) in fixture_ofx_rows.py.
"""

import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402

from element_ofx import knob_pages, page_title, parse_snapshot  # noqa: E402
from fixture_ofx_rows import LIVE_ROWS  # noqa: E402
import render_spread_preview  # noqa: E402
from render_spread_preview import screen  # noqa: E402

render_spread_preview.DOT = 5
from test_element_layout import ElementLayoutTests  # noqa: E402


def probe(effect):
    """The rows read live from Resolve Studio 21.0.4.5, as the helper reports them."""
    return parse_snapshot({"effect": effect, "token": 1, "input_tick": 1, "params": [
        {"key": f"{g}/{l}" if g else l, "group": g, "label": l, "kind": kind, "value": v, "text": text,
         "visible": not closed, "collapsed": closed}
        for g, l, kind, v, text, closed in LIVE_ROWS[effect] if kind in ("slider", "toggle", "option")]})


def kb_rows(binding, page=0, turned=None):
    case = ElementLayoutTests("test_ofx_bank_requires_a_deliberate_button_and_one_supported_knob")
    case.setUp()
    case.primary()
    layout = case.layout
    layout.resolve_color_action, layout.arm_ofx, layout.set_ofx_param = Mock(), Mock(), Mock()
    layout.open_bt_tool("ofx-knobs", 1)
    pages = knob_pages(binding)
    slots = pages[page]
    layout.bind_ofx_slots(*page_title(binding, page, len(pages)),
                          {i: (p.key, label) for i, (p, label) in slots.items()})
    if turned is not None:
        layout.show_hdr_feedback(turned[0], None, turned[1], 1.0)
    return [layout.feedback("kb", 0, row) for row in range(5)]


def main(out):
    shots = []
    for effect in LIVE_ROWS:
        binding = probe(effect)
        count = len(knob_pages(binding))
        for page in range(count):
            shots.append((kb_rows(binding, page), f"Kb  {effect}, page {page + 1} of {count}"))
    glow = probe("Glow")
    shots.insert(1, (kb_rows(probe("Gaussian Blur"), 0, (1, "On")), "Kb  Gaussian Blur, Split H/V pressed"))
    shots.append((kb_rows(probe("Film Grain"), 0, (9, "35mm 200T")), "Kb  Film Grain, Preset turned"))
    shots.append((kb_rows(glow, 0, (0, "0.766")), "Kb  Glow, Threshold turning (value)"))
    images = [screen(rows, (), caption, False) for rows, caption in shots]
    columns = 3
    width = max(i.width for i in images)
    height = max(i.height for i in images)
    rows_needed = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * (width + 16) + 16, rows_needed * (height + 12) + 60), (8, 9, 12))
    pen = ImageDraw.Draw(sheet)
    pen.text((16, 14), "OFX Knobs on Kb. Press OFX Knobs again for the next page. Knob 12 is Blend on every page. "
             "Kb A or B returns to grading on the same node.", fill=(200, 210, 230))
    for n, image in enumerate(images):
        sheet.paste(image, (16 + (n % columns) * (width + 16), 44 + (n // columns) * (height + 12)))
    sheet.save(out)


if __name__ == "__main__":
    main(sys.argv[1])

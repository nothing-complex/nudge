"""Render the panel-focus pictures from the real code to PNGs for review (needs Pillow).

    python tools/render_spread_preview.py OUTPUT_FOLDER
"""

import sys
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from element_patterns import DISPLAY_ROUTE  # noqa: E402
from element_spread import spread  # noqa: E402
from oled_font import F as FONT  # noqa: E402

DOT = 3
LIT, UNLIT = (226, 236, 255), (24, 26, 32)
LABELS = {("bt", 0): "Bt", ("mf", 0): "Mf left", ("mf", 1): "Mf right", ("tk", 0): "Tk", ("kb", 0): "Kb"}
DEFAULTS = {
    ("bt", 0): ["", "   PREV       NEXT       ADD", "", "  BYPASS     RESET      GRAB", ""],
    ("mf", 0): ["", "         MASTER OFFSET", "", "", ""],
    ("mf", 1): ["", "          PRIMARY A", "", "", ""],
    ("tk", 0): ["", "", "", "   LIFT      GAMMA      GAIN", ""],
    ("kb", 0): ["", " CONTRAST    PIVOT      SAT", "   HUE     LUM MIX  COL BOOST",
                "  LIFT M    GAMMA M    GAIN M", " SHADOWS    MIDTONE   HILIGHT"],
}


def cell(code, glyphs):
    if code < 8:
        return glyphs[code] if code < len(glyphs) else (0,) * 8
    character = chr(code & 0x7F)
    rows = FONT.get(character, FONT.get(character.upper(), (0,) * 8))
    return tuple(~row & 0x1F for row in rows) if code & 0x80 else rows


def screen(rows, glyphs, label, focus):
    width, height = (32 * 6 - 1) * DOT, (5 * 9 - 1) * DOT
    image = Image.new("RGB", (width + 16, height + 30), (8, 9, 12))
    pen = ImageDraw.Draw(image)
    for r, payload in enumerate(rows):
        for c, code in enumerate(payload):
            bits = cell(code, glyphs)
            for y in range(8):
                for x in range(5):
                    on = bits[y] & (1 << (4 - x))
                    px, py = 8 + (c * 6 + x) * DOT, 8 + (r * 9 + y) * DOT
                    pen.rectangle((px, py, px + DOT - 2, py + DOT - 2), fill=LIT if on else UNLIT)
    pen.text((8, height + 12), label, fill=(120, 126, 140))
    if focus:
        pen.rectangle((0, 0, image.width - 1, image.height - 1), outline=(90, 140, 255), width=2)
    return image


def desk(source, fields, values, source_rows, caption):
    pictures = spread(DISPLAY_ROUTE, source, fields, values)
    images = []
    for surface in DISPLAY_ROUTE:
        if surface in pictures:
            rows, glyphs = pictures[surface]
        else:
            rows = [line.encode().ljust(32)[:32] for line in (source_rows if surface[0] == source and surface == (
                source, 0 if source != "mf" else 1) else DEFAULTS[surface])]
            glyphs = ()
        images.append(screen(rows, glyphs, LABELS[surface], surface in pictures or surface[0] == source))
    width, height = images[0].size
    out = Image.new("RGB", (len(images) * (width + 10) + 30, height + 50), (14, 15, 19))
    ImageDraw.Draw(out).text((20, 12), caption, fill=(230, 232, 240), font=ImageFont.load_default(size=16))
    for index, image in enumerate(images):
        out.paste(image, (20 + index * (width + 10), 40))
    return out


SCENES = [
    ("tk", ("lift_r", "lift_g", "lift_b"), {"lift_r": D("0.045"), "lift_g": D("0.010"), "lift_b": D("-0.030")},
     ["", "", "  +0.045     +0.010    -0.030", "   LIFT      GAMMA      GAIN", ""],
     "Rolling Tk Lift: wheel, tone curve and channel bars beside it"),
    ("kb", ("contrast",), {"contrast": D("1.300"), "pivot": D("0.435")},
     ["", "  1.300      PIVOT      SAT", "   HUE     LUM MIX  COL BOOST", "  LIFT M    GAMMA M    GAIN M",
      " SHADOWS    MIDTONE   HILIGHT"], "Turning Kb Contrast: curve with pivot, then the tone ruler"),
    ("kb", ("saturation",), {"saturation": D("72.0")},
     ["", " CONTRAST    PIVOT      72.0", "   HUE     LUM MIX  COL BOOST", "  LIFT M    GAMMA M    GAIN M",
      " SHADOWS    MIDTONE   HILIGHT"], "Turning Kb Sat: one bar from grey to vivid"),
    ("kb", ("hue",), {"hue": D("56.0")},
     ["", " CONTRAST    PIVOT      SAT", "   56.0    LUM MIX  COL BOOST", "  LIFT M    GAMMA M    GAIN M",
      " SHADOWS    MIDTONE   HILIGHT"], "Turning Kb Hue: where red now sits"),
    ("mf", ("offset_r", "offset_g", "offset_b"), {"offset_r": D("26.2"), "offset_g": D("25.0"), "offset_b": D("23.9")},
     ["", "          PRIMARY A", "", "", "Offset 26.20 25.00 23.90"], "Rolling Mf Offset: wheel on the Bt, bars on the Tk"),
]


def main(argv):
    output = Path(argv[0])
    output.mkdir(parents=True, exist_ok=True)
    images = [desk(*scene) for scene in SCENES]
    sheet = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), (14, 15, 19))
    y = 0
    for image in images:
        sheet.paste(image, (0, y))
        y += image.height
    path = output / "panel-focus-from-code.png"
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main(sys.argv[1:])

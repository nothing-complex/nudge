"""Render custom-character screensavers to animated GIFs for review (needs Pillow).

    python tools/render_screensaver_preview.py OUTPUT_FOLDER [pattern ...]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw  # noqa: E402

from element_glyphs import CELL_HEIGHT, CELL_WIDTH, GLYPH_SETS, render_cell  # noqa: E402
from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS  # noqa: E402
from element_idle import SIGNATURE  # noqa: E402
from tangent_native import PANELS  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oled_font import F as FONT  # noqa: E402

DOT = 3
CELL_GAP = 1
SCREEN_GAP = 18
MARGIN = 14
LIT = (226, 236, 255)
UNLIT = (22, 24, 30)
LABELS = {("bt", 0): "Bt", ("mf", 0): "Mf left", ("mf", 1): "Mf right", ("tk", 0): "Tk", ("kb", 0): "Kb"}


def screen_size():
    return (32 * (CELL_WIDTH + CELL_GAP) - CELL_GAP) * DOT, (5 * (CELL_HEIGHT + CELL_GAP) - CELL_GAP) * DOT


def draw_frame(frame, glyphs):
    width, height = screen_size()
    image = Image.new("RGB", (MARGIN * 2 + len(DISPLAY_ROUTE) * width + (len(DISPLAY_ROUTE) - 1) * SCREEN_GAP,
                              MARGIN * 2 + height + 14), (8, 9, 12))
    pen = ImageDraw.Draw(image)
    for index, surface in enumerate(DISPLAY_ROUTE):
        left = MARGIN + index * (width + SCREEN_GAP)
        pen.text((left, MARGIN + height + 2), LABELS[surface], fill=(110, 116, 130))
        for row in range(PANELS[surface[0]].rows):
            payload = frame.get((*surface, row), b" " * 32)
            for column, code in enumerate(payload):
                cell = render_cell(code, glyphs)
                if cell is None and 33 <= code <= 126:
                    cell = FONT.get(chr(code), (0, 0, 0, 0x0E, 0x0E, 0, 0, 0))
                for y in range(CELL_HEIGHT):
                    bits = cell[y] if cell else 0
                    for x in range(CELL_WIDTH):
                        on = bits & (1 << (CELL_WIDTH - 1 - x))
                        px = left + (column * (CELL_WIDTH + CELL_GAP) + x) * DOT
                        py = MARGIN + (row * (CELL_HEIGHT + CELL_GAP) + y) * DOT
                        pen.rectangle((px, py, px + DOT - 2, py + DOT - 2), fill=LIT if on else UNLIT)
    return image


def signed(frame):
    key = (*DISPLAY_ROUTE[-1], 4)
    line = bytearray(frame.get(key, b" " * 32))
    line[-len(SIGNATURE) - 1:] = b" " + SIGNATURE
    return frame | {key: bytes(line)}


def main(argv):
    output = Path(argv[0])
    output.mkdir(parents=True, exist_ok=True)
    names = argv[1:] or [key for key, pattern in SCREENSAVER_PATTERNS.items() if pattern.glyphs]
    for name in names:
        pattern = SCREENSAVER_PATTERNS[name]
        glyphs = GLYPH_SETS[pattern.glyphs]
        frames = [draw_frame(signed(frame), glyphs) for frame in pattern.frames(DISPLAY_ROUTE, gap_frames=2)]
        path = output / f"{name}.gif"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=int(pattern.interval * 1000), loop=0)
        print(path)


if __name__ == "__main__":
    main(sys.argv[1:])

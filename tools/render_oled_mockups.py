"""Render text-mode and grid-mode screensavers across the whole desk as GIFs, using the OLED emulator.

    python tools/render_oled_mockups.py OUTPUT_FOLDER [pattern ...]

Writes one GIF per pattern plus overview.png (a still of each). Needs Pillow.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw  # noqa: E402

from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS  # noqa: E402
from oled_emulator import draw_screen, surface_levels  # noqa: E402

BACKGROUND = (21, 25, 31)


def desk(frame, scale=2, gap=12):
    screens = [draw_screen(surface_levels(frame, surface), scale) for surface in DISPLAY_ROUTE]
    image = Image.new("RGB", (sum(s.width for s in screens) + gap * (len(screens) + 1),
                              screens[0].height + 2 * gap), BACKGROUND)
    x = gap
    for screen in screens:
        image.paste(screen, (x, gap))
        x += screen.width + gap
    return image


def main(argv):
    output = Path(argv[1])
    output.mkdir(parents=True, exist_ok=True)
    names = argv[2:] or [name for name, pattern in SCREENSAVER_PATTERNS.items()
                         if pattern.glyphs is None and pattern.live is None]
    stills = []
    for name in names:
        pattern = SCREENSAVER_PATTERNS[name]
        frames = list(pattern.frames(DISPLAY_ROUTE, gap_frames=2))
        step = max(1, len(frames) // 48)
        images = [desk(frame) for frame in frames[::step]]
        images[0].save(output / f"{name}.gif", save_all=True, append_images=images[1:],
                       duration=int(pattern.interval * 1000 * step), loop=0)
        still = desk(frames[len(frames) // 3])
        card = Image.new("RGB", (still.width, still.height + 26), BACKGROUND)
        ImageDraw.Draw(card).text((12, 8), pattern.title, fill=(230, 236, 244))
        card.paste(still, (0, 26))
        stills.append(card)
    sheet = Image.new("RGB", (stills[0].width, sum(s.height for s in stills)), BACKGROUND)
    y = 0
    for still in stills:
        sheet.paste(still, (0, y))
        y += still.height
    sheet.save(output / "overview.png")


if __name__ == "__main__":
    main(sys.argv)

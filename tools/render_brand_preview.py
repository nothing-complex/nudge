"""Render "Your name on the panels" styles with the OLED emulator, for docs and sharing.

    python tools/render_brand_preview.py OUTPUT_FOLDER

Writes brand-styles.png (a balanced grid: one panel screen per style), brand-desk.png (a name flowing
across the default desk) and brand-reveal.gif (the decode reveal on the desk). Needs Pillow.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from element_brand import FRAME_SECONDS, REVEAL_FRAMES, BrandOptions, brand_frames  # noqa: E402
from element_patterns import DISPLAY_ROUTE  # noqa: E402
from oled_emulator import draw_screen, surface_levels  # noqa: E402

BACKGROUND = (15, 18, 23)
BEZEL = (28, 33, 41)
INK = (222, 234, 248)
MUTED = (125, 140, 160)
PANEL_NAMES = {"bt": "Element Bt", "mf": "Element Mf", "tk": "Element Tk", "kb": "Element Kb"}

# (style title, panel screen, options); each on a single screen, as it would sit on that panel.
TILES = (
    ("Solid", ("bt", 0), BrandOptions("GRADE", show="both", spread="every")),
    ("Junk fill", ("kb", 0), BrandOptions("COLOR", show="both", spread="every", style="junk")),
    ("On static", ("mf", 0), BrandOptions("SUITE", show="both", spread="every", style="on_static")),
    ("Inverted", ("tk", 0), BrandOptions("FILM", show="both", spread="every", style="inverted")),
    ("Shimmer", ("mf", 1), BrandOptions("LUKA", show="both", spread="every", style="shimmer")),
    ("Wide", ("bt", 0), BrandOptions("HI!", show="both", spread="every", style="wide")),
)


def font(size, bold=False):
    for name in (("Inter-SemiBold.otf" if bold else "Inter-Regular.otf"), "DejaVuSans.ttf"):
        for folder in ("/usr/share/fonts/opentype/inter/", "/usr/share/fonts/truetype/dejavu/",
                       "C:/Windows/Fonts/"):
            try:
                return ImageFont.truetype(folder + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def screen_image(frame, surface, scale):
    screen = draw_screen(surface_levels(frame, surface), scale)
    framed = Image.new("RGB", (screen.width + 2 * scale * 6, screen.height + 2 * scale * 6), BEZEL)
    framed.paste(screen, (scale * 6, scale * 6))
    return framed


def styles_grid(output, scale=3, columns=2, pad=48):
    tiles = []
    for title, surface, options in TILES:
        frames = brand_frames((surface,), options)
        frame = frames[REVEAL_FRAMES + 3]  # settled (Shimmer mid-twinkle)
        tiles.append((title, surface, screen_image(frame, surface, scale)))
    tile_w, tile_h = tiles[0][2].width, tiles[0][2].height
    caption = 46
    rows = (len(tiles) + columns - 1) // columns
    head = 120
    width = columns * tile_w + (columns + 1) * pad
    height = head + rows * (tile_h + caption) + (rows + 1) * pad - pad // 2
    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.text((pad, 40), "Your name on the panels", fill=INK, font=font(40, True))
    draw.text((pad, 92), "Nudge 1.3.2 · six styles, each on its own panel screen", fill=MUTED, font=font(22))
    for number, (title, surface, picture) in enumerate(tiles):
        column, row = number % columns, number // columns
        x = pad + column * (tile_w + pad)
        y = head + pad // 2 + row * (tile_h + caption + pad)
        draw.text((x, y), title, fill=INK, font=font(24, True))
        label = PANEL_NAMES[surface[0]] + (" (right)" if surface == ("mf", 1) else " (left)" if surface == ("mf", 0) else "")
        draw.text((x + tile_w, y + 4), label, fill=MUTED, font=font(19), anchor="ra")
        image.paste(picture, (x, y + caption))
    image.save(output / "brand-styles.png")
    return image.size


def desk(frame, scale=2, gap=14):
    screens = [screen_image(frame, surface, scale) for surface in DISPLAY_ROUTE]
    image = Image.new("RGB", (sum(s.width for s in screens) + gap * (len(screens) + 1),
                              screens[0].height + 2 * gap), BACKGROUND)
    x = gap
    for screen in screens:
        image.paste(screen, (x, gap))
        x += screen.width + gap
    return image


def desk_pictures(output):
    options = BrandOptions("KAUZLARIC COLOUR", "client session", show="both")
    frames = brand_frames(DISPLAY_ROUTE, options)
    desk(frames[-1]).save(output / "brand-desk.png")
    images = [desk(frame) for frame in frames[:REVEAL_FRAMES + 1]]
    durations = [int(FRAME_SECONDS * 1000)] * (len(images) - 1) + [2400]
    images[0].save(output / "brand-reveal.gif", save_all=True, append_images=images[1:], duration=durations, loop=0)


def main(argv):
    output = Path(argv[1])
    output.mkdir(parents=True, exist_ok=True)
    print("brand-styles.png", styles_grid(output))
    desk_pictures(output)


if __name__ == "__main__":
    main(sys.argv)

"""Draw Element OLED frames as the panels show them, for Settings previews and mockups.

Text mode: 5 rows of 32 cells, 8x13 dots each. Codes 0x20-0x7E are ASCII (drawn here with
Pillow's built-in font as a stand-in), 0x80-0xFF are the same characters inverted, and
0x00-0x1F and 0x7F are fixed speckled patterns traced from photos of the panels.
Grid mode: the firmware's 3x3 cells with dotted dividers and pixel meters (approximate geometry).
Needs Pillow.
"""

from PIL import Image, ImageDraw, ImageFont

from element_patterns import is_grid_row

WIDTH, HEIGHT = 256, 65
CELL_W, CELL_H = 8, 13
GRID_X = (0, 85, 170, 256)
GRID_Y = (0, 16, 32, 48)

# Traced from photos of the code chart (Dec 2026). Each glyph is 13 rows, leftmost dot in bit 7.
JUNK = {
    0x00: bytes.fromhex("04060407030705070705000500"),
    0x01: bytes.fromhex("0b3fd2792ea7f2feca9c929612"),
    0x02: bytes.fromhex("074b6481daf5e8ab2b333fcbc5"),
    0x03: bytes.fromhex("859b5e9c1e5ef47ac77e695e12"),
    0x04: bytes.fromhex("56a96cf0af24114a0a84d2de89"),
    0x05: bytes.fromhex("b3f358c958d334c5533f4f8fdf"),
    0x06: bytes.fromhex("e4cf2f7f87367eb378f9e0e75d"),
    0x07: bytes.fromhex("0d9fe1e61dcf3d191cc97ba328"),
    0x08: bytes.fromhex("69e94f3f26ab8dcfaf5f1fdfef"),
    0x09: bytes.fromhex("a0faf9fdfcff7e7c65e0fc3983"),
    0x0A: bytes.fromhex("01879f3f1d7f7b7f1f1271f5f4"),
    0x0B: bytes.fromhex("c0fdf8fec6aefefe371f1fbfbd"),
    0x0C: bytes.fromhex("005527df5fffffefe6f77f6e6e"),
    0x0D: bytes.fromhex("80d159fe1cfeffc76fa4b7e7fe"),
    0x0E: bytes.fromhex("00c2016c8437368009f9ffb6ff"),
    0x0F: bytes.fromhex("008d8cc551f99ff7ffffff37f4"),
    0x10: bytes.fromhex("008003bfbf8ff7efa76fa74a00"),
    0x11: bytes.fromhex("0000f7ef00d8fe079970777600"),
    0x12: bytes.fromhex("0000f878777f3fbfcf0fa74a00"),
    0x13: bytes.fromhex("0000f76ff8c0fdd4007039c400"),
    0x14: bytes.fromhex("0000fdcffdfffdcf3ddbc0c700"),
    0x15: bytes.fromhex("0000f078fdffc60fdffb77ff00"),
    0x16: bytes.fromhex("00002d79b37ffcc5fcfd8cff00"),
    0x17: bytes.fromhex("0000fcc59cd5c43b8405737b00"),
    0x18: bytes.fromhex("0000913dd32553255325cd7900"),
    0x19: bytes.fromhex("0000b3ffaf79b37fe038b3bb00"),
    0x1A: bytes.fromhex("0000eefcfbbfb0bc3b3bbb3b00"),
    0x1B: bytes.fromhex("00003a0dc083021df8bce1be00"),
    0x1C: bytes.fromhex("000002c296c2019c191dd99500"),
    0x1D: bytes.fromhex("00001c9e1ccf2f03e99be99b00"),
    0x1E: bytes.fromhex("0000f4c92ef08ceef7fef6c100"),
    0x1F: bytes.fromhex("0000ff4f0e0f100e2ece0e6e00"),
    0x7F: bytes.fromhex("00000074e4ccfcfcdcec7cfc9c"),
}

_font = None
_cache = {}


def glyph(code):
    """Return 13 rows of 8 booleans for one text-mode character code."""
    global _font
    if code in _cache:
        return _cache[code]
    base, inverse = code & 0x7F, bool(code & 0x80)
    if base in JUNK:
        rows = [[bool(byte >> (7 - x) & 1) for x in range(CELL_W)] for byte in JUNK[base]]
    else:
        _font = _font or ImageFont.load_default()
        image = Image.new("L", (CELL_W, CELL_H), 0)
        ImageDraw.Draw(image).text((1, 1), chr(base), fill=255, font=_font)
        rows = [[image.getpixel((x, y)) > 100 for x in range(CELL_W)] for y in range(CELL_H)]
    if inverse:
        rows = [[not dot for dot in row] for row in rows]
    _cache[code] = rows
    return rows


def text_levels(rows):
    """Brightness 0-1 for every dot of a text-mode screen given its row payloads."""
    levels = [[0.0] * WIDTH for _ in range(HEIGHT)]
    for r, payload in enumerate(rows):
        for c, code in enumerate(payload[:32]):
            for y, line in enumerate(glyph(code)):
                for x, dot in enumerate(line):
                    if dot:
                        levels[r * CELL_H + y][c * CELL_W + x] = 1.0
    return levels


def grid_levels(cells, ruler=None):
    """Brightness for a grid-mode screen. cells maps 0-8 to ("meter", attr, a, b) or ("text", attr, text)."""
    levels = [[0.0] * WIDTH for _ in range(HEIGHT)]
    if ruler is not None:
        for x in range(0, WIDTH, 2):
            levels[52][x] = 0.8
        for x in (0, WIDTH // 2, WIDTH - 1):
            for y in range(48, 57):
                levels[y][x] = 0.8
        font = ImageFont.load_default()
        for line, (text, _) in ruler.items():
            image = Image.new("L", (WIDTH, 16), 0)
            ImageDraw.Draw(image).text((4, 2), text.decode("ascii"), fill=255, font=font)
            for y in range(14):
                for x in range(WIDTH):
                    if image.getpixel((x, y)) > 100:
                        levels[line * 15 + y][x] = 1.0
        return levels
    for y in GRID_Y[1:]:
        for x in range(0, WIDTH, 2):
            levels[y - 1][x] = 0.6
    for x in GRID_X[1:3]:
        for y in range(0, 62, 2):
            levels[y][x] = 0.6
    for cell, payload in cells.items():
        r, c = divmod(cell, 3)
        x0, x1 = GRID_X[c] + 3, GRID_X[c + 1] - 4
        y0, y1 = GRID_Y[r] + 2, GRID_Y[r + 1] - 4
        kind, attr = payload[0], payload[1]
        grey = 0.45 if attr & 0x02 else 1.0
        if attr & 0x04:
            for y in range(GRID_Y[r], GRID_Y[r] + 2):
                for x in range(GRID_X[c] + 1, GRID_X[c] + 3):
                    levels[y][x] = 1.0
        if kind == "meter":
            for x in range(x0, x1 + 1):
                levels[y0][x] = levels[y1][x] = 1.0
            for y in range(y0, y1 + 1):
                levels[y][x0] = levels[y][x1] = 1.0
            for y in range(y0 + 2, y1 - 1):
                for x in range(x0 + 2, x1 - 1):
                    if (x + y) % 2 == 0:
                        levels[y][x] = 0.3
            low, high = sorted(payload[2:4])
            span = x1 - x0 - 4
            first, last = x0 + 2 + int(span * low / 100), x0 + 2 + int(span * high / 100)
            for y in range(y0 + 2, y1 - 1):
                for x in range(first, last + 1):
                    levels[y][x] = grey
            tick = x0 + 2 + int(span * payload[3] / 100)
            for y in range(y0 - 1, y1 + 2):
                levels[y][min(tick, WIDTH - 1)] = 1.0
        else:
            font = ImageFont.load_default()
            image = Image.new("L", (x1 - x0, 14), 0)
            ImageDraw.Draw(image).text((2, 1), payload[2].decode("ascii"), fill=255, font=font)
            for y in range(14):
                for x in range(x1 - x0):
                    if image.getpixel((x, y)) > 100:
                        levels[y0 + y - 1][x0 + x] = 1.0
                    elif attr & 0x02:
                        levels[y0 + y - 1][x0 + x] = max(levels[y0 + y - 1][x0 + x], 0.35)
    return levels


def surface_levels(frame, surface):
    """Brightness for one screen of a pattern frame, in whichever mode the frame puts its panel."""
    name, display = surface
    grid = {row: payload for (panel, screen, row), payload in frame.items() if panel == name and is_grid_row(row)}
    if grid:
        if name == "mf" and display == 1:
            return grid_levels({}, {row[1]: payload for row, payload in grid.items() if row[0] == "ruler"})
        return grid_levels({row[1]: payload for row, payload in grid.items() if row[0] == "cell"})
    return text_levels([frame.get((name, display, row), b" " * 32) for row in range(5)])


def draw_screen(levels, scale=2, *, background=(7, 9, 13), ink=(222, 234, 248), off=(16, 20, 27), gap=1):
    """Render dots as small squares with a hairline gap (gap=0 for solid dots that scale down cleanly)."""
    image = Image.new("RGB", (WIDTH * scale, HEIGHT * scale), background)
    draw = ImageDraw.Draw(image)
    for y, line in enumerate(levels):
        for x, level in enumerate(line):
            colour = off if level <= 0 else tuple(int(o + (i - o) * level) for o, i in zip(off, ink))
            if scale == 1:
                image.putpixel((x, y), colour)
            else:
                draw.rectangle((x * scale, y * scale, x * scale + scale - 1 - gap, y * scale + scale - 1 - gap), fill=colour)
    return image

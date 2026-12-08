"""Custom 5x8 character sets and pixel-resolution drawing for the Element OLEDs.

Each Element cell is 5 dots wide and 8 dots tall. A screen has 5 rows of 32 cells,
so the bar and trace sets give 40 vertical levels per column, and the horizontal
set gives 160 steps across a row. A set is uploaded to each panel's eight custom
slots before a pattern that uses it starts.
"""

from math import floor

CELL_WIDTH = 5
CELL_HEIGHT = 8
SLOTS = 8
# A row byte from 0x00 to 0x07 shows the custom character stored in that slot.
SLOT_CODE_BASE = 0x00
FULL = 0xA0  # Inverse space lights the whole cell without using a slot.
EMPTY = 0x20
FULL_ROW = (1 << CELL_WIDTH) - 1
# Live check on Dec 8 2026: Element panels accept the Wave-style definition command without error but
# keep showing their built-in characters for row bytes 0x00 to 0x07. Until a working command is found,
# everything drawn with custom characters stays hidden and Nudge falls back to text-only visuals.
CUSTOM_GLYPHS_WORK = False


def bitmap(rows):
    """Encode eight strings of '#' and '.' as top-to-bottom 5-bit rows, leftmost dot in bit 4."""
    if len(rows) != CELL_HEIGHT or any(len(row) != CELL_WIDTH for row in rows):
        raise ValueError("A custom character needs eight rows of five dots")
    return tuple(int(row.replace("#", "1").replace(".", "0"), 2) for row in rows)


def _bars():
    # Slot k lights the bottom k + 1 dot rows. Eight lit rows use FULL instead of a slot.
    return tuple(tuple(FULL_ROW if row >= CELL_HEIGHT - height else 0 for row in range(CELL_HEIGHT))
                 for height in range(1, SLOTS)) + (bitmap((".....",) * 7 + ("#.#.#",)),)


def _trace():
    # Slot k lights one dot row, k rows up from the bottom.
    return tuple(tuple(FULL_ROW if row == CELL_HEIGHT - 1 - level else 0 for row in range(CELL_HEIGHT))
                 for level in range(SLOTS))


def _fill():
    # Slots 0 to 3 light the left one to four dot columns. Slots 4 to 7 hold a scale tick and markers.
    columns = tuple(tuple(((FULL_ROW << (CELL_WIDTH - width)) & FULL_ROW) for _ in range(CELL_HEIGHT))
                    for width in range(1, CELL_WIDTH))
    marks = (
        bitmap(("..#..",) * 8),                                                   # 4: needle
        bitmap((".....", ".....", ".....", ".....", ".....", ".....", "..#..", "..#..")),  # 5: tick
        bitmap(("#####", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#####")),  # 6: box
        bitmap((".....", "..#..", ".###.", "#####", "#####", ".###.", "..#..", ".....")),  # 7: diamond
    )
    return columns + marks


def _hang():
    # Slot k lights the top k + 1 dot rows, for curtains hanging from the top of a screen.
    return tuple(tuple(reversed(rows)) for rows in _bars()[:SLOTS - 1]) + (bitmap(("#.#.#",) + (".....",) * 7),)


# An ordered dither threshold for each dot of a 5x8 cell, from 0 to 63.
_BAYER = (
    (0, 32, 8, 40, 2), (48, 16, 56, 24, 50), (12, 44, 4, 36, 14), (60, 28, 52, 20, 62),
    (3, 35, 11, 43, 1), (51, 19, 59, 27, 49), (15, 47, 7, 39, 13), (63, 31, 55, 23, 61),
)


def _shade():
    # Slot k lights (k + 1) eighths of the dots in an even dither, so space, slots 0 to 6 and a full
    # cell give nine grey levels. Slot 7 is a single centre dot for sparkles.
    levels = tuple(tuple(sum(1 << (CELL_WIDTH - 1 - x) for x in range(CELL_WIDTH) if _BAYER[y][x] < (k + 1) * 8)
                         for y in range(CELL_HEIGHT)) for k in range(SLOTS - 1))
    return levels + (bitmap((".....",) * 3 + ("..#..",) + (".....",) * 4),)


def _drops():
    # Slot k lights one centre dot on dot row k, top first, so a point can move eight steps per cell.
    return tuple(tuple(0b00100 if row == level else 0 for row in range(CELL_HEIGHT)) for level in range(SLOTS))


def _halves():
    # A cell split into a top and a bottom pixel, plus a small ball in either half and a few markers.
    return (
        bitmap(("#####",) * 4 + (".....",) * 4),                                            # 0: top half
        bitmap((".....",) * 4 + ("#####",) * 4),                                            # 1: bottom half
        bitmap((".###.", "#####", "#####", ".###.") + (".....",) * 4),                       # 2: ball, top
        bitmap((".....",) * 4 + (".###.", "#####", "#####", ".###.")),                       # 3: ball, bottom
        bitmap((".....", "..#..", ".###.", "#####", ".###.", "..#..", ".....", ".....")),  # 4: diamond
        bitmap(("#####",) * 4 + (".###.", "#####", "#####", ".###.")),                       # 5: top half, ball below
        bitmap((".###.", "#####", "#####", ".###.") + ("#####",) * 4),                       # 6: ball above, bottom half
        bitmap(("..#..",) * 8),                                                              # 7: thin rule
    )


GLYPH_SETS = {
    "bars": _bars(),
    "trace": _trace(),
    "fill": _fill(),
    "hang": _hang(),
    "shade": _shade(),
    "drops": _drops(),
    "halves": _halves(),
}

TOP, BOTTOM, BALL_TOP, BALL_BOTTOM, DIAMOND, TOP_BALL_BELOW, BALL_ABOVE_BOTTOM, RULE = range(SLOTS)


def slot(index):
    if not 0 <= index < SLOTS:
        raise ValueError("Custom character slots run from 0 to 7")
    return SLOT_CODE_BASE + index


def bar_cell(level):
    """Return the code for a cell filled from the bottom with 0 to 8 dot rows."""
    level = max(0, min(CELL_HEIGHT, level))
    if level == 0:
        return EMPTY
    return FULL if level == CELL_HEIGHT else slot(level - 1)


def column_bars(heights, rows=5):
    """Draw one bar per cell column. Heights run from 0 to 1 of the full screen height."""
    dots = rows * CELL_HEIGHT
    lines = [bytearray(b" " * len(heights)) for _ in range(rows)]
    for column, height in enumerate(heights):
        lit = round(max(0.0, min(1.0, height)) * dots)
        for row in range(rows):
            # Row 0 is the top line of the screen.
            floor_dots = (rows - 1 - row) * CELL_HEIGHT
            lines[row][column] = bar_cell(lit - floor_dots)
    return [bytes(line) for line in lines]


def trace_cell(level):
    return slot(level)


def column_trace(values, rows=5):
    """Draw a one-dot line through each cell column. Values run from 0 at the bottom to 1 at the top."""
    dots = rows * CELL_HEIGHT
    lines = [bytearray(b" " * len(values)) for _ in range(rows)]
    for column, value in enumerate(values):
        if value is None:
            continue
        position = min(dots - 1, max(0, floor(max(0.0, min(1.0, value)) * dots)))
        row = rows - 1 - position // CELL_HEIGHT
        lines[row][column] = trace_cell(position % CELL_HEIGHT)
    return [bytes(line) for line in lines]


def fill_row(fraction, width=32):
    """Fill a row from the left with 0 to width * 5 dot columns."""
    lit = round(max(0.0, min(1.0, fraction)) * width * CELL_WIDTH)
    whole, part = divmod(lit, CELL_WIDTH)
    cells = bytes([FULL]) * whole
    if part and whole < width:
        cells += bytes([slot(part - 1)])
    return cells.ljust(width, b" ")[:width]


def render_cell(code, glyphs):
    """Return the eight 5-bit dot rows a cell shows, for previews and tests."""
    if SLOT_CODE_BASE <= code < SLOT_CODE_BASE + SLOTS:
        return glyphs[code - SLOT_CODE_BASE]
    if code == FULL:
        return (FULL_ROW,) * CELL_HEIGHT
    return None


def column_hang(heights, rows=5):
    """Draw curtains hanging from the top, one per cell column. Heights run from 0 to 1."""
    return list(reversed(column_bars(heights, rows)))


def shade_cell(level):
    """Return a cell lit from 0 (dark) to 8 (full) in even dither steps."""
    level = max(0, min(8, int(level)))
    if level == 0:
        return EMPTY
    return FULL if level == 8 else slot(level - 1)


def half_rows(pixels, rows=5, ball=None):
    """Turn a grid of rows * 2 by width on/off pixels into cell rows of half blocks.

    ``ball`` is an optional (column, pixel row) drawn as a small round ball in that half cell.
    """
    lines = []
    for row in range(rows):
        top, bottom = pixels[2 * row], pixels[2 * row + 1]
        line = bytearray(EMPTY if not (a or b) else FULL if a and b else slot(TOP if a else BOTTOM)
                         for a, b in zip(top, bottom))
        if ball is not None and ball[1] // 2 == row:
            column = ball[0]
            if 0 <= column < len(line):
                upper = ball[1] % 2 == 0
                other = bottom[column] if upper else top[column]
                if upper:
                    line[column] = slot(BALL_ABOVE_BOTTOM if other else BALL_TOP)
                else:
                    line[column] = slot(TOP_BALL_BELOW if other else BALL_BOTTOM)
        lines.append(bytes(line))
    return lines

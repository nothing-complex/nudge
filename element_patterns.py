"""OLED patterns shared by the standalone preview and Nudge's display settings."""

from collections import deque
from dataclasses import dataclass
from functools import partial
from itertools import chain, count
from math import cos, hypot, sin, tau
from random import Random
from typing import Callable

from element_glyphs import (
    CUSTOM_GLYPHS_WORK,
    CELL_HEIGHT, CELL_WIDTH, DIAMOND, FULL, RULE, column_bars, column_hang, column_trace, fill_row, half_rows,
    shade_cell, slot,
)
from tangent_native import PANELS


# Follow the physical placement from left to right, including both Mf screens.
DISPLAY_ROUTE = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))


def desk_route(order="bt,mf,tk,kb"):
    """The screens from left to right for a desk order such as "bt,mf,tk,kb". The Mf has two."""
    names = [name for name in str(order).split(",") if name in PANELS]
    if sorted(names) != sorted({name for name, _ in DISPLAY_ROUTE}):
        return DISPLAY_ROUTE
    return tuple(surface for name in names for surface in DISPLAY_ROUTE if surface[0] == name)
SQUARE_FRAME_SECONDS = 0.1
SQUARE_STRIDE = 4
SQUARE = b"\xa0"  # A single inverse space lights one display cell.
GAP_FRAMES = 3
# The Tk's screen sits in the middle of a wide panel, so either side of it is a longer jump.
# Kept for the default desk; use is_wide_gap for any desk order.
WIDE_GAPS = {(("mf", 1), ("tk", 0)), (("tk", 0), ("kb", 0))}


def is_wide_gap(previous, surface):
    """Whether the step between two neighbouring screens crosses the wide gap beside the Tk."""
    if previous is None or surface is None or previous[0] == surface[0]:
        return False
    return "tk" in (previous[0], surface[0])


def travel_path(surfaces, gap_frames=GAP_FRAMES):
    path = []
    previous = None
    for surface in surfaces:
        if is_wide_gap(previous, surface):
            path.extend([None] * gap_frames)
        name, display = surface
        panel = PANELS[name]
        path.extend((name, display, panel.rows // 2, column)
                    for column in range(1, panel.columns, SQUARE_STRIDE))
        previous = surface
    return path


def square_frames(surfaces, *, gap_frames=GAP_FRAMES, startup=False):
    """Cross the desk once on startup, with a round trip when idle."""
    path = travel_path(surfaces, gap_frames)
    for cell in chain(path, () if startup else path[-2:0:-1]):
        if cell is None:
            yield {}
        else:
            name, display, row, column = cell
            yield {(name, display, row): (b" " * column + SQUARE).ljust(PANELS[name].columns)}


FRAME_SECONDS = 0.14
CODE_FRAME_SECONDS = 0.12
MIN_FRAME_SECONDS = 0.085
CODE_SETTLE_SECONDS = 0.72
ROW = 2
WIDTH = 32
BLANK = b" " * WIDTH
CODE_GLYPHS = b"0123456789ABCDEF<>:;+=/?!"


def panel_gap(previous, surface, gap_frames):
    if previous is None:
        return 0
    return gap_frames if is_wide_gap(previous, surface) else 1


def travel(surfaces, gap_frames=2):
    path = []
    previous = None
    for surface in surfaces:
        path.extend([None] * panel_gap(previous, surface, gap_frames))
        path.extend((surface, column) for column in range(0, WIDTH, 4))
        previous = surface
    return path


def sweep(surfaces, *, gap_frames=2):
    """A pair of equal lights moves as one signal from left to right."""
    for position in travel(surfaces, gap_frames):
        yield [] if position is None else [(position[0], position[1], SQUARE * 2 + b" " + SQUARE * 2)]


def split(surfaces, *, gap_frames=2):
    """Two lights split from the centre, reach the ends and come back together."""
    path = travel(surfaces, gap_frames)
    center = (len(path) - 1) // 2
    for distance in (*range(center + 1), *range(center - 1, -1, -1)):
        points = path[center - distance], path[len(path) - 1 - center + distance]
        marks = []
        for point in points:
            if point is not None:
                surface, column = point
                marks.append((surface, column, SQUARE * 2))
        yield marks


def shutters(surfaces, *, gap_frames=2):
    """Each screen opens a dark slit across a bright bar before handing it on."""
    previous = None
    for surface in surfaces:
        for _ in range(panel_gap(previous, surface, gap_frames)):
            yield []
        for half_gap in (0, 3, 6, 9, 12, 9, 6, 3, 0):
            wings = SQUARE * (12 - half_gap)
            yield [(surface, 4, wings + b" " * (2 * half_gap) + wings)]
        previous = surface


def pass_screens(surfaces, draw, gap_frames=2):
    previous = None
    for surface in surfaces:
        for _ in range(panel_gap(previous, surface, gap_frames)):
            yield []
        yield from draw(surface)
        previous = surface


PATTERNS = {
    "Signal sweep": sweep,
    "Split pulse": split,
    "Shutters": shutters,
}


def render(marks, surfaces=DISPLAY_ROUTE):
    rows = {surface: bytearray(BLANK) for surface in surfaces}
    for surface, column, glyphs in marks:
        part = glyphs[:WIDTH - column]
        rows[surface][column:column + len(part)] = part
    return {(*surface, ROW): bytes(payload) for surface, payload in rows.items()}


def single_row_frames(marks, surfaces=DISPLAY_ROUTE):
    """Complete each changed row on its own beat, including at a handoff."""
    current = render([], surfaces)
    for drawing in chain(marks, ([],)):
        desired = render(drawing, surfaces)
        changed = [key for key, payload in desired.items() if payload != current[key]]
        if not changed:
            yield current.copy()
        # Clear the old screen before drawing the same shape on the next one.
        for key in sorted(changed, key=lambda key: desired[key] != BLANK):
            current[key] = desired[key]
            yield current.copy()


def rain_drop(rng, rows, start_row, column):
    """Move a highlight down one column, leaving new text behind it."""
    for row in range(start_row, rows):
        glyph = rng.choice(CODE_GLYPHS)
        yield row, column, glyph | 0x80
        if row > start_row:
            yield row - 1, column, previous_glyph
        previous_glyph = glyph
    yield rows - 1, column, previous_glyph


def rain_updates(rng, rows, slots):
    # Times are measured in desk-wide beats. Mf gets one slot per screen every two beats.
    starts = {
        rng.randrange(0, 4) // slots: 0,
        rng.randrange(5, 19) // slots: rng.randrange(rows - 1),
        rng.randrange(28, 45) // slots: 0,
        rng.randrange(49, 66) // slots: rng.randrange(rows - 1),
    }
    columns = iter(rng.sample(range(1, WIDTH - 1), len(starts)))
    active = deque()
    for beat in count():
        if beat in starts:
            active.append(deque(rain_drop(rng, rows, starts.pop(beat), next(columns))))
        if active:
            drop = active.popleft()
            update = drop.popleft()
            if drop:
                active.append(drop)
            yield update
        elif starts:
            yield None
        else:
            return


def code_rain(surfaces=DISPLAY_ROUTE, *, background=None, settle_frames=6, seed=31):
    """Play sparse descending streams over a screenful of characters."""
    # Replay the same drops when comparing whole-row and changed-character writes.
    rng = Random(seed)
    frame = background.copy() if background is not None else {
        (*surface, row): bytes(rng.choices(CODE_GLYPHS, k=WIDTH))
        for surface in surfaces for row in range(PANELS[surface[0]].rows)
    }
    for _ in range(settle_frames):
        yield frame.copy()

    streams = {}
    length = 0
    for name, display in surfaces:
        slots = PANELS[name].displays
        updates = list(rain_updates(rng, PANELS[name].rows, slots))
        streams[name, display] = slots, iter(updates)
        length = max(length, len(updates) * slots)

    for beat in range(length):
        for (name, display), (slots, stream) in streams.items():
            if beat % slots == display and (update := next(stream, None)) is not None:
                row, column, glyph = update
                key = (name, display, row)
                line = bytearray(frame[key])
                line[column] = glyph
                frame[key] = bytes(line)
        yield frame.copy()
    for _ in range(3):
        yield frame.copy()


def cipher_rail(surfaces, *, gap_frames=2):
    """Keep the brackets steady and replace just one character per beat."""
    def decode(surface):
        screen = surfaces.index(surface)
        for station, column in enumerate((1, 12, 22)):
            text = bytearray(b"[>------]")
            yield [(surface, column, bytes(text))]
            for beat, slot in enumerate((2, 5, 3, 7, 1, 6, 4)):
                value = CODE_GLYPHS[(screen * 11 + station * 5 + beat * 3) % len(CODE_GLYPHS)]
                if beat in (3, 6) or value == text[slot]:
                    value |= 0x80
                text[slot] = value
                yield [(surface, column, bytes(text))]

    return pass_screens(surfaces, decode, gap_frames)


def glyph_relay(surfaces, *, gap_frames=2):
    """A short stream of glyphs travels back across all five screens."""
    for step, position in enumerate(reversed(travel(surfaces, gap_frames))):
        if position is None:
            yield []
        else:
            surface, column = position
            glyph = CODE_GLYPHS[step % len(CODE_GLYPHS)] | 0x80
            tail = bytes(CODE_GLYPHS[(step * 3 + i * 5) % len(CODE_GLYPHS)] for i in range(5))
            yield [(surface, column, bytes([glyph]) + b":" + tail)]


def geometric_frames(drawing, surfaces, *, gap_frames):
    return (render(marks, surfaces) for marks in drawing(surfaces, gap_frames=gap_frames))


def code_frames(drawing, surfaces, *, gap_frames):
    return single_row_frames(drawing(surfaces, gap_frames=gap_frames), surfaces)



def is_grid_row(row):
    """Grid cells and Mf ruler lines are queued under ("cell", n) and ("ruler", n) instead of a row number."""
    return isinstance(row, tuple) and row[0] in ("cell", "ruler")


@dataclass(frozen=True)
class ScreensaverPattern:
    title: str
    interval: float
    frames: Callable
    partial_rows: bool = False
    glyphs: str | None = None
    # A live pattern is drawn from the wall clock on every frame instead of from a loop.
    live: Callable | None = None




# Custom-character patterns. Each frame fills every row of every screen, and the
# glyph set named by the pattern is uploaded to each display's eight slots first.
GLYPH_FRAME_SECONDS = 0.12
PANEL_GAP_COLUMNS = 3
WIDE_GAP_COLUMNS = 10


def desk_columns(surfaces):
    """Place every cell column on one continuous desk axis, leaving room for the gaps between panels."""
    columns = []
    x = 0
    previous = None
    for surface in surfaces:
        if previous is not None:
            x += WIDE_GAP_COLUMNS if is_wide_gap(previous, surface) else PANEL_GAP_COLUMNS
        columns.append((surface, [x + column for column in range(WIDTH)]))
        x += WIDTH
        previous = surface
    return columns, x


def screens_from_columns(surfaces, draw):
    """Turn per-screen row lists into a frame keyed by panel, display and row."""
    frame = {}
    for surface, rows in draw:
        name, display = surface
        for row, payload in enumerate(rows):
            frame[name, display, row] = payload
    return frame


def tide(surfaces, *, gap_frames=2, steps=72):
    """A filled swell rolls across the desk, 40 dots high on every screen."""
    columns, span = desk_columns(surfaces)
    for step in range(steps):
        phase = step / steps
        yield screens_from_columns(surfaces, (
            (surface, column_bars([
                0.42 + 0.26 * sin(tau * (x / 46 - phase)) + 0.1 * sin(tau * (x / 17 + 2 * phase))
                for x in xs
            ], PANELS[surface[0]].rows)) for surface, xs in columns))


def spectrum(surfaces, *, gap_frames=2, steps=60, seed=7):
    """Sixteen bars per screen rise and fall like an analyser, with slow peaks."""
    rng = Random(seed)
    bands = {surface: [rng.random() for _ in range(WIDTH // 2)] for surface in surfaces}
    targets = {surface: list(levels) for surface, levels in bands.items()}
    for step in range(steps):
        frame_rows = []
        for screen, surface in enumerate(surfaces):
            levels, goal = bands[surface], targets[surface]
            for band in range(len(levels)):
                if step % 6 == (band + screen) % 6:
                    # Lower bands carry more energy, as music usually does.
                    goal[band] = rng.random() * (1.0 - 0.45 * band / len(levels)) + 0.05
                levels[band] += (goal[band] - levels[band]) * (0.55 if goal[band] > levels[band] else 0.25)
            heights = [levels[column // 2] if column % 2 == 0 else 0.0 for column in range(WIDTH)]
            frame_rows.append((surface, column_bars(heights, PANELS[surface[0]].rows)))
        yield screens_from_columns(surfaces, frame_rows)


def scope(surfaces, *, gap_frames=2, steps=80):
    """A one-dot oscilloscope trace that drifts between two frequencies across the desk."""
    columns, span = desk_columns(surfaces)
    for step in range(steps):
        phase = step / steps
        mix = 0.5 - 0.5 * cos(tau * phase)
        yield screens_from_columns(surfaces, (
            (surface, column_trace([
                0.5 + 0.38 * ((1 - mix) * sin(tau * (x / 32 - 2 * phase)) + mix * sin(tau * (x / 13 + phase)))
                for x in xs
            ], PANELS[surface[0]].rows)) for surface, xs in columns))


def meters(surfaces, *, gap_frames=2, steps=60, seed=11):
    """Every row becomes a level meter with a falling peak needle, 160 dots across."""
    rng = Random(seed)
    rows = [(surface, row) for surface in surfaces for row in range(PANELS[surface[0]].rows)]
    level = {key: rng.random() * 0.6 for key in rows}
    peak = dict(level)
    for step in range(steps):
        frame = {}
        for index, (surface, row) in enumerate(rows):
            key = surface, row
            target = 0.25 + 0.6 * abs(sin(tau * (step / 24 + index * 0.13))) * (0.7 + 0.3 * rng.random())
            level[key] += (target - level[key]) * 0.5
            peak[key] = max(level[key], peak[key] - 0.025)
            line = bytearray(fill_row(level[key]))
            needle = min(WIDTH - 1, round(peak[key] * WIDTH * CELL_WIDTH) // CELL_WIDTH)
            if line[needle] == 0x20:
                line[needle] = slot(4)
            frame[(*surface, row)] = bytes(line)
        yield frame


def glyph_frames(drawing, surfaces, *, gap_frames):
    return drawing(surfaces, gap_frames=gap_frames)


# More custom-character patterns. Each one names the glyph set it needs, and none needs more
# than the eight slots a display holds.

def screen_rows(surface):
    return PANELS[surface[0]].rows


def blank_screen(surface):
    return [bytearray(b" " * WIDTH) for _ in range(screen_rows(surface))]


def frame_from(screens):
    return {(*surface, row): bytes(line) for surface, lines in screens.items() for row, line in enumerate(lines)}


def desk_screens(surfaces):
    """Map a desk column to the screen and cell column that show it."""
    columns, span = desk_columns(surfaces)
    where = {x: (surface, column) for surface, xs in columns for column, x in enumerate(xs)}
    return columns, span, where


def plasma(surfaces, *, gap_frames=2, steps=90):
    """A slow dithered plasma that flows across the whole desk in nine shades."""
    columns, span = desk_columns(surfaces)
    for step in range(steps):
        t = tau * step / steps
        screens = {}
        for surface, xs in columns:
            lines = blank_screen(surface)
            for row in range(len(lines)):
                y = row * 1.6
                for column, x in enumerate(xs):
                    v = (sin(x / 9 + t) + sin(y / 2.2 - 2 * t) + sin((x + 3 * y) / 13 + t)
                         + sin(hypot(x - span / 2, 4 * y - 8) / 7 - 2 * t))
                    # Most of the field stays dark, so the bright folds read as shapes.
                    lines[row][column] = shade_cell(round(max(0.0, (v + 1.2) / 5.2) ** 1.6 * 8))
            screens[surface] = lines
        yield frame_from(screens)


def drizzle(surfaces, *, gap_frames=2, steps=120, seed=5):
    """Single drops fall dot by dot down every screen and splash where they land."""
    rng = Random(seed)
    drops = []
    for step in range(steps):
        if step < steps - 12:
            for _ in range(2 if rng.random() < 0.6 else 1):
                surface = rng.choice(surfaces)
                drops.append([surface, rng.randrange(1, WIDTH - 1), -rng.randrange(0, 6), rng.choice((2, 3, 3, 4)), 0])
        screens = {surface: blank_screen(surface) for surface in surfaces}
        alive = []
        for drop in drops:
            surface, column, y, speed, splash = drop
            lines = screens[surface]
            floor = len(lines) * CELL_HEIGHT - 1
            if splash:
                row = len(lines) - 1
                if splash < 3:
                    lines[row][column - 1], lines[row][column + 1] = ord("."), ord(".")
                elif splash < 5:
                    lines[row][column - 1], lines[row][column + 1] = ord(","), ord(",")
                drop[4] += 1
                if drop[4] < 5:
                    alive.append(drop)
                continue
            if y >= 0:
                lines[y // CELL_HEIGHT][column] = slot(y % CELL_HEIGHT)
            drop[2] = y + speed
            if drop[2] >= floor:
                drop[4] = 1
            alive.append(drop)
        drops = alive
        yield frame_from(screens)


def starfield(surfaces, *, gap_frames=2, steps=120, seed=9):
    """Stars stream outward from the middle of the desk, faster and brighter as they leave."""
    rng = Random(seed)
    columns, span, where = desk_screens(surfaces)
    centre = span / 2
    stars = []

    def spawn():
        direction = rng.choice((-1, 1))
        return [centre + direction * rng.uniform(0, 6), direction, rng.uniform(0.15, 0.5), rng.randrange(0, 5 * CELL_HEIGHT)]

    stars = [spawn() for _ in range(26)]
    for _ in range(40):  # Start with the field already moving.
        for star in stars:
            star[0] += star[1] * star[2] * (1 + abs(star[0] - centre) / 18)
            if not 0 <= star[0] < span:
                star[:] = spawn()
    for step in range(steps):
        screens = {surface: blank_screen(surface) for surface in surfaces}
        for star in stars:
            x, direction, speed, y = star
            distance = abs(x - centre)
            pace = speed * (1 + distance / 18)
            cell = where.get(int(x))
            if cell:
                surface, column = cell
                lines = screens[surface]
                row = min(len(lines) - 1, y // CELL_HEIGHT)
                mark = slot(y % CELL_HEIGHT) if pace < 0.9 else ord("+") if pace < 1.6 else ord("-")
                lines[row][column] = mark
                if pace >= 1.6:
                    tail = where.get(int(x - direction))
                    if tail and tail[0] == surface:
                        lines[row][tail[1]] = ord("-")
            star[0] = x + direction * pace
            if not 0 <= star[0] < span:
                star[:] = spawn()
        yield frame_from(screens)


def fireworks(surfaces, *, gap_frames=2, steps=150, seed=3):
    """Rockets climb a screen, burst into a ring of sparks and fall away."""
    rng = Random(seed)
    rockets, sparks = [], []
    for step in range(steps):
        if step < steps - 30 and (step % 9 == 0 or rng.random() < 0.05):
            surface = rng.choice(surfaces)
            rockets.append([surface, rng.randrange(6, WIDTH - 6), screen_rows(surface) * CELL_HEIGHT - 1,
                            rng.randrange(6, 16)])
        screens = {surface: blank_screen(surface) for surface in surfaces}
        flying = []
        for rocket in rockets:
            surface, column, y, peak = rocket
            if y <= peak:
                for angle in range(12):
                    a = tau * angle / 12
                    sparks.append([surface, float(column), float(y), cos(a) * 0.9, sin(a) * 2.2, 0])
                continue
            screens[surface][y // CELL_HEIGHT][column] = slot(y % CELL_HEIGHT)
            rocket[2] = y - 3
            flying.append(rocket)
        rockets = flying
        burning = []
        for spark in sparks:
            surface, x, y, dx, dy, age = spark
            lines = screens[surface]
            column, dot = round(x), round(y)
            if 0 <= column < WIDTH and 0 <= dot < len(lines) * CELL_HEIGHT:
                mark = ord("*") if age < 3 else ord("+") if age < 6 else slot(dot % CELL_HEIGHT)
                lines[dot // CELL_HEIGHT][column] = mark
            spark[1], spark[2], spark[4], spark[5] = x + dx, y + dy, dy + 0.35, age + 1
            if age < 11:
                burning.append(spark)
        sparks = burning
        yield frame_from(screens)


def desk_pixels(surfaces):
    """A two-pixel-per-cell-row field spanning the desk, with the gaps between panels left out of view."""
    columns, span, where = desk_screens(surfaces)
    height = 2 * max(screen_rows(surface) for surface in surfaces)
    return columns, span, height


def pixel_frame(surfaces, columns, pixels, ball=None):
    screens = {}
    for surface, xs in columns:
        rows = screen_rows(surface)
        grid = [[pixels[y][x] for x in xs] for y in range(2 * rows)]
        spot = None
        if ball is not None and ball[0] in xs:
            spot = xs.index(ball[0]), ball[1]
        screens[surface] = half_rows(grid, rows, spot)
    return frame_from(screens)


def life(surfaces, *, gap_frames=2, steps=160, seed=21):
    """Conway's Game of Life on one field that wraps around the whole desk, reseeded when it settles."""
    rng = Random(seed)
    columns, span, height = desk_pixels(surfaces)

    def seeded():
        return [[rng.random() < 0.3 for _ in range(span)] for _ in range(height)]

    field, seen = seeded(), []
    for step in range(steps):
        yield pixel_frame(surfaces, columns, field)
        nxt = [[False] * span for _ in range(height)]
        for y in range(height):
            for x in range(span):
                n = sum(field[(y + dy) % height][(x + dx) % span]
                        for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
                nxt[y][x] = n == 3 or (field[y][x] and n == 2)
        key = tuple(map(tuple, nxt))
        field = seeded() if key in seen[-6:] or not any(map(any, nxt)) else nxt
        seen.append(key)


def pong(surfaces, *, gap_frames=2, steps=240):
    """A ball rallies between two paddles at the far ends of the desk, crossing every screen."""
    columns, span, height = desk_pixels(surfaces)
    # The court leaves the bottom row free for the Nudge name. The ball runs a triangle wave each way,
    # so the rally loops without a jump.
    full_height, height = height, height - 2
    run = span - 3
    for step in range(steps):
        x = 1 + abs((step * run * 2 // (steps // 2)) % (2 * run) - run)
        bounce = (step * 2 * (height - 1) * 3) // steps
        y = abs(bounce % (2 * (height - 1)) - (height - 1))
        pixels = [[False] * span for _ in range(full_height)]
        for side, follow in ((0, x < span / 2), (span - 1, x >= span / 2)):
            centre = y if follow else height // 2
            for dy in range(-2, 2):
                pixels[max(0, min(height - 1, centre + dy))][side] = True
        yield pixel_frame(surfaces, columns, pixels, ball=(x, y))


def heartbeat(surfaces, *, gap_frames=2, steps=96):
    """A heart monitor trace sweeps the desk, erasing the last pass a few cells ahead of itself."""
    columns, span = desk_columns(surfaces)
    beat = 46

    def ecg(phase):
        if phase < 0.08:
            return 0.45 + 0.08 * sin(tau * phase / 0.16)
        if 0.16 <= phase < 0.2:
            return 0.45 - 0.12 * (phase - 0.16) / 0.04
        if 0.2 <= phase < 0.24:
            return 0.33 + 0.6 * (phase - 0.2) / 0.04
        if 0.24 <= phase < 0.29:
            return 0.93 - 0.68 * (phase - 0.24) / 0.05
        if 0.29 <= phase < 0.32:
            return 0.25 + 0.2 * (phase - 0.29) / 0.03
        if 0.45 <= phase < 0.6:
            return 0.45 + 0.13 * sin(tau * (phase - 0.45) / 0.3)
        return 0.45

    for step in range(steps):
        head = step * span // steps
        frame_rows = []
        for surface, xs in columns:
            values = [None if 0 <= (x - head) % span < 5 else ecg((x % beat) / beat) for x in xs]
            frame_rows.append((surface, column_trace(values, screen_rows(surface))))
        yield screens_from_columns(surfaces, frame_rows)


def aurora(surfaces, *, gap_frames=2, steps=90):
    """Curtains of light hang from the top of the desk and ripple sideways."""
    columns, span = desk_columns(surfaces)
    for step in range(steps):
        t = tau * step / steps
        yield screens_from_columns(surfaces, (
            (surface, column_hang([
                0.35 + 0.22 * sin(x / 11 - t) * sin(x / 29 + 2 * t) + 0.12 * sin(x / 4.3 + 3 * t)
                + 0.08 * sin(x / 2.1 - 2 * t)
                for x in xs
            ], screen_rows(surface))) for surface, xs in columns))


def snake(surfaces, *, gap_frames=2, steps=320, seed=13):
    """A snake roams the whole desk, eats the diamond and grows, then starts again when it bites itself."""
    rng = Random(seed)
    columns, span, height = desk_pixels(surfaces)
    visible = [x for _, xs in columns for x in xs]

    def food_spot(body):
        while True:
            spot = rng.choice(visible), rng.randrange(0, height - 2, 2)
            if spot not in body:
                return spot

    def start():
        body = deque((span // 2 - n, height // 2) for n in range(5))
        return body, (1, 0), food_spot(body)

    body, heading, food = start()
    for step in range(steps):
        pixels = [[False] * span for _ in range(height)]
        for x, y in body:
            pixels[y][x] = True
        frame = pixel_frame(surfaces, columns, pixels)
        for surface, xs in columns:
            if food[0] in xs:
                row = food[1] // 2
                line = bytearray(frame[(*surface, row)])
                line[xs.index(food[0])] = slot(DIAMOND)
                frame[(*surface, row)] = bytes(line)
        yield frame
        hx, hy = body[0]
        # Steer toward the food, sometimes wandering, never straight back.
        options = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        options.remove((-heading[0], -heading[1]))
        options.sort(key=lambda d: abs((hx + d[0]) % span - food[0]) + abs((hy + d[1]) % height - food[1]))
        safe = [d for d in options if ((hx + d[0]) % span, (hy + d[1]) % height) not in list(body)[:-1]]
        heading = (safe[0] if rng.random() < 0.85 else rng.choice(safe)) if safe else heading
        head = ((hx + heading[0]) % span, (hy + heading[1]) % height)
        if head in list(body)[:-1] or len(body) > 60:
            body, heading, food = start()
            continue
        body.appendleft(head)
        if head == food:
            food = food_spot(body)
        else:
            body.pop()


# A 3x5 digit font, drawn at twice size in half blocks for the clock.
DIGITS = {
    "0": ("###", "#.#", "#.#", "#.#", "###"), "1": (".#.", "##.", ".#.", ".#.", "###"),
    "2": ("###", "..#", "###", "#..", "###"), "3": ("###", "..#", ".##", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"), "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"), "7": ("###", "..#", ".#.", ".#.", ".#."),
    "8": ("###", "#.#", "###", "#.#", "###"), "9": ("###", "#.#", "###", "..#", "###"),
}
WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def big_time(text, colon, rows=5):
    """Draw HH:MM two pixels per font dot across a 32-cell screen."""
    pixels = [[False] * WIDTH for _ in range(2 * rows)]
    x = (WIDTH - (4 * 6 + 3 + 2 + 2)) // 2
    for character in text:
        if character == ":":
            if colon:
                for y in (3, 6):
                    pixels[y][x] = pixels[y][x + 1] = True
            x += 3
            continue
        for fy, line in enumerate(DIGITS[character]):
            for fx, dot in enumerate(line):
                if dot == "#":
                    for dy in (0, 1):
                        for dx in (0, 1):
                            pixels[fy * 2 + dy][x + fx * 2 + dx] = True
        x += 7
    return half_rows(pixels, rows)


def clock_frame(surfaces, moment):
    """The time in large figures on the middle screen, the day and date on the screens either side."""
    screens = {surface: blank_screen(surface) for surface in surfaces}
    middle = len(surfaces) // 2
    surface = surfaces[middle]
    screens[surface] = big_time(f"{moment.tm_hour:02d}:{moment.tm_min:02d}", moment.tm_sec % 2 == 0,
                                screen_rows(surface))
    labels = {middle - 1: WEEKDAYS[moment.tm_wday],
              middle + 1: f"{moment.tm_mday} {MONTHS[moment.tm_mon - 1]} {moment.tm_year}"}
    for index, label in labels.items():
        if 0 <= index < len(surfaces):
            lines = screens[surfaces[index]]
            text = label.encode("ascii").center(WIDTH)
            lines[len(lines) // 2][:] = text
    # A seconds tick walks along the bottom of the outer screens.
    outer = [surfaces[0], surfaces[-1]] if len(surfaces) > 2 else []
    for surface in outer:
        lines = screens[surface]
        lines[-1][int(moment.tm_sec * WIDTH / 60)] = slot(RULE)
    return frame_from(screens)


def clock(surfaces, *, gap_frames=2, steps=24):
    from time import localtime
    moment = localtime()
    return (clock_frame(surfaces, moment) for _ in range(steps))


# Text-only patterns. Element panels ignore custom characters, but every display shows
# printable ASCII, the same characters inverted (code | 0x80, 0xA0 = a lit cell), and the
# codes below 0x20 as fixed speckled blocks. Those blocks come from the firmware reading
# past its font table, so they look the same on every panel. Sorted from sparse to dense
# (traced from photos of Bt and Tk, Dec 2026), they work as a coarse shading ramp.
NOISE = bytes((0, 28, 27, 24, 19, 31, 23, 29, 4, 17, 14, 30, 18, 25, 2, 7,
               16, 22, 26, 1, 3, 20, 21, 5, 10, 6, 9, 13, 15, 8, 11, 12))
LIT = 0xA0


def noise_cell(level):
    """Shade one cell from 0 (blank) to 1 (lit), using the speckled blocks in between."""
    if level <= 0.12:
        return 0x20
    if level >= 0.94:
        return LIT
    return NOISE[min(len(NOISE) - 1, int((level - 0.12) / 0.82 * len(NOISE)))]


def stamp(lines, row, column, text, *, invert=False):
    for i, value in enumerate(text):
        if 0 <= column + i < WIDTH:
            lines[row][column + i] = value | 0x80 if invert else value


def static(surfaces, *, gap_frames=2, steps=60, seed=17):
    """Television static that breathes across the desk, with a clear lit NUDGE window in the middle."""
    rng = Random(seed)
    columns, span = desk_columns(surfaces)
    middle = surfaces[len(surfaces) // 2]
    for step in range(steps):
        t = tau * step / steps
        screens = {}
        for surface, xs in columns:
            lines = blank_screen(surface)
            for row in range(len(lines)):
                for column, x in enumerate(xs):
                    density = 0.45 + 0.35 * sin(x / 11 - t) * cos(row / 1.7 + t)
                    if rng.random() < density:
                        lines[row][column] = rng.choice(NOISE)
            if surface == middle:
                for row in (1, 2, 3):
                    lines[row][9:23] = b" " * 14
                stamp(lines, 2, 11, b"  NUDGE   ", invert=True)
            screens[surface] = lines
        yield frame_from(screens)


def fog(surfaces, *, gap_frames=2, steps=90):
    """Banks of speckled fog drift over the desk and thicken into lit cells at their densest."""
    columns, span = desk_columns(surfaces)
    for step in range(steps):
        t = tau * step / steps
        screens = {}
        for surface, xs in columns:
            lines = blank_screen(surface)
            for row in range(len(lines)):
                for column, x in enumerate(xs):
                    v = 0.5 + 0.3 * sin(x / 13 + t) * cos(row / 1.4 - t) + 0.2 * sin((x - 2 * row) / 7 - 2 * t)
                    lines[row][column] = noise_cell(max(0.0, (v - 0.4) / 0.6) ** 1.4)
            screens[surface] = lines
        yield frame_from(screens)


def static_rain(surfaces, *, gap_frames=2, steps=120, seed=23):
    """Speckled streams fall down every screen, each led by a lit head and thinning behind it."""
    rng = Random(seed)
    columns, span = desk_columns(surfaces)
    drops = [[x, rng.uniform(-6, 5), rng.uniform(0.25, 0.6)] for x in rng.sample(range(span), max(8, span // 7))]
    for step in range(steps):
        screens = {surface: blank_screen(surface) for surface in surfaces}
        where = {x: (surface, column) for surface, xs in columns for column, x in enumerate(xs)}
        for drop in drops:
            x, head, speed = drop
            if x in where:
                surface, column = where[x]
                lines = screens[surface]
                for tail in range(4):
                    row = int(head) - tail
                    if 0 <= row < len(lines):
                        code = NOISE[(x * 7 + step) % len(NOISE)]
                        lines[row][column] = code | 0x80 if tail == 0 else NOISE[len(NOISE) - 1 - tail * 7]
            drop[1] += speed
            if drop[1] - 4 > 5:
                drop[0], drop[1], drop[2] = rng.randrange(span), rng.uniform(-3, 0), rng.uniform(0.25, 0.6)
        yield frame_from(screens)


DECODE_WORDS = (b"NUDGE", b"LIFT", b"GAMMA", b"GAIN", b"OFFSET", b"CONTRAST", b"PIVOT", b"HUE", b"SAT")


def decode(surfaces, *, gap_frames=2, steps=96, seed=29):
    """Words surface out of the static one letter at a time, hold, then fall back into noise."""
    rng = Random(seed)
    placed = []
    for surface in surfaces:
        for row in (1, 3):
            word = rng.choice(DECODE_WORDS)
            placed.append((surface, row, rng.randrange(1, WIDTH - len(word) - 1), word, rng.randrange(steps // 3)))
    for step in range(steps):
        screens = {surface: blank_screen(surface) for surface in surfaces}
        for surface, row, column, word, start in placed:
            lines = screens[surface]
            age = step - start
            for i, letter in enumerate(word):
                if age < 0 or age > 2 * len(word) + 40:
                    value = 0x20
                elif age < 2 * i + 2:
                    value = rng.choice(NOISE)
                elif age > len(word) + 30 + i:
                    value = rng.choice(NOISE) if rng.random() < 0.6 else 0x20
                else:
                    value = letter | 0x80 if age < 2 * i + 4 else letter
                lines[row][column + i] = value
        yield frame_from(screens)


def ascii_tide(surfaces, *, gap_frames=2, steps=72):
    """A wave drawn in plain characters rolls across the desk, with speckled water beneath it."""
    columns, span = desk_columns(surfaces)
    marks = b"'-._"
    for step in range(steps):
        t = tau * step / steps
        screens = {}
        for surface, xs in columns:
            lines = blank_screen(surface)
            rows = len(lines)
            for column, x in enumerate(xs):
                height = 0.5 + 0.28 * sin(x / 10 - t) + 0.12 * sin(x / 4.3 + 2 * t)
                level = (1 - height) * rows * 4
                crest = int(level // 4)
                if 0 <= crest < rows:
                    lines[crest][column] = marks[int(level % 4)]
                for row in range(max(0, crest + 1), rows):
                    lines[row][column] = noise_cell(0.25 + 0.6 * (row - crest) / rows)
            screens[surface] = lines
        yield frame_from(screens)



def node_run(surfaces, *, gap_frames=2):
    """A pulse follows serial and parallel nodes. Only the active link or node changes."""
    stages = ((b"INPUT", b"BALANCE"), (b"LIFT", b"GAIN"), (b"LOOK", b"CURVE"),
              (b"SKIN", b"SKY"), (b"GRAIN", b"OUTPUT"))
    # Each display gets 16 beats. The two Mf displays are close together.
    starts, beats, previous = [], 0, None
    for surface in surfaces:
        beats += panel_gap(previous, surface, gap_frames)
        starts.append(beats)
        beats += 16
        previous = surface
    for step in range(beats + 3):
        screens = {}
        for i, surface in enumerate(surfaces):
            lines = screens[surface] = blank_screen(surface)
            x = 2 * (step - starts[i])
            pair = stages[i % len(stages)]
            parallel = i % 2 == 1
            if parallel:
                stamp(lines, 1, 5, b"+--------------------+")
                stamp(lines, 2, 0, b"---->+                    +---->")
                stamp(lines, 3, 5, b"+--------------------+")
            else:
                lines[2][:] = b"-" * WIDTH
            for j, label in enumerate(pair):
                row = 1 + j*2 if parallel else 2
                left = 9 if parallel else 1 + j*16
                title = b" %02d %-7s" % (2*i + j + 1, label)
                active = left <= x < left + 14
                if not parallel:
                    for edge in (1, 3):
                        stamp(lines, edge, left + 1, b"+-----------+")
                stamp(lines, row, left, b">[" + title + b"]")
                if active:
                    stamp(lines, row, left + 2, title, invert=True)
                    if not parallel:
                        lines[3][x] = LIT
                    else:
                        lines[2][x] = LIT
            if 0 <= x < WIDTH:
                rows = (1, 3) if parallel and 5 < x < 26 else (2,)
                for row in rows:
                    if lines[row][x] in b"->+":
                        lines[row][x] = LIT
            elif not parallel and x == WIDTH:
                lines[2][-1] = LIT
        yield frame_from(screens)


def rgb_parade(surfaces, *, gap_frames=2, steps=80):
    """Three correlated, simulated scope traces with gently separating channel levels."""
    columns, _ = desk_columns(surfaces)
    for step in range(steps):
        t = tau * step / steps
        screens = {}
        for surface, xs in columns:
            lines = screens[surface] = blank_screen(surface)
            phase = xs[0] * tau / 180 - t
            for band, channel in enumerate(b"RGB"):
                left = band * 11
                lines[4][left:left+10] = b".... " + bytes([channel]) + b" ..."
                lift = 0.48 * sin(phase + tau * band / 3)
                for col in range(10):
                    u = phase + col * 0.6
                    level = 1.95 + lift + 1.02 * cos(u) + 0.29 * sin(2*u + t) + 0.12 * sin(5*u - t)
                    y = max(0.0, min(3.95, level))
                    x = left + col
                    for row in range(int(y) + 1, 4):
                        lines[row][x] = ord(":") if row == int(y)+1 else ord(".")
                    lines[int(y)][x] = noise_cell(.48 + .42 * (1 - abs(y % 1 - .5)*2))
        yield frame_from(screens)


def print_wipe(surfaces, *, gap_frames=2):
    """A wipe develops a panoramic mountain scene from a negative to a moonlit print."""
    columns, span = desk_columns(surfaces)
    if not span:
        return
    negative, print_rows = {}, {}
    grain = Random(23)
    moon_x = columns[len(columns) // 2][1][12]
    for surface, xs in columns:
        scan, graded = blank_screen(surface), blank_screen(surface)
        negative[surface], print_rows[surface] = scan, graded
        for col, x in enumerate(xs):
            ridge = .95 + 2.05 * abs(cos((x-moon_x) / 6.7)) + .32 * sin(x / 2.4) + .12 * sin(1.8*x)
            ridge = max(ridge, 3.4 - abs(x-moon_x) * .15)
            near = 3.93 + .65 * sin(x / 9) + .28 * cos(x / 3.8)
            for y in range(len(scan)):
                moon = hypot(x - moon_x, (y - .65) * 1.7) < 2.2
                a = min(1, max(0, y + 1 - ridge))
                b = min(1, max(0, y + 1 - near))
                value = ((1-a)*moon + a*(.99 - .3*(y-ridge)))*(1-b)
                value = min(1, max(0, value + grain.uniform(-.04, .04)))
                scan[y][col] = noise_cell(.64 * (1 - value))
                graded[y][col] = noise_cell(value)
                if y < 2 and not moon and not a and grain.random() < .09:
                    graded[y][col] = ord(".")
    stops = list(range(0, span, 2))
    for edge in [-1] * 4 + stops + [span] * 10 + stops[::-1] + [-1]:
        frame = {}
        for surface, xs in columns:
            cut = max(0, min(WIDTH, edge - xs[0]))
            for y, row in enumerate(negative[surface]):
                line = print_rows[surface][y][:cut] + row[cut:]
                if xs[0] <= edge <= xs[-1]:
                    line[cut] = LIT if y in (0, 4) else ord("|") | 0x80
                frame[(*surface, y)] = bytes(line)
        yield frame


# Firmware grid patterns. Any cell write puts a panel in its 3x3 grid (cells 0-8, across then
# down); the Mf's grid takes both screens, with three text lines above a ruler on the right one.
# Seen on Bt, Mf and Tk only, so the Kb keeps text rows and joins in with inverse cells.
GRID_PANELS = frozenset(("bt", "mf", "tk"))
GRID_GREY = 0x02


def meter_wave(surfaces, *, gap_frames=2, steps=72):
    """Firmware meters swell and travel across the desk as one wave, three bars deep."""
    grid = [surface for surface in surfaces if surface[0] in GRID_PANELS and surface[1] == 0]
    text = [surface for surface in surfaces if surface[0] not in GRID_PANELS]
    for step in range(steps):
        t = tau * step / steps

        def band(x, r):
            centre = 50 + 32 * sin(t - x * 0.62 + r * 0.5)
            half = 11 + 6 * cos(2 * t - x * 0.31)
            return max(0.0, centre - half), min(100.0, centre + half)

        frame = {}
        for index, (name, display) in enumerate(grid):
            for cell in range(9):
                r, c = divmod(cell, 3)
                low, high = band(index * 3 + c, r)
                frame[name, 0, ("cell", cell)] = ("meter", GRID_GREY if r == 1 else 0, low, high)
            if name == "mf" and ("mf", 1) in surfaces:
                frame["mf", 1, ("ruler", 1)] = (b"NUDGE", 0)
        for index, surface in enumerate(text):
            lines = blank_screen(surface)
            for r in range(3):
                for c in range(3):
                    low, high = band(len(grid) * 3 + index * 3 + c, r)
                    first = c * 11
                    for column in range(first, first + 10):
                        if low <= (column - first + 0.5) * 10 <= high:
                            lines[r + 1][column] = LIT
            frame.update(frame_from({surface: lines}))
        yield frame

# Luka picked a wave as the default. Without custom characters that is the text-mode Tide.
DEFAULT_PATTERN = "tide" if CUSTOM_GLYPHS_WORK else "ascii_tide"
SCREENSAVER_PATTERNS = {
    "node_run": ScreensaverPattern("Node Run", 0.15, node_run, partial_rows=True),
    "rgb_parade": ScreensaverPattern("RGB Parade", 0.22, rgb_parade, partial_rows=True),
    "print_wipe": ScreensaverPattern("Print Wipe", 0.14, print_wipe, partial_rows=True),
    "split_pulse": ScreensaverPattern("Split Pulse", FRAME_SECONDS, partial(geometric_frames, split)),
    "signal_sweep": ScreensaverPattern("Signal Sweep", FRAME_SECONDS, partial(geometric_frames, sweep)),
    "shutters": ScreensaverPattern("Shutters", FRAME_SECONDS, partial(geometric_frames, shutters)),
    "code_rain": ScreensaverPattern("Code Rain", CODE_FRAME_SECONDS, code_rain, partial_rows=True),
    "cipher_rail": ScreensaverPattern("Cipher Rail", CODE_FRAME_SECONDS, partial(code_frames, cipher_rail),
                                     partial_rows=True),
    "glyph_relay": ScreensaverPattern("Glyph Relay", CODE_FRAME_SECONDS, partial(code_frames, glyph_relay),
                                     partial_rows=True),
    "travelling_square": ScreensaverPattern("Travelling Square", SQUARE_FRAME_SECONDS, square_frames),
    "tide": ScreensaverPattern("Tide", GLYPH_FRAME_SECONDS, partial(glyph_frames, tide), glyphs="bars"),
    "spectrum": ScreensaverPattern("Spectrum", GLYPH_FRAME_SECONDS, partial(glyph_frames, spectrum), glyphs="bars"),
    "scope": ScreensaverPattern("Scope", GLYPH_FRAME_SECONDS, partial(glyph_frames, scope), glyphs="trace"),
    "meters": ScreensaverPattern("Meters", GLYPH_FRAME_SECONDS, partial(glyph_frames, meters), glyphs="fill"),
    "plasma": ScreensaverPattern("Plasma", GLYPH_FRAME_SECONDS, partial(glyph_frames, plasma), glyphs="shade"),
    "drizzle": ScreensaverPattern("Drizzle", 0.1, partial(glyph_frames, drizzle), glyphs="drops"),
    "starfield": ScreensaverPattern("Starfield", 0.1, partial(glyph_frames, starfield), glyphs="drops"),
    "fireworks": ScreensaverPattern("Fireworks", 0.1, partial(glyph_frames, fireworks), glyphs="drops"),
    "life": ScreensaverPattern("Life", 0.2, partial(glyph_frames, life), glyphs="halves"),
    "pong": ScreensaverPattern("Pong", 0.1, partial(glyph_frames, pong), glyphs="halves"),
    "snake": ScreensaverPattern("Snake", 0.12, partial(glyph_frames, snake), glyphs="halves"),
    "heartbeat": ScreensaverPattern("Heartbeat", 0.1, partial(glyph_frames, heartbeat), glyphs="trace"),
    "aurora": ScreensaverPattern("Aurora", GLYPH_FRAME_SECONDS, partial(glyph_frames, aurora), glyphs="hang"),
    "clock": ScreensaverPattern("Clock", 0.5, partial(glyph_frames, clock), glyphs="halves", live=clock_frame),
    "static": ScreensaverPattern("Static", 0.2, partial(glyph_frames, static)),
    "fog": ScreensaverPattern("Fog", 0.16, partial(glyph_frames, fog)),
    "static_rain": ScreensaverPattern("Static Rain", 0.12, partial(glyph_frames, static_rain)),
    "decode": ScreensaverPattern("Decode", 0.12, partial(glyph_frames, decode)),
    "ascii_tide": ScreensaverPattern("Tide (text)", 0.14, partial(glyph_frames, ascii_tide)),
    "meter_wave": ScreensaverPattern("Meter Wave", 0.18, partial(glyph_frames, meter_wave)),
}

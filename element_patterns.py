"""OLED patterns shared by the standalone preview and Nudge's display settings."""

from collections import deque
from dataclasses import dataclass
from functools import partial
from itertools import chain, count
from random import Random
from typing import Callable

from tangent_native import PANELS


# Follow the physical placement from left to right, including both Mf screens.
DISPLAY_ROUTE = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))
SQUARE_FRAME_SECONDS = 0.1
SQUARE_STRIDE = 4
SQUARE = b"\xa0"  # A single inverse space lights one display cell.
GAP_FRAMES = 3
WIDE_GAPS = {(("mf", 1), ("tk", 0)), (("tk", 0), ("kb", 0))}


def travel_path(surfaces, gap_frames=GAP_FRAMES):
    path = []
    previous = None
    for surface in surfaces:
        if (previous, surface) in WIDE_GAPS:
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
    return gap_frames if (previous, surface) in WIDE_GAPS else 1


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


@dataclass(frozen=True)
class ScreensaverPattern:
    title: str
    interval: float
    frames: Callable
    partial_rows: bool = False


DEFAULT_PATTERN = "split_pulse"
SCREENSAVER_PATTERNS = {
    "split_pulse": ScreensaverPattern("Split Pulse", FRAME_SECONDS, partial(geometric_frames, split)),
    "signal_sweep": ScreensaverPattern("Signal Sweep", FRAME_SECONDS, partial(geometric_frames, sweep)),
    "shutters": ScreensaverPattern("Shutters", FRAME_SECONDS, partial(geometric_frames, shutters)),
    "code_rain": ScreensaverPattern("Code Rain", CODE_FRAME_SECONDS, code_rain, partial_rows=True),
    "cipher_rail": ScreensaverPattern("Cipher Rail", CODE_FRAME_SECONDS, partial(code_frames, cipher_rail),
                                     partial_rows=True),
    "glyph_relay": ScreensaverPattern("Glyph Relay", CODE_FRAME_SECONDS, partial(code_frames, glyph_relay),
                                     partial_rows=True),
    "travelling_square": ScreensaverPattern("Travelling Square", SQUARE_FRAME_SECONDS, square_frames),
}

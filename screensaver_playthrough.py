"""Play the geometric and ASCII screensavers on the Element set."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import sys
import time

from element_display import ElementDevices
from element_idle import DISPLAY_ROUTE, SQUARE, WIDE_GAPS
from tangent_native import PANELS


FRAME_SECONDS = 0.14
ASCII_FRAME_SECONDS = 0.30
SNAIL_FRAME_SECONDS = 0.40
ROW = 2
WIDTH = 32
BLANK = b" " * WIDTH


def travel(surfaces):
    path = []
    previous = None
    for surface in surfaces:
        if previous is not None:
            path.extend([None] * (2 if (previous, surface) in WIDE_GAPS else 1))
        path.extend((surface, column) for column in range(0, WIDTH, 4))
        previous = surface
    return path


def sweep(surfaces):
    """A pair of equal lights moves as one signal from left to right."""
    for position in travel(surfaces):
        yield [] if position is None else [(position[0], position[1], SQUARE * 2 + b" " + SQUARE * 2)]


def split(surfaces):
    """Two lights split from the centre, reach the ends and come back together."""
    path = travel(surfaces)
    center = (len(path) - 1) // 2
    for distance in (*range(center + 1), *range(center - 1, -1, -1)):
        points = path[center - distance], path[len(path) - 1 - center + distance]
        marks = []
        for point in points:
            if point is not None:
                surface, column = point
                marks.append((surface, column, SQUARE * 2))
        yield marks


def shutters(surfaces):
    """Each screen opens a dark slit across a bright bar before handing it on."""
    previous = None
    for surface in surfaces:
        if previous is not None:
            for _ in range(2 if (previous, surface) in WIDE_GAPS else 1):
                yield []
        for half_gap in (0, 3, 6, 9, 12, 9, 6, 3, 0):
            wings = SQUARE * (12 - half_gap)
            yield [(surface, 4, wings + b" " * (2 * half_gap) + wings)]
        previous = surface


PATTERNS = {
    "Signal sweep": sweep,
    "Split pulse": split,
    "Shutters": shutters,
}


ASCII_SCENES = {
    "Kite": (
        ("        /\\", "- -    <  >", "   -.   \\/"),
        ("        /\\", " --    <  >", "  -.    \\/"),
    ),
    "Night train": (
        (" ____    _|_  .", "[____]--[___]__>", " o--o    o---o"),
        (" ____    _|_ . ", "[____]--[___]__>", " o--o    o---o"),
    ),
    "Moon and tide": (
        ("  .     _    * ", " *     (_)     ", " ~~ ~~~ ~ ~~ ~~"),
        ("  *     _    . ", " .     (_)     ", " ~ ~~ ~~~ ~~ ~ "),
    ),
}


def render(marks, surfaces=DISPLAY_ROUTE):
    rows = {surface: bytearray(BLANK) for surface in surfaces}
    for surface, column, glyphs in marks:
        part = glyphs[:WIDTH - column]
        rows[surface][column:column + len(part)] = part
    return {(*surface, ROW): bytes(payload) for surface, payload in rows.items()}


def ascii_frames(cels, *, reverse=False):
    screens = {}
    offset = 0
    previous = None
    for surface in DISPLAY_ROUTE:
        if previous is not None:
            gap = 7 if (previous, surface) in WIDE_GAPS else (1 if previous[0] == surface[0] else 3)
            offset += gap
        screens[surface] = offset
        offset += WIDTH
        previous = surface
    width = max(len(line) for cel in cels for line in cel)
    positions = range(1 - width, offset, 6)
    if reverse:
        positions = reversed(positions)
    for frame, x in enumerate(positions):
        desired = {}
        for surface, start in screens.items():
            left = max(x, start)
            for row, text in enumerate(cels[frame % len(cels)], 1):
                right = min(x + len(text), start + WIDTH)
                payload = BLANK
                if left < right:
                    fragment = text[left - x:right - x].encode("ascii")
                    payload = (b" " * (left - start) + fragment).ljust(WIDTH)
                desired[(*surface, row)] = payload
        yield desired


def snail_frames():
    """Stretch, advance the shell, then tuck the tail in on separate writes."""
    frame = {(*surface, row): BLANK for surface in DISPLAY_ROUTE for row in (1, 2)}
    shell = b"(@)"
    tail = b"___/___\\"
    head = b"__(o>"
    stride = 4

    def update(surface, row, column, art):
        frame[(*surface, row)] = (b" " * column + art).ljust(WIDTH)
        return frame.copy()

    previous = None
    for surface in DISPLAY_ROUTE:
        if previous is not None:
            gap_frames = 2 if (previous, surface) in WIDE_GAPS else 1
            for _ in range(gap_frames):
                yield frame.copy()
        yield update(surface, 2, 0, tail + head)
        yield update(surface, 1, 4, shell)
        for column in range(stride, WIDTH - len(tail + head) + 1, stride):
            yield update(surface, 2, column - stride, tail + b"_" * stride + head)
            yield update(surface, 1, column + 4, shell)
            yield update(surface, 2, column, tail + head)
        yield update(surface, 1, 0, b"")
        yield update(surface, 2, 0, b"")
        previous = surface


def sequences(mode="geometric"):
    if mode == "snail":
        yield "Slow snail", snail_frames(), SNAIL_FRAME_SECONDS
    elif mode == "ascii":
        for name, cels in ASCII_SCENES.items():
            yield name, ascii_frames(cels, reverse=name == "Moon and tide"), ASCII_FRAME_SECONDS
    else:
        for name, pattern in PATTERNS.items():
            yield name, map(render, pattern(DISPLAY_ROUTE)), FRAME_SECONDS


def write_rows(panel, rows):
    for display, row, payload in rows:
        panel.write_row(display, row, payload)


def output(workers, panels, desired, previous):
    pending = {}
    for key, payload in desired.items():
        if previous.get(key) != payload:
            name, display, row = key
            pending.setdefault(name, []).append((display, row, payload))
    jobs = [workers.submit(write_rows, panels[name], rows) for name, rows in pending.items()]
    for job in jobs:
        job.result()
    previous.update(desired)


def play(mode="geometric"):
    names = tuple(dict.fromkeys(name for name, _ in DISPLAY_ROUTE))
    blank = {(name, display, row): BLANK for name, display in DISPLAY_ROUTE
             for row in range(PANELS[name].rows)}
    with ElementDevices(names) as panels, ThreadPoolExecutor(max_workers=len(names)) as writers:
        shown = {}
        output(writers, panels, blank, shown)
        for name, frames, interval in sequences(mode):
            print(f"Playing {name}…", flush=True)
            for frame in frames:
                started = time.monotonic()
                output(writers, panels, frame, shown)
                time.sleep(max(0, interval - (time.monotonic() - started)))
            output(writers, panels, blank, shown)
            time.sleep(0.8)
    print("Playthrough complete. Reopen regular Nudge for the usual labels.")


def simulate(mode="geometric"):
    allowed = set(range(32, 127))
    if mode == "geometric":
        allowed.update(SQUARE)
    rows_per_screen = {"geometric": 1, "ascii": 3, "snail": 2}[mode]
    for name, frames, interval in sequences(mode):
        frames = list(frames)
        assert all(len(frame) == len(DISPLAY_ROUTE) * rows_per_screen
                   and all(len(row) == WIDTH for row in frame.values()) for frame in frames)
        assert all(set(row) <= allowed for frame in frames for row in frame.values())
        lit_surfaces = {key[:2] for frame in frames for key, row in frame.items() if row != BLANK}
        assert lit_surfaces == set(DISPLAY_ROUTE)
        if mode == "snail":
            previous = dict.fromkeys(frames[0], BLANK)
            for frame in frames:
                assert sum(payload != previous[key] for key, payload in frame.items()) <= 1
                previous = frame
            assert all(payload == BLANK for payload in previous.values())
        print(f"{name}: {len(frames)} frames, about {len(frames) * interval:.1f} seconds")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Play on the connected Element modules")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--ascii", action="store_const", const="ascii", dest="mode", help="Play the three ASCII scenes")
    modes.add_argument("--snail", action="store_const", const="snail", dest="mode", help="Play the slow, single-row crawl")
    parser.set_defaults(mode="geometric")
    args = parser.parse_args(argv)
    if not args.live:
        simulate(args.mode)
        return 0
    if sys.platform != "win32":
        parser.error("The physical playthrough uses Windows HID")
    try:
        subject = "the slow snail" if args.mode == "snail" else "all three patterns"
        if input(f"Type START to play {subject}, or press Enter to leave: ").strip().upper() == "START":
            play(args.mode)
        return 0
    except KeyboardInterrupt:
        print("\nPlaythrough stopped. Reopen regular Nudge to restore your usual labels.")
        return 130
    except OSError as error:
        print(f"Screensaver test ended: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

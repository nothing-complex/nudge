"""Compare three horizontal animations on the four Element modules."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import sys
import time

from element_display import ElementDevices
from element_idle import DISPLAY_ROUTE, SQUARE, WIDE_GAPS
from tangent_native import PANELS


FRAME_SECONDS = 0.14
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


def render(marks, surfaces=DISPLAY_ROUTE):
    rows = {surface: bytearray(BLANK) for surface in surfaces}
    for surface, column, glyphs in marks:
        part = glyphs[:WIDTH - column]
        rows[surface][column:column + len(part)] = part
    return {(*surface, ROW): bytes(payload) for surface, payload in rows.items()}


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


def play():
    names = tuple(dict.fromkeys(name for name, _ in DISPLAY_ROUTE))
    blank = {(name, display, row): BLANK for name, display in DISPLAY_ROUTE
             for row in range(PANELS[name].rows)}
    with ElementDevices(names) as panels, ThreadPoolExecutor(max_workers=len(names)) as writers:
        shown = {}
        output(writers, panels, blank, shown)
        for name, pattern in PATTERNS.items():
            print(f"Playing {name}…", flush=True)
            for marks in pattern(DISPLAY_ROUTE):
                started = time.monotonic()
                output(writers, panels, render(marks), shown)
                time.sleep(max(0, FRAME_SECONDS - (time.monotonic() - started)))
            output(writers, panels, blank, shown)
            time.sleep(0.8)
    print("Playthrough complete. Reopen regular Nudge for the usual labels.")


def simulate():
    for name, pattern in PATTERNS.items():
        frames = [render(marks) for marks in pattern(DISPLAY_ROUTE)]
        assert all(len(frame) == len(DISPLAY_ROUTE) and all(len(row) == WIDTH for row in frame.values())
                   for frame in frames)
        lit_surfaces = {key[:2] for frame in frames for key, row in frame.items() if row != BLANK}
        assert lit_surfaces == set(DISPLAY_ROUTE)
        print(f"{name}: {len(frames)} frames, about {len(frames) * FRAME_SECONDS:.1f} seconds")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Play on the connected Element modules")
    args = parser.parse_args(argv)
    if not args.live:
        simulate()
        return 0
    if sys.platform != "win32":
        parser.error("The physical playthrough uses Windows HID")
    try:
        if input("Type START to play all three patterns, or press Enter to leave: ").strip().upper() == "START":
            play()
        return 0
    except KeyboardInterrupt:
        print("\nPlaythrough stopped. Reopen regular Nudge to restore your usual labels.")
        return 130
    except OSError as error:
        print(f"Screensaver test ended: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

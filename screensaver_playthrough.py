"""Play the geometric and ASCII screensavers on the Element set."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import sys
import time

from element_display import ElementDevices
from element_patterns import (
    BLANK, CODE_FRAME_SECONDS, DISPLAY_ROUTE, FRAME_SECONDS, PATTERNS, SQUARE, WIDTH, WIDE_GAPS,
    cipher_rail, code_rain, glyph_relay, pass_screens, render, single_row_frames, travel,
)
from tangent_native import PANELS


ASCII_FRAME_SECONDS = 0.30
SNAIL_FRAME_SECONDS = 0.40
SLOW_FRAME_SECONDS = 0.32


def animated_sprite(surfaces, cels, *, reverse=False):
    path = travel(surfaces)
    if reverse:
        path.reverse()
    for step, position in enumerate(path):
        if position is None:
            yield []
        else:
            surface, column = position
            yield [(surface, column, cels[step % len(cels)])]


def elastic(surfaces):
    """The leading edge reaches and the trailing edge catches up."""
    def stretch(surface):
        for column in range(1, WIDTH - 8, 6):
            yield [(surface, column, SQUARE * 3)]
            yield [(surface, column, SQUARE * 9)]
        yield [(surface, WIDTH - 7, SQUARE * 3)]

    return pass_screens(surfaces, stretch)


def ripples(surfaces):
    """Paired glints spread from each screen's centre to its edges."""
    def expand(surface):
        for spread in range(0, 16, 3):
            yield [(surface, 15 - spread, SQUARE), (surface, 16 + spread, SQUARE)]

    return pass_screens(surfaces, expand)


def counterweights(surfaces):
    """Two bars advance towards each other on alternating beats."""
    path = travel(surfaces)
    left, right = 0, len(path) - 1
    move_left = True
    while left <= right:
        marks = []
        for position, width in ((path[left], 3), (path[right], 6)):
            if position is not None:
                surface, column = position
                marks.append((surface, min(column, WIDTH - width), SQUARE * width))
        yield marks
        if move_left:
            left += 1
        else:
            right -= 1
        move_left = not move_left


SLOW_PATTERNS = {
    "slow-scenes": {
        "Little crab": partial(animated_sprite, cels=(b"\\_(oo)_/", b"/_(oo)_\\")),
        "Rowboat": partial(animated_sprite, cels=(b"~ \\_o_/ ~", b" ~~ \\_o_/"), reverse=True),
    },
    "abstract": {
        "Elastic bar": elastic,
        "Ripples": ripples,
        "Counterweights": counterweights,
    },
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
    elif mode == "code":
        yield "Code rain", code_rain(), CODE_FRAME_SECONDS
        yield "Cipher rail", single_row_frames(cipher_rail(DISPLAY_ROUTE)), CODE_FRAME_SECONDS
        yield "Glyph relay", single_row_frames(glyph_relay(DISPLAY_ROUTE)), CODE_FRAME_SECONDS
    elif mode in SLOW_PATTERNS:
        for name, pattern in SLOW_PATTERNS[mode].items():
            yield name, single_row_frames(pattern(DISPLAY_ROUTE)), SLOW_FRAME_SECONDS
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


def play(mode="geometric", *, partial_chars=False):
    names = tuple(dict.fromkeys(name for name, _ in DISPLAY_ROUTE))
    blank = {(name, display, row): BLANK for name, display in DISPLAY_ROUTE
             for row in range(PANELS[name].rows)}
    with ElementDevices(names) as panels, ThreadPoolExecutor(max_workers=len(names)) as writers:
        if partial_chars:
            for panel in panels.values():
                panel.partial_rows = True
        shown = {}
        if mode != "code":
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
    if mode in ("geometric", "abstract"):
        allowed.update(SQUARE)
    if mode == "code":
        allowed.update(cell | 0x80 for cell in range(32, 127))
    for name, frames, interval in sequences(mode):
        frames = list(frames)
        keys = frames[0].keys()
        assert all(frame.keys() == keys
                   and all(len(row) == WIDTH for row in frame.values()) for frame in frames)
        assert all(set(row) <= allowed for frame in frames for row in frame.values())
        lit_surfaces = {key[:2] for frame in frames for key, row in frame.items() if row != BLANK}
        assert lit_surfaces == set(DISPLAY_ROUTE)
        if name == "Code rain":
            assert all(32 < cell < 127 for row in frames[0].values() for cell in row)
            assert all(32 < cell < 127 for row in frames[-1].values() for cell in row)
            assert any(
                {key[:2] for key, row in frame.items() if max(row) >= 0x80} == set(DISPLAY_ROUTE)
                for frame in frames
            )
            for previous, frame in zip(frames, frames[1:]):
                changed = Counter()
                for key, row in frame.items():
                    if row != previous[key]:
                        changed[key[0]] += 1
                        assert sum(a != b for a, b in zip(row, previous[key])) == 1
                assert all(total == 1 for total in changed.values())
        elif mode in ("snail", "code") or mode in SLOW_PATTERNS:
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
    modes.add_argument("--slow-scenes", action="store_const", const="slow-scenes", dest="mode",
                       help="Play the two slow character scenes")
    modes.add_argument("--abstract", action="store_const", const="abstract", dest="mode",
                       help="Play the three slow abstract patterns")
    modes.add_argument("--code", action="store_const", const="code", dest="mode",
                       help="Play the three fast character patterns")
    parser.set_defaults(mode="geometric")
    args = parser.parse_args(argv)
    if not args.live:
        simulate(args.mode)
        return 0
    if sys.platform != "win32":
        parser.error("The physical playthrough uses Windows HID")
    try:
        subject = {"snail": "the slow snail", "slow-scenes": "both slow scenes",
                   "abstract": "all three abstract patterns",
                   "code": "all three code patterns"}.get(args.mode, "all three patterns")
        extra = ", PARTIAL to try changed-character writes" if args.mode == "code" else ""
        command = input(f"Type START to play {subject}{extra}, or press Enter to leave: ").strip().upper()
        if command == "START":
            play(args.mode)
        elif command == "PARTIAL" and args.mode == "code":
            play(args.mode, partial_chars=True)
        return 0
    except KeyboardInterrupt:
        print("\nPlaythrough stopped. Reopen regular Nudge to restore your usual labels.")
        return 130
    except OSError as error:
        print(f"Screensaver test ended: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Stress the Element OLEDs with a long, mixed sequence of text, inverse video and custom characters.

Windows only, with Nudge and Tangent Hub closed. Every connected Element panel gets its own writer
thread, and each frame waits until every panel has taken its rows, so frame times show the whole desk.

    python tools/display_stress.py [--quick] [--log stress.json]
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from math import cos, sin, tau
from pathlib import Path
import random
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from element_display import ElementPanel, tangent_hub_running  # noqa: E402
from element_glyphs import GLYPH_SETS, SLOTS, slot  # noqa: E402
from element_hid import ELEMENT_GEOMETRY  # noqa: E402
from element_patterns import SCREENSAVER_PATTERNS  # noqa: E402
from element_spread import contrast_view, hue_view, rgb_view, saturation_view, tone_ruler_view, wheel_view  # noqa: E402

ORDER = ("bt", "mf", "tk", "kb")
WIDTH, ROWS = 32, 5
SENTENCE = (b"NUDGE DISPLAY STRESS TEST * THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG * "
            b"0123456789 +-*/=<>()[]{} * LIFT GAMMA GAIN OFFSET CONTRAST PIVOT SAT HUE * ")


class Desk:
    def __init__(self, panels):
        self.panels = panels
        self.surfaces = [(name, display) for name in ORDER if name in panels
                         for display in range(ELEMENT_GEOMETRY[name].displays)]
        self.pool = ThreadPoolExecutor(max_workers=len(panels))
        self.writes = {name: [] for name in panels}
        self.glyph_writes = {name: [] for name in panels}
        self.errors = []
        self.phases = []

    def write_panel(self, name, jobs):
        panel = self.panels[name]
        for job in jobs:
            started = time.perf_counter()
            try:
                if job[0] == "glyph":
                    _, display, index, rows = job
                    sent = panel.define_glyph(display, index, rows)
                    target = self.glyph_writes
                else:
                    display, row, payload, partial = job
                    sent = panel.write_row(display, row, payload, partial=partial)
                    target = self.writes
            except OSError as error:
                self.errors.append(f"{name}: {error}")
                return
            if sent:
                target[name].append((time.perf_counter() - started) * 1000)

    def frame(self, jobs):
        """jobs maps a panel name to its list of writes. Returns the frame time in ms."""
        started = time.perf_counter()
        futures = [self.pool.submit(self.write_panel, name, items) for name, items in jobs.items() if items]
        for future in futures:
            future.result()
        return (time.perf_counter() - started) * 1000

    def screens(self, screens, glyphs=None, partial=False):
        """screens maps (panel, display) to five 32-byte rows; glyphs maps it to up to eight bitmaps."""
        jobs = {name: [] for name in self.panels}
        for (name, display), bitmaps in (glyphs or {}).items():
            jobs[name] += [("glyph", display, index, rows) for index, rows in enumerate(bitmaps)]
        for (name, display), rows in screens.items():
            jobs[name] += [(display, row, bytes(line), partial) for row, line in enumerate(rows)]
        return self.frame(jobs)

    def phase(self, title, frames, pause=0.0):
        """Run a generator of (screens, glyphs, partial) and record frame times."""
        banner = {surface: blank() for surface in self.surfaces}
        for surface in self.surfaces:
            banner[surface][2] = bytearray(title.upper().center(WIDTH)[:WIDTH].encode())
        self.screens(banner)
        time.sleep(0.6)
        counts = {name: (len(self.writes[name]), len(self.glyph_writes[name])) for name in self.panels}
        times, started = [], time.perf_counter()
        for screens, glyphs, partial in frames:
            times.append(self.screens(screens, glyphs, partial))
            if pause:
                time.sleep(pause)
        total = time.perf_counter() - started
        rows = {name: len(self.writes[name]) - counts[name][0] for name in self.panels}
        glyph_count = {name: len(self.glyph_writes[name]) - counts[name][1] for name in self.panels}
        self.phases.append({
            "phase": title, "frames": len(times), "seconds": round(total, 2),
            "frame_ms_median": round(statistics.median(times), 1) if times else None,
            "frame_ms_max": round(max(times), 1) if times else None,
            "rows": rows, "glyphs": glyph_count,
            "rows_per_second": {name: round(count / total, 1) for name, count in rows.items()} if total else {},
        })
        print(f"{title}: {len(times)} frames in {total:.1f} s, frame median "
              f"{self.phases[-1]['frame_ms_median']} ms, max {self.phases[-1]['frame_ms_max']} ms", flush=True)

    def summary(self):
        result = {"panels": list(self.panels), "phases": self.phases, "errors": self.errors, "write_ms": {}}
        for name in self.panels:
            values = sorted(self.writes[name])
            glyphs = sorted(self.glyph_writes[name])
            result["write_ms"][name] = {
                "rows": len(values),
                "median": round(statistics.median(values), 1) if values else None,
                "p95": round(values[int(len(values) * .95) - 1], 1) if values else None,
                "max": round(values[-1], 1) if values else None,
                "glyph_writes": len(glyphs),
                "glyph_median": round(statistics.median(glyphs), 1) if glyphs else None,
            }
        return result


def blank():
    return [bytearray(b" " * WIDTH) for _ in range(ROWS)]


def random_bitmap(rng):
    return tuple(rng.randrange(32) for _ in range(8))


# Phases ----------------------------------------------------------------------------------------------------

def checkerboard_storm(desk, frames):
    """Every row of every screen changes every frame: inverse-video checkerboard with text punched through."""
    rng = random.Random(1)
    for step in range(frames):
        screens = {}
        for surface in desk.surfaces:
            rows = blank()
            for row in range(ROWS):
                for column in range(WIDTH):
                    inverse = (row + column + step) % 2 == 0
                    code = rng.randrange(0x21, 0x7E)
                    rows[row][column] = code | (0x80 if inverse else 0)
            screens[surface] = rows
        yield screens, None, False


def glyph_churn(desk, frames):
    """All eight custom characters are redefined on every screen every frame, and every cell shows one."""
    rng = random.Random(2)
    for step in range(frames):
        glyphs, screens = {}, {}
        for surface in desk.surfaces:
            glyphs[surface] = [random_bitmap(rng) for _ in range(SLOTS)]
            screens[surface] = [bytearray(slot((row * 3 + column + step) % SLOTS) for column in range(WIDTH))
                                for row in range(ROWS)]
        yield screens, glyphs, False


def counters(desk, frames):
    """One fast counter per row, sent as changed characters only."""
    for step in range(frames):
        screens = {}
        for index, surface in enumerate(desk.surfaces):
            rows = blank()
            for row in range(ROWS):
                value = (step * (row + 1) * 7 + index * 13) % 100000
                text = f"{surface[0].upper()}{surface[1]} R{row} {value:05d} {'#' * (step % 12):<12}"
                rows[row][:len(text)] = text.encode()[:WIDTH]
            screens[surface] = rows
        yield screens, None, True


def marquee(desk, frames):
    """A long sentence runs across the whole desk on three rows at different speeds."""
    span = len(desk.surfaces) * WIDTH
    text = (SENTENCE * (span // len(SENTENCE) + 3))
    for step in range(frames):
        screens = {surface: blank() for surface in desk.surfaces}
        for row, speed in ((1, 1), (2, 2), (3, 3)):
            offset = (step * speed) % len(SENTENCE)
            line = text[offset:offset + span]
            if row == 2:
                line = bytes(code | 0x80 for code in line)
            for index, surface in enumerate(desk.surfaces):
                screens[surface][row] = bytearray(line[index * WIDTH:(index + 1) * WIDTH])
        yield screens, None, False


def screensavers(desk, seconds_each, speed):
    route = tuple(desk.surfaces)
    for name, pattern in SCREENSAVER_PATTERNS.items():
        if not pattern.glyphs or pattern.live:
            continue
        glyphs = {surface: GLYPH_SETS[pattern.glyphs] for surface in route}
        frames = pattern.frames(route, gap_frames=2)
        deadline = time.perf_counter() + seconds_each
        first = True
        for frame in frames:
            if time.perf_counter() > deadline:
                break
            screens = {surface: [bytearray(frame.get((*surface, row), b" " * WIDTH)) for row in range(ROWS)]
                       for surface in route}
            yield screens, glyphs if first else None, False
            first = False
            time.sleep(pattern.interval / speed)


def focus_views(desk, frames):
    """The nearby-panel pictures, all moving at once with fresh custom characters on every change."""
    makers = (
        lambda t: wheel_view("gain", (0.2 * cos(t), 0.2 * sin(t), -0.1 * cos(t))),
        lambda t: rgb_view("lift", (0.05 * sin(t), 0.05 * cos(t), -0.05 * sin(t))),
        lambda t: contrast_view(1 + 0.6 * sin(t), 0.435 + 0.2 * cos(t)),
        lambda t: tone_ruler_view(1 + 0.6 * sin(t), 0.435),
        lambda t: saturation_view(50 + 45 * sin(t)),
        lambda t: hue_view(50 + 40 * sin(t)),
    )
    for step in range(frames):
        t = tau * step / 40
        screens, glyphs = {}, {}
        for index, surface in enumerate(desk.surfaces):
            rows, bitmaps = makers[(index + step // 20) % len(makers)](t).payload()
            screens[surface] = [bytearray(row) for row in rows]
            glyphs[surface] = list(bitmaps)
        yield screens, glyphs, False


def flashes(desk, frames):
    """Alternate fully lit screens with dark ones."""
    for step in range(frames):
        code = 0xA0 if step % 2 == 0 else 0x20
        yield {surface: [bytearray([code] * WIDTH) for _ in range(ROWS)] for surface in desk.surfaces}, None, False


def report_on_panels(desk, result):
    lines = ["STRESS TEST DONE", f"errors {len(result['errors'])}"]
    for name, stats in result["write_ms"].items():
        lines.append(f"{name} {stats['rows']}r med {stats['median']} max {stats['max']}ms")
    screens = {}
    for index, surface in enumerate(desk.surfaces):
        rows = blank()
        for row, text in enumerate(lines[index * ROWS:(index + 1) * ROWS] if index else lines[:ROWS]):
            rows[row][:len(text[:WIDTH])] = text[:WIDTH].encode()
        screens[surface] = rows
    desk.screens(screens)


def open_panels():
    panels = {}
    for name in ORDER:
        panel = ElementPanel(name)
        try:
            panel.__enter__()
        except OSError as error:
            print(f"{name}: not opened ({error})", flush=True)
            continue
        panels[name] = panel
    return panels


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="shorter phases")
    parser.add_argument("--log", type=Path, help="write the JSON summary here")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        raise SystemExit("The Element panels need Windows HID")
    if tangent_hub_running():
        raise SystemExit("Close Tangent Hub first")
    scale = 0.4 if args.quick else 1
    panels = open_panels()
    if not panels:
        raise SystemExit("No Element panels found")
    desk = Desk(panels)
    print("Surfaces:", desk.surfaces, flush=True)
    try:
        desk.phase("Checkerboard storm", checkerboard_storm(desk, int(60 * scale)))
        desk.phase("Glyph churn", glyph_churn(desk, int(40 * scale)))
        desk.phase("Counters", counters(desk, int(300 * scale)))
        desk.phase("Marquee", marquee(desk, int(160 * scale)))
        desk.phase("Screensavers x2", screensavers(desk, 4 * scale, 2))
        desk.phase("Focus views", focus_views(desk, int(120 * scale)))
        desk.phase("Flashes", flashes(desk, 16))
        result = desk.summary()
        report_on_panels(desk, result)
    finally:
        desk.pool.shutdown()
        for panel in panels.values():
            panel.close()
    print(json.dumps(result, indent=2))
    if args.log:
        args.log.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

"""Loop every screensaver and every panel appearance Nudge can draw on the Element OLEDs.

Windows only, with Nudge and Tangent Hub closed. Press Ctrl+C to stop.

    python tools/display_showcase.py [--loops N] [--seconds S] [--section NAME]
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from math import cos, sin, tau
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from element_display import ElementPanel, tangent_hub_running  # noqa: E402
from element_glyphs import GLYPH_SETS  # noqa: E402
from element_hid import ELEMENT_GEOMETRY  # noqa: E402
from element_idle import SIGNATURE, VERSION_LABEL  # noqa: E402
from element_layout import TK_A, ElementLayout, line  # noqa: E402
from element_patterns import SCREENSAVER_PATTERNS, render  # noqa: E402
from element_settings import Preferences  # noqa: E402
from element_spread import (contrast_view, hue_view, rgb_view, saturation_view, tone_ruler_view,  # noqa: E402
                            tone_view, wheel_view)
import screensaver_playthrough  # noqa: E402
from ofx_scenes import ofx_layout_scenes  # noqa: E402

ORDER = ("bt", "mf", "tk", "kb")
WIDTH, ROWS = 32, 5
BLANK = b" " * WIDTH


class Output:
    """Writes whole-desk frames, only the rows that changed, one thread per panel."""

    def __init__(self, panels):
        self.panels = panels
        self.surfaces = tuple((name, display) for name in ORDER if name in panels
                              for display in range(ELEMENT_GEOMETRY[name].displays))
        self.pool = ThreadPoolExecutor(max_workers=max(1, len(panels)))
        self.shown = {}
        self.glyphs = {}

    def load_glyphs(self, surface, bitmaps):
        name, display = surface
        if name not in self.panels or self.glyphs.get(surface) == tuple(bitmaps):
            return
        for index, rows in enumerate(bitmaps):
            self.panels[name].define_glyph(display, index, rows)
        self.glyphs[surface] = tuple(bitmaps)

    def show(self, frame, glyphs=None):
        """frame maps (panel, display, row) to 32 bytes; missing rows are blanked."""
        pending = {}
        for surface, bitmaps in (glyphs or {}).items():
            if surface[0] in self.panels:
                pending.setdefault(surface[0], []).append(("glyphs", surface, bitmaps))
        for name, display in self.surfaces:
            for row in range(ROWS):
                key = name, display, row
                payload = bytes(frame.get(key, BLANK))[:WIDTH].ljust(WIDTH)
                if self.shown.get(key) != payload:
                    pending.setdefault(name, []).append(("row", key, payload))
                    self.shown[key] = payload

        def run(items):
            for kind, key, value in items:
                if kind == "glyphs":
                    self.load_glyphs(key, value)
                else:
                    self.panels[key[0]].write_row(key[1], key[2], value)

        for job in [self.pool.submit(run, items) for items in pending.values()]:
            job.result()

    def title(self, text, detail="", seconds=1.6):
        frame = {}
        for name, display in self.surfaces:
            frame[name, display, 1] = text.upper().center(WIDTH)[:WIDTH].encode()
            frame[name, display, 3] = detail.center(WIDTH)[:WIDTH].encode()
        self.show(frame)
        time.sleep(seconds)


def signed(frame, route):
    key = (*route[-1], 4)
    current = bytearray(frame.get(key, BLANK))
    current[-len(SIGNATURE) - 1:] = b" " + SIGNATURE
    return frame | {key: bytes(current)}


def as_frame(item, route, current):
    if isinstance(item, dict):
        return current | item
    return current | render(item, route)


# Sections --------------------------------------------------------------------------------------------------

def screensavers(out, seconds, classic=False):
    route = out.surfaces
    for key, pattern in SCREENSAVER_PATTERNS.items():
        shown = SCREENSAVER_PATTERNS["split_pulse"] if classic and pattern.glyphs else pattern
        detail = f"classic plays {shown.title}" if shown is not pattern else ("custom characters" if pattern.glyphs
                                                                               else "text characters")
        out.title(pattern.title, detail)
        glyphs = {surface: GLYPH_SETS[shown.glyphs] for surface in route} if shown.glyphs else None
        current, deadline, first = {}, time.monotonic() + seconds, True
        while time.monotonic() < deadline:
            frames = (shown.frames(route) if shown is SCREENSAVER_PATTERNS["code_rain"]
                      else shown.frames(route, gap_frames=2))
            for item in frames:
                if time.monotonic() >= deadline:
                    break
                started = time.monotonic()
                if shown.live is not None:
                    current = shown.live(route, time.localtime())
                else:
                    current = as_frame(item, route, current)
                out.show(current if classic else signed(current, route), glyphs if first else None)
                first = False
                time.sleep(max(0, shown.interval - (time.monotonic() - started)))


def playthrough_scenes(out, seconds):
    for mode in ("ascii", "slow-scenes", "abstract", "code", "snail"):
        for name, frames, interval in screensaver_playthrough.sequences(mode):
            out.title(name, "playthrough scene")
            deadline = time.monotonic() + seconds
            for frame in frames:
                if time.monotonic() >= deadline:
                    break
                started = time.monotonic()
                out.show({key: value for key, value in frame.items() if key[0] in out.panels})
                time.sleep(max(0, interval - (time.monotonic() - started)))


def version_card(out):
    out.title("Startup", "version card")
    frame = {}
    for name, display in out.surfaces:
        frame[name, display, 2] = VERSION_LABEL.center(WIDTH)
    out.show(frame)
    time.sleep(2)
    for row in range(1, ROWS):
        out.show({(name, display, row): VERSION_LABEL.center(WIDTH) for name, display in out.surfaces})
        time.sleep(0.15)
    time.sleep(1)


class Host:
    def button(self, panel, index, pressed):
        return True

    def move_encoder(self, panel, index, delta):
        return True


def layout_frame(layout):
    return {(name, display, row): layout.feedback(name, display, row)
            for name in ORDER for display in range(ELEMENT_GEOMETRY[name].displays) for row in range(ROWS)}


def primary(layout, now=0.0):
    layout.set_active(True, now)
    layout.advance(now)
    layout.on_display("bt", 0, 0, line("Master Menu A"))
    layout.advance(now + 0.1)
    for panel, row, text in (
            ("kb", 0, "Primary"), ("kb", 1, " Lift       Gamma       Gain"),
            ("kb", 2, " Contrast    Pivot     Lum Mix"), ("kb", 3, "Saturation    Hue  Master Offset"),
            ("kb", 4, "R Offset   G Offset   B Offset"), ("bt", 0, "Primary"),
            ("bt", 3, "                       Primary >"), ("mf", 0, "Menu A"),
            ("mf", 1, "Add Serial  Add Par.  Add Layer"), ("mf", 4, "Prev Node  Next Node   Base Mem"),
            ("tk", 1, "  Lift      Gamma      Gain"), ("tk", 2, "         DaVinci Resolve")):
        layout.on_display(panel, 0, row, line(text))
    layout.advance(now + 0.2)


def press(layout, panel, index, now):
    layout.input(panel, {"buttons": 1 << index, "deltas": ()}, now)
    layout.input(panel, {"buttons": 0, "deltas": ()}, now + 0.05)


def layout_scenes():
    """Yield (title, detail, layout) for each panel appearance the layout can draw."""
    def fresh(**preferences):
        layout = ElementLayout(Host(), lambda *_: None)
        layout.apply_preferences(Preferences(**preferences))
        return layout

    layout = fresh()
    layout.set_page("paused", 0)
    layout.set_active(True, 0)
    yield "Waiting", "no Resolve page", layout
    layout = fresh()
    primary(layout)
    yield "Color", "Primary A, Nudge Tk", layout
    for bank in ("Primary Adj", "Curves", "Log", "PowerWindow", "HSL Qualifier", "Gallery/Wipe Position"):
        layout.on_display("kb", 0, 0, line(bank))
        layout.advance(1)
        yield "Color", f"Kb {bank}", layout
    layout = fresh()
    primary(layout)
    layout.tool_keys = True
    layout.refresh_controls()
    yield "Color", "Bt keys", layout
    layout.tool_keys, layout.tracker_keys = False, True
    layout.refresh_controls()
    yield "Color", "Bt tracker", layout
    layout = fresh()
    primary(layout)
    layout.mf_bank = 18
    layout.refresh_controls()
    yield "Color", "Mf bank", layout
    layout = fresh(tk_layout="baselight")
    primary(layout)
    yield "Color", "Baselight-style Tk", layout
    press(layout, "tk", TK_A, 2)
    yield "Color", "Baselight A: standard wheels", layout
    layout = fresh(tk_a_action="offset")
    primary(layout)
    yield "Color", "Tk A offers Offset", layout
    press(layout, "tk", TK_A, 2)
    yield "Color", "Tk A Offset mode", layout
    layout = fresh(tk_a_action="cursor")
    primary(layout)
    press(layout, "tk", TK_A, 2)
    yield "Any page", "Tk A cursor control", layout
    def color_layout():
        layout = fresh()
        primary(layout)
        return layout

    yield from ofx_layout_scenes(color_layout)
    layout = fresh()
    layout.set_page("edit", 0)
    layout.set_active(True, 0)
    yield "Edit", "markers and jog", layout
    layout.show_marker_status("Marker added", 1)
    yield "Edit", "marker status", layout
    layout = fresh(tk_layout="baselight")
    layout.set_page("edit", 0)
    layout.set_active(True, 0)
    yield "Edit", "Baselight-style reframe", layout


def panel_screens(out, seconds):
    for title, detail, layout in layout_scenes():
        out.title(title, detail, 1.2)
        try:
            frame = layout_frame(layout)
        except Exception as error:  # A scene that cannot be drawn is reported and skipped.
            print(f"{title} / {detail}: {error}", flush=True)
            continue
        out.show(frame)
        time.sleep(seconds)


def nearby_panels(out, seconds):
    views = (
        ("Lift wheel", lambda t: wheel_view("lift", (0.05 * cos(t), 0.05 * sin(t), -0.03 * cos(t)))),
        ("Gain RGB", lambda t: rgb_view("gain", (0.2 * sin(t), 0.15 * cos(t), -0.2 * sin(t)))),
        ("Gamma tone", lambda t: tone_view("gamma", 0.2 * sin(t))),
        ("Contrast", lambda t: contrast_view(1 + 0.6 * sin(t), 0.435 + 0.15 * cos(t))),
        ("Tone ruler", lambda t: tone_ruler_view(1 + 0.6 * sin(t), 0.435)),
        ("Saturation", lambda t: saturation_view(50 + 45 * sin(t))),
        ("Hue", lambda t: hue_view(50 + 40 * sin(t))),
    )
    for title, make in views:
        out.title("Nearby panels", title, 1.0)
        deadline, step = time.monotonic() + seconds, 0
        while time.monotonic() < deadline:
            frame, glyphs = {}, {}
            for surface in out.surfaces:
                rows, bitmaps = make(tau * step / 30).payload()
                glyphs[surface] = bitmaps
                frame.update({(*surface, row): payload for row, payload in enumerate(rows)})
            out.show(frame, glyphs)
            step += 1
            time.sleep(0.06)


SECTIONS = ("startup", "screensavers", "classic", "scenes", "panels", "nearby")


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


def run(out, sections, seconds):
    for section in sections:
        print(f"Section: {section}", flush=True)
        if section == "startup":
            version_card(out)
        elif section == "screensavers":
            out.title("Screensavers", "new style, signed", 2)
            screensavers(out, seconds)
        elif section == "classic":
            out.title("Classic Nudge", "how 1.2.13 looked", 2)
            screensavers(out, seconds / 2, classic=True)
        elif section == "scenes":
            playthrough_scenes(out, seconds)
        elif section == "panels":
            out.title("Panel screens", "every layout", 2)
            panel_screens(out, max(2.5, seconds / 3))
        elif section == "nearby":
            nearby_panels(out, seconds / 2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loops", type=int, default=0, help="stop after this many loops (0 = until Ctrl+C)")
    parser.add_argument("--seconds", type=float, default=8, help="seconds per screensaver or scene")
    parser.add_argument("--section", choices=SECTIONS, action="append", help="play only these sections")
    parser.add_argument("--hold", metavar="TEXT", help="show the first panel screen whose title or detail contains "
                        "TEXT and hold it until Ctrl+C, e.g. --hold Curves")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        raise SystemExit("The Element panels need Windows HID")
    if tangent_hub_running():
        raise SystemExit("Close Tangent Hub first")
    panels = open_panels()
    if not panels:
        raise SystemExit("No Element panels found")
    out = Output(panels)
    print("Surfaces:", out.surfaces, flush=True)
    loop = 0
    try:
        if args.hold and args.hold.casefold() == "code-chart":
            # Every built-in character: label on row 0, 32 consecutive codes on each of rows 1 to 4.
            frame, start = {}, 0
            for surface in out.surfaces:
                first = start % 256
                frame[(*surface, 0)] = f"{surface[0]}{surface[1]} codes {first:02X}-{first + 127:02X}".ljust(WIDTH).encode()
                for row in range(1, ROWS):
                    frame[(*surface, row)] = bytes((start + column) % 256 for column in range(WIDTH))
                    start += WIDTH
            out.show(frame)
            print("Holding code chart", flush=True)
            while True:
                time.sleep(1)
        if args.hold and args.hold.casefold() == "curve-pictures":
            views = [contrast_view(1.5, 0.435), tone_view("gamma", 0.15), contrast_view(0.7, 0.3),
                     tone_view("lift", -0.1), tone_ruler_view(1.5, 0.435)]
            frame, glyphs = {}, {}
            for surface, view in zip(out.surfaces, views):
                rows, bitmaps = view.payload()
                glyphs[surface] = bitmaps
                frame.update({(*surface, row): payload for row, payload in enumerate(rows)})
            out.show(frame, glyphs)
            print("Holding curve pictures", flush=True)
            while True:
                time.sleep(1)
        if args.hold:
            for title, detail, layout in layout_scenes():
                if args.hold.casefold() in f"{title} {detail}".casefold():
                    out.show(layout_frame(layout))
                    print(f"Holding {title} / {detail}", flush=True)
                    while True:
                        time.sleep(1)
            raise SystemExit(f"No panel screen matches {args.hold!r}")
        while not args.loops or loop < args.loops:
            loop += 1
            print(f"Loop {loop}", flush=True)
            run(out, args.section or SECTIONS, args.seconds)
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        out.pool.shutdown()
        for panel in panels.values():
            panel.close()


if __name__ == "__main__":
    main()

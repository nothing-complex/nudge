"""Show the nearby-panel readouts on the Element panels: grading, Edit reframes and OFX dials.

Each scene puts the normal labels up, then plays a control turning: the panels beside it switch
to the firmware cell grid and show the value, then hand back after the hold. Windows only, with
Nudge and Tangent Hub closed.

    python tools/readout_tour.py [--seconds 5] [--title 1.5] [--dry] [--render FOLDER]
"""

import argparse
from decimal import Decimal
from functools import partial
from math import sin, tau
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from element_idle import PanelScreens  # noqa: E402
from element_settings import Preferences  # noqa: E402
from element_spread import spread  # noqa: E402
import element_spread_grid as grid  # noqa: E402

PANELS = ("bt", "mf", "tk", "kb")
HOLD = 1.5
STEP = 0.15


def base_frames():
    from display_showcase import Host, layout_frame, primary
    from element_layout import ElementLayout
    from ofx_scenes import show_effect

    def fresh():
        layout = ElementLayout(Host(), lambda *_: None)
        layout.apply_preferences(Preferences())
        return layout

    color = fresh()
    primary(color)
    edit = fresh()
    edit.set_page("edit", 0)
    edit.set_active(True, 0)
    glow = fresh()
    primary(glow)
    show_effect(glow, "Glow")
    grain = fresh()
    primary(grain)
    show_effect(grain, "Film Grain")
    return {name: layout_frame(layout) for name, layout in
            (("color", color), ("edit", edit), ("glow", glow), ("grain", grain))}


def wheel(name, neutral, size):
    fields = tuple(f"{name}_{channel}" for channel in "rgb")

    def values(t):
        return {fields[0]: Decimal(f"{neutral + size * sin(tau * t):.4f}"),
                fields[1]: Decimal(f"{neutral + size * 0.4 * sin(tau * t + 2):.4f}"),
                fields[2]: Decimal(f"{neutral - size * 0.8 * sin(tau * t + 1):.4f}")}
    return lambda route, source, t: spread(route, source, fields, values(t))


def single(field, values):
    return lambda route, source, t: spread(route, source, (field,), values(t))


def reframe(names, curves):
    def pictures(route, source, t):
        recent = [(name, f"{curve(t):.3f}".rstrip("0").rstrip(".")) for name, curve in zip(names, curves)]
        return grid.place(route, source, [grid.reframe_rows(recent)])
    return pictures


def ofx_slider(t, start=Decimal("0.700")):
    value = start + Decimal(f"{0.25 * sin(tau * t / 2):.3f}")
    return {"source": "kb", "effect": "Glow", "page": 1, "count": 3, "short": "Threshold", "label": "Threshold",
            "kind": "slider", "value": value, "start": start,
            "others": [("Spread", "0.500"), ("Gain", "1.000"), ("Blend", "1.000")]}


def ofx_option(t):
    presets = ("35mm 200T", "35mm 500T", "16mm 200T", "16mm 500T", "8mm")
    return {"source": "kb", "effect": "Film Grain", "page": 1, "count": 2, "short": "Preset", "label": "Grain Preset",
            "kind": "option", "value": presets[int(t * 3) % len(presets)], "start": presets[0],
            "others": [("Size", "1.000"), ("Strength", "0.500"), ("Softness", "0.200")]}


SCENES = (
    ("Lift wheel", "Tk ball, nearby panels", "color", "tk", wheel("lift", 0.0, 0.06)),
    ("Gain wheel", "Kb knobs", "color", "kb", wheel("gain", 1.0, 0.15)),
    ("Contrast", "and pivot", "color", "kb", single("contrast", lambda t: {
        "contrast": Decimal(f"{1 + 0.6 * sin(tau * t):.3f}"), "pivot": Decimal("0.435")})),
    ("Saturation", "grey to vivid", "color", "kb", single("saturation", lambda t: {
        "saturation": Decimal(f"{50 + 45 * sin(tau * t):.1f}")})),
    ("Hue", "red leans", "color", "kb", single("hue", lambda t: {"hue": Decimal(f"{50 + 30 * sin(tau * t):.1f}")})),
    ("Edit reframe", "zoom and position", "edit", "kb", reframe(
        ("Zoom", "Position X", "Rotation"), (lambda t: 1 + 0.5 * sin(tau * t), lambda t: 400 * sin(tau * t / 2),
                                             lambda t: 0.0))),
    ("Edit rotation", "Tk ring", "edit", "tk", reframe(
        ("Rotation", "Zoom"), (lambda t: 45 * sin(tau * t), lambda t: 1.0))),
    ("OFX Glow", "Threshold slider", "glow", "kb",
     lambda route, source, t: grid.place(route, source, [grid.ofx_rows(ofx_slider(t))])),
    ("OFX Film Grain", "Preset dropdown", "grain", "kb",
     lambda route, source, t: grid.place(route, source, [grid.ofx_rows(ofx_option(t))])),
)


def title_rows(screens, text, detail):
    rows = dict(screens.blank_rows)
    for name, display in screens.surfaces:
        rows[name, display, 1] = text.upper().center(32)[:32].encode("ascii")
        rows[name, display, 3] = detail.center(32)[:32].encode("ascii")
    return rows


def run(screens, seconds, title_seconds, snapshot=None, log=print, clock=time.monotonic, sleep=time.sleep):
    bases = base_frames()
    for index, (title, detail, base, source, pictures) in enumerate(SCENES, 1):
        log(f"{index}/{len(SCENES)} {title}: {detail}")
        screens.override(title_rows(screens, title, f"{detail} ({index}/{len(SCENES)})"), clock())
        sleep(title_seconds)
        screens.override(None, clock())
        for (name, display, row), payload in bases[base].items():
            if (name, display) in screens.surfaces:
                screens.display(name, display, row, bytes(payload)[:32].ljust(32))
        sleep(0.6)
        started = clock()
        shot = False
        while (now := clock()) - started < seconds:
            t = (now - started) / seconds
            screens.show_spread(source, pictures(screens.surfaces, source, t), now, HOLD)
            if snapshot and not shot and t > 0.3:
                snapshot(title, dict(screens.shown_rows))
                shot = True
            sleep(STEP)
        while screens.borrowed and clock() - started < seconds + HOLD + 2:
            screens.advance(clock())
            sleep(0.05)
        sleep(0.8)
    screens.override(title_rows(screens, "Readout tour done", ""), clock())
    sleep(title_seconds)
    screens.override(dict(screens.blank_rows), clock())


def render(folder, shots):
    from PIL import Image, ImageDraw
    from element_patterns import DISPLAY_ROUTE
    from render_oled_mockups import BACKGROUND
    from oled_emulator import draw_screen, surface_levels
    cards = []
    for title, rows in shots:
        screens = [draw_screen(surface_levels(rows, surface), 2) for surface in DISPLAY_ROUTE]
        gap = 12
        card = Image.new("RGB", (sum(s.width for s in screens) + gap * 6, screens[0].height + 44), BACKGROUND)
        ImageDraw.Draw(card).text((12, 8), title, fill=(230, 236, 244))
        x = gap
        for screen in screens:
            card.paste(screen, (x, 30))
            x += screen.width + gap
        cards.append(card)
    sheet = Image.new("RGB", (cards[0].width, sum(c.height for c in cards)), BACKGROUND)
    y = 0
    for card in cards:
        sheet.paste(card, (0, y))
        y += card.height
    Path(folder).mkdir(parents=True, exist_ok=True)
    sheet.save(Path(folder) / "readouts.png")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--title", type=float, default=1.5)
    parser.add_argument("--dry", action="store_true", help="print writes instead of opening panels")
    parser.add_argument("--render", help="with --dry, save a picture of each scene to this folder")
    args = parser.parse_args(argv)
    if args.dry:
        writes, shots, now = [], [], [0.0]
        screens = PanelScreens(lambda *row, **_: writes.append(row), PANELS, enabled=False)

        def sleep(seconds):
            now[0] += seconds
        run(screens, args.seconds, args.title, snapshot=lambda *shot: shots.append(shot),
            clock=lambda: now[0], sleep=sleep)
        print(f"{len(writes)} writes, {sum(1 for row in writes if isinstance(row[2], tuple))} grid writes")
        if args.render:
            render(args.render, shots)
        return
    from element_workers import PanelWorkers
    with PanelWorkers(PANELS, log=print) as workers:
        deadline = time.monotonic() + 8
        while len(workers.sessions()) < len(PANELS) and time.monotonic() < deadline:
            time.sleep(0.1)
        connected = tuple(name for name in PANELS if name in workers.sessions())
        print("Connected:", ", ".join(connected) or "none")
        if not connected:
            return
        screens = PanelScreens(workers.display, connected, enabled=False, prioritize_live=True,
                               animate=partial(workers.display, partial=True))
        try:
            run(screens, args.seconds, args.title)
        except KeyboardInterrupt:
            screens.override(dict(screens.blank_rows), time.monotonic())
        deadline = time.monotonic() + 3
        while any(workers.pending[name] for name in connected) and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.3)


if __name__ == "__main__":
    main()

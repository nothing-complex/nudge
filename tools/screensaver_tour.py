"""Play every working screensaver on the Element panels in turn, through Nudge's own display path.

Windows only, with Nudge and Tangent Hub closed. Each pattern shows its name first, then plays.

    python tools/screensaver_tour.py [--seconds 5] [--title 1.5] [--only name,name] [--dry]
"""

import argparse
from functools import partial
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from element_glyphs import CUSTOM_GLYPHS_WORK  # noqa: E402
from element_idle import PanelScreens  # noqa: E402
from element_patterns import SCREENSAVER_PATTERNS  # noqa: E402

PANELS = ("bt", "mf", "tk", "kb")


def working_patterns():
    return [key for key, pattern in SCREENSAVER_PATTERNS.items()
            if (CUSTOM_GLYPHS_WORK or pattern.glyphs is None) and pattern.live is None]


def title_rows(screens, text, detail):
    rows = dict(screens.blank_rows)
    for name, display in screens.surfaces:
        rows[name, display, 1] = text.upper().center(32)[:32].encode("ascii")
        rows[name, display, 3] = detail.center(32)[:32].encode("ascii")
    return rows


def tour(screens, names, seconds, title_seconds, log=print):
    for index, key in enumerate(names, 1):
        pattern = SCREENSAVER_PATTERNS[key]
        log(f"{index}/{len(names)} {pattern.title}")
        screens.draw(title_rows(screens, pattern.title, f"{index} of {len(names)}"))
        time.sleep(title_seconds)
        screens.pattern = key
        now = time.monotonic()
        screens.reset_animation(now)
        deadline = now + seconds
        while (now := time.monotonic()) < deadline:
            screens.draw_animation(now, startup=False)
            time.sleep(0.01)
    screens.draw(title_rows(screens, "Tour done", "touch nothing, panels blank next"))
    time.sleep(title_seconds)
    screens.draw(screens.blank_rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--title", type=float, default=1.5)
    parser.add_argument("--only", default="")
    parser.add_argument("--dry", action="store_true", help="print writes instead of opening panels")
    args = parser.parse_args(argv)
    names = [name for name in args.only.split(",") if name] or working_patterns()
    if args.dry:
        writes = []
        screens = PanelScreens(lambda *row, **_: writes.append(row), PANELS)
        tour(screens, names, args.seconds, args.title)
        print(f"{len(writes)} writes")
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
        screens = PanelScreens(workers.display, connected, animate=partial(workers.display, partial=True))
        try:
            tour(screens, names, args.seconds, args.title)
        except KeyboardInterrupt:
            screens.draw(screens.blank_rows)
        deadline = time.monotonic() + 3
        while any(workers.pending[name] for name in connected) and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.3)


if __name__ == "__main__":
    main()

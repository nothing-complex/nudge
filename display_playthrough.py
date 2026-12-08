"""Play a short, repeatable Element-Mf display sequence."""

import argparse
from contextlib import ExitStack
import sys
import time
from unittest.mock import patch

from element_display import DISPLAY_INTERVALS_MS, ElementPanel
from element_hid import ELEMENT_GEOMETRY


class SimulatedOutput:
    def __init__(self):
        size = ELEMENT_GEOMETRY["mf"]
        self.rows = {(screen, row): bytearray(b" " * size.columns)
                     for screen in range(size.displays) for row in range(size.rows)}

    def write_report(self, handle, report, deadline):
        _, command, screen, row, column, count = report[:6]
        assert command == 1 and 0 < count <= 32 - column
        self.rows[screen, row][column:column + count] = report[6:6 + count]


class SimulatedPanel(ElementPanel):
    def __init__(self, **options):
        super().__init__("mf", hid=SimulatedOutput(), **options)

    def __enter__(self):
        self.handle = 1
        return self

    def check_display_owner(self):
        pass

    def close(self):
        self.handle = None


def pace_label(interval):
    return f"{interval}ms" if interval else "PANEL"


def full_frame(interval, generation, screens):
    for screen in range(screens):
        side = "LEFT" if screen == 0 else "RIGHT"
        for row in range(5):
            yield screen, row, f"{pace_label(interval):<5}   {side:<5}   {generation}   ROW {row + 1}/5"


def partial_frame(generation):
    return [(1, row, f"KEEP  |  {generation}{row + 1}  |  KEEP") for row in range(5)]


def send_frame(panel, rows):
    sent = []
    for screen, row, text in rows:
        if panel.write_line(screen, row, text):
            sent.append(time.monotonic())
        if isinstance(panel, SimulatedPanel):
            assert panel.hid.rows[screen, row] == text.encode("ascii").ljust(32)
    span = round(1000 * (sent[-1] - sent[0])) if sent else 0
    completion = "simulated write" if isinstance(panel, SimulatedPanel) else "USB completion"
    print(f"  {len(sent):2} rows    {span:4} ms from first to last {completion}", flush=True)


def play(factory, partial):
    for interval in (DISPLAY_INTERVALS_MS[:1] if partial else DISPLAY_INTERVALS_MS):
        pace = f"{interval} ms pause" if interval else "Panel pace, no pause"
        print(f"\n{pace}. {'Changed characters on Mf right.' if partial else 'Complete rows.'}")
        with factory(write_interval_ms=interval, partial_rows=partial) as panel:
            if partial:
                for code in ("A", "B", "C", "D"):
                    send_frame(panel, partial_frame(code))
                    time.sleep(1.0)
            else:
                for screens in (1, 2):
                    print(f"  {'Mf left screen' if screens == 1 else 'Both Mf screens'}", flush=True)
                    for code in ("A", "B", "C"):
                        send_frame(panel, full_frame(interval, code, screens))
                        time.sleep(1.0)
    # Finish with a clean surface so the next editor session can paint its own labels.
    with factory() as panel:
        for screen in range(2):
            for row in range(5):
                panel.write_line(screen, row, "")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send the playthrough to a physical Element Mf")
    parser.add_argument("--partial", action="store_true", help="Run the separate changed-character check")
    args = parser.parse_args(argv)
    if args.live and sys.platform != "win32":
        parser.error("The physical playthrough uses Windows HID")
    try:
        if args.live:
            print("Film both Mf screens if you want to compare the changes in slow motion.")
            if input("Type START when you are ready, or press Enter to leave: ").strip().upper() != "START":
                return 0
            play(lambda **options: ElementPanel("mf", **options), args.partial)
        else:
            print("Offline simulation. No panel is opened.")
            clock = [0.0]

            def advance(seconds):
                clock[0] += seconds

            with ExitStack() as mocked:
                mocked.enter_context(patch("element_display.time.monotonic", lambda: clock[0]))
                mocked.enter_context(patch("element_display.time.sleep", advance))
                play(SimulatedPanel, args.partial)
        return 0
    except KeyboardInterrupt:
        print("\nPlaythrough stopped. You can reopen Nudge to restore your usual labels.")
        return 130
    except OSError as error:
        print(f"Display check ended: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Time Black Offset and RGB LGG knob writes against a live Resolve (Windows, development only).

Put Resolve in front on the Color page with the right palette open (Primaries Color Wheels for lift_r,
HDR Wheels for hdr_black_offset), then within the countdown run, from the repository root:

    python tools/knob_timing.py hdr_black_offset
    python tools/knob_timing.py lift_r --steps 3 --writes 40

Each mode turns the field up then back down by the same steps and reports ms per write and the value
change per step: "oneshot" starts the helper per write (1.3.1 Black Offset), "worker" uses the running
helper (1.3.1 RGB LGG, 1.3.2 fallback) and "hold" keeps one held drag per gesture (1.3.2).
"""

import argparse
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from element_focus import ResolveProjectWindow  # noqa: E402
from element_resolve import DEFAULT_READER, HdrAdjustment, RgbWorker, adjust_black_offset, hold_write  # noqa: E402


def run(mode, field, steps, writes, project, reader):
    worker = RgbWorker(str(reader)) if mode != "oneshot" else None
    times, values = [], []
    try:
        for index in range(writes):
            direction = 1 if index < writes // 2 else -1
            request = HdrAdjustment(project, 0, 0, direction * steps, time.monotonic(), field)
            started = time.perf_counter()
            if mode == "hold":
                value, status = hold_write(worker, request)
            else:
                value, status = adjust_black_offset(str(reader), request, worker)
            times.append((time.perf_counter() - started) * 1000)
            values.append(value)
            if value is None:
                print(f"  write {index}: {status}")
            time.sleep(0.016)  # about one panel report
        if mode == "hold":
            started = time.perf_counter()
            released, reason = worker.release()
            print(f"  release: {(time.perf_counter() - started) * 1000:.0f} ms -> {released.get(field, reason)}")
    finally:
        if worker is not None:
            worker.close()
    good = [value for value in values if value is not None]
    moved = [abs(float(b - a)) / steps for a, b in zip(good, good[1:]) if b != a]
    print(f"{mode:8} {field}: mean {statistics.mean(times):.0f} ms, max {max(times):.0f} ms, "
          f"{len(good)}/{writes} answered, {statistics.mean(moved) if moved else 0:.5f} per step, "
          f"first {good[0] if good else None} last {good[-1] if good else None}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("field")
    parser.add_argument("--steps", type=int, default=5)
    parser.add_argument("--writes", type=int, default=20)
    parser.add_argument("--modes", default="oneshot,worker,hold")
    parser.add_argument("--wait", type=float, default=3.0)
    parser.add_argument("--reader", default=str(DEFAULT_READER))
    args = parser.parse_args()
    time.sleep(args.wait)
    project = ResolveProjectWindow()()
    if project is None:
        sys.exit("Resolve is not the window in front")
    print(f"Resolve: {project.title}")
    for mode in args.modes.split(","):
        run(mode, args.field, args.steps, args.writes, project, Path(args.reader))
        time.sleep(0.6)


if __name__ == "__main__":
    main()

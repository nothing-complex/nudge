"""Measure three small gestures in Settings. No host or hardware writes here."""

from dataclasses import replace
from statistics import median
from threading import Lock

from element_edit_controls import JogGesture
from element_motion import GESTURE_GAP, MotionControls
from element_settings import JOG_LIMITS, motion_limits


def target(group, ripple):
    if group in ("resolve_knobs", "resolve_rgb"):
        return "kb", 0, "top-left Kb knob"
    if group == "resolve_offset" or (group == "jog" and not ripple):
        return "mf", 2, "Mf ring"
    if group.endswith("_balls") or group == "jog":
        return ("ripple", 0, "left Ripple ball") if ripple else ("tk", 0, "left Tk ball")
    return ("ripple", 2, "left Ripple dial") if ripple else ("tk", 2, "left Tk ring")


class Calibration:
    """Worker records bounded raw movements. The UI collects completed samples."""

    def __init__(self, group, ripple, start):
        self.panel, self.axis, self.label = target(group, ripple)
        self.group = group
        self.field = "sensitivity" if group.startswith("resolve_") else "nudge_counts"
        self.start = start
        self.lock = Lock()
        self.session = None
        self.samples = []
        self.pending = []
        self.error = ""

    def _finish(self, now):
        if self.pending and now - self.pending[-1][0] >= 0.5:
            self.samples.append(tuple(self.pending))
            self.pending.clear()

    def feed(self, panel, report, session, when):
        if panel != self.panel or when < self.start:
            return
        with self.lock:
            if self.error:
                return
            if self.session is not None and session != self.session:
                self.error = "Panel reconnected. Start again."
                return
            self.session = session
            self._finish(when)
            if len(self.samples) >= 3 or len(report["deltas"]) <= self.axis:
                return
            delta = report["deltas"][self.axis]
            if not delta:
                return
            if self.pending and (when - self.pending[-1][0] >= GESTURE_GAP or delta * self.pending[-1][1] < 0):
                self.error = "Use one smooth move, then pause for a second."
            elif len(self.pending) >= 256:
                self.error = "Try a shorter movement."
            else:
                self.pending.append((when, delta))

    def snapshot(self, now):
        with self.lock:
            self._finish(now)
            return tuple(self.samples), bool(self.pending), self.error

    def recommend(self, samples, preferences, strength=3):
        """Replay the recorded reports against the draft response, including its deadzone."""
        if len(samples) != 3:
            raise ValueError("Record three movements first.")
        response = getattr(preferences, self.group)
        if self.field == "sensitivity":
            motion = MotionControls("resolve")
            motion.responses["sample"] = replace(response, sensitivity=1)
            totals = []
            for sample in samples:
                motion.clear()
                totals.append(sum(abs(motion.move(self.panel, self.axis, delta, at, "sample"))
                                  for at, delta in sample))
            amount = median(totals)
            if not amount:
                raise ValueError("Reduce the deadzone or make larger movements.")
            low, high = motion_limits(self.group)[self.field]
            return round(max(low, min(high, strength / amount)), 2)

        # Prefer exactly one frame or jump on at least two samples. Leave a
        # small margin below the median travel, without changing long sweeps.
        ideal = 0.85 * median(sum(abs(delta) for _, delta in sample) for sample in samples)
        low, high = JOG_LIMITS[self.field]
        choices = []
        for threshold in range(low, high + 1):
            hits = 0
            for sample in samples:
                gesture = JogGesture(1, sample[0][0], response=replace(response, nudge_counts=threshold))
                if self.group == "jog":
                    steps = sum(gesture.turn(abs(delta), at) for at, delta in sample)
                else:
                    spacing = getattr(preferences, self.group + "_spacing")
                    steps = sum(gesture.jump_steps(abs(delta), at, spacing) for at, delta in sample)
                hits += steps == 1
            if hits >= 2:
                choices.append((-hits, abs(threshold - ideal), threshold))
        if not choices:
            raise ValueError("Try three more similar, small movements.")
        return min(choices)[2]

"""Edit-page jog response, navigation targets, and clip framing controls."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import math

from element_settings import JogResponse


TK_NAVIGATION = {2: "cuts", 5: "markers", 8: "clip"}
MARKER_COLOR_ORDER = (
    "Blue", "Green", "Red", "Yellow", "Cyan", "Pink", "Purple", "Fuchsia",
    "Rose", "Sky", "Mint", "Sand", "Lavender", "Lemon", "Cocoa", "Cream",
)
JOG_NUDGE_LIMIT_COUNTS = 55
JOG_SWEEP_START_COUNTS = 90
JOG_RAMP_START_COUNTS = 32
JOG_HALF_TURN_COUNTS = 294
JOG_RAMP_START_SPEED = 170
JOG_RAMP_FULL_SPEED = 400
TK_JUMP_SPACING = 8


@dataclass
class JogGesture:
    direction: int
    last_at: float
    travel: int = 0
    speed: float = 0.0
    frame_credit: float = 0.0
    navigation_credit: int | None = None
    response: JogResponse = JogResponse()

    def turn(self, counts, now):
        elapsed = now - self.last_at
        self.last_at = now
        self.travel = min(JOG_HALF_TURN_COUNTS, self.travel + counts)
        if elapsed > 0:
            # Smooth timing variation between reports without delaying the first frame.
            weight = elapsed / (elapsed + 0.06)
            self.speed += weight * (min(600, counts / elapsed) - self.speed)

        travel = max(0, self.travel - JOG_RAMP_START_COUNTS) / (JOG_HALF_TURN_COUNTS - JOG_RAMP_START_COUNTS)
        speed = max(0, min(1, (self.speed - JOG_RAMP_START_SPEED) / (JOG_RAMP_FULL_SPEED - JOG_RAMP_START_SPEED)))
        # Keep the measured nudge range at fine speed, then blend into the sweep curve.
        sweep_span = JOG_SWEEP_START_COUNTS - JOG_NUDGE_LIMIT_COUNTS
        sweep = max(0, min(1, (self.travel - JOG_NUDGE_LIMIT_COUNTS) / sweep_span))
        settings = self.response
        sweep_gain = (1 + settings.acceleration * (4 * travel ** 2 + 4 * travel * speed ** 2)) * (
            settings.nudge_counts / settings.sweep_counts
        )
        sweep_gain /= math.sqrt(1 + settings.rolloff * (travel ** 2 + speed ** 2))
        gain = 1 + sweep * (sweep_gain - 1)
        frames, self.frame_credit = divmod(self.frame_credit + counts * gain, settings.nudge_counts)
        return int(frames)

    def jump_steps(self, counts, now, spacing=TK_JUMP_SPACING):
        frames = self.turn(counts, now)
        if not frames:
            return 0
        # Cuts and markers can be far apart. Keep the first nudge and space later jumps.
        first_step = int(self.navigation_credit is None)
        credit = (self.navigation_credit or 0) + frames - first_step
        more_steps, self.navigation_credit = divmod(credit, spacing)
        return first_step + more_steps


@dataclass(frozen=True)
class Knob:
    label: str
    properties: tuple[str, ...]
    step: float
    default: float = 0
    bounds: tuple[float, float] = (-math.inf, math.inf)


REFRAME_KNOBS = (
    Knob("Zoom", ("ZoomX", "ZoomY"), 0.0075, 1, (0, 100)),
    Knob("Position X", ("Pan",), 1),
    Knob("Position Y", ("Tilt",), 1),
    # Resolve's negative angles rotate the image clockwise.
    Knob("Rotation", ("RotationAngle",), -0.1, bounds=(-360, 360)),
    Knob("Opacity", ("Opacity",), 0.5, 100, (0, 100)),
    None,
    Knob("Crop Left", ("CropLeft",), 1, bounds=(0, math.inf)),
    Knob("Crop Top", ("CropTop",), 1, bounds=(0, math.inf)),
    Knob("Crop Right", ("CropRight",), 1, bounds=(0, math.inf)),
    None,
    Knob("Crop Btm", ("CropBottom",), 1, bounds=(0, math.inf)),
    None,
)
EDIT_TK_AXES = {3: 12, 4: 13, 5: 3, 6: 1, 7: 2, 8: 0}
EDIT_TK_RESETS = {3: (12, 13), 4: (3,), 5: (1, 2), 6: (0,)}
REFRAME_CONTROLS = (*REFRAME_KNOBS,
                    Knob("Yaw", ("Yaw",), 0.005, bounds=(-1.5, 1.5)),
                    Knob("Pitch", ("Pitch",), 0.005, bounds=(-1.5, 1.5)))


def selected_video(timeline, selected=None):
    items = (timeline.GetSelectedClips() or ()) if selected is None else selected
    clips = [item for item in items if item.GetTrackTypeAndIndex()[0] == "video"]
    return clips[0] if len(clips) == 1 else None


def selection_for_navigation(items, video):
    return items[0] if len(items) == 1 else video


def enabled_video_tracks(timeline):
    return tuple(index for index in range(1, timeline.GetTrackCount("video") + 1)
                 if timeline.GetIsTrackEnabled("video", index))


def cut_points(timeline, start, length, track=None):
    points = set()
    for index in enabled_video_tracks(timeline):
        if track is not None and track != index:
            continue
        for clip in timeline.GetItemListInTrack("video", index) or ():
            points.update((clip.GetStart() - start, clip.GetEnd() - start))
    return tuple(sorted(frame for frame in points if 0 <= frame <= length))


def marker_colors(markers):
    present = {marker.get("color") for marker in markers.values() if isinstance(marker, dict)}
    return tuple(color for color in MARKER_COLOR_ORDER if color in present)


def step_between(points, offset, steps):
    if steps > 0:
        index = bisect_right(points, offset)
        return points[min(len(points) - 1, index + steps - 1)] if index < len(points) else offset
    index = bisect_left(points, offset)
    return points[max(0, index + steps)] if index else offset


def knob_values(clip, knob):
    values = {}
    for key in knob.properties:
        value = clip.GetProperty(key)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"Unavailable clip property: {key}")
        values[key] = value
    return values


def adjusted_values(knob, original, ticks, reset):
    values = dict.fromkeys(original, knob.default) if reset else original
    low, high = knob.bounds
    if len(values) == 2 and ticks:
        # Scale both axes together so a clip's current aspect ratio is retained.
        factor = math.exp(ticks * knob.step)
        highest = max(values.values())
        if highest > 0:
            factor = min(factor, high / highest)
        return {key: min(high, (max(0.01, value) if ticks > 0 and highest == 0 else value) * factor)
                for key, value in values.items()}
    return {key: max(low, min(high, value + ticks * knob.step)) for key, value in values.items()}


def display_value(values):
    numbers = tuple(values.values())
    if len(numbers) == 2 and not math.isclose(*numbers, abs_tol=0.0005):
        text = "/".join(f"{value:.2f}" for value in numbers)
        return text if len(text) <= 10 else "/".join(f"{value:.1f}" for value in numbers)
    return f"{numbers[0]:.3f}".rstrip("0").rstrip(".")

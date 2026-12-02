"""Element layout for a regular Capture One launch using its managed Tangent interface."""

from dataclasses import dataclass
import math

from element_capture_one import CaptureOneLayout, EXPOSURE, INPUT_AGE, Snapshot, label, mapped_slots
from element_focus import CAPTURE_ONE_VERSIONS
from element_layout import line


# The installed Capture One Tangent profile defines these IDs and wire step sizes.
# Divide USB report counts before applying the steps. Color Balance lightness is
# coarser in the native profile and benefits from a smaller multiplier.
@dataclass(frozen=True)
class Parameter:
    identifier: int
    step: float
    ticks_per_step: float = 4

    def delta(self, ticks):
        return min(128, max(-128, ticks)) * self.step / self.ticks_per_step


PARAMETERS = {
    "temperature": Parameter(0x01, 2.5), "tint": Parameter(0x03, 0.1),
    "shadow.x": Parameter(0x05, 0.5), "shadow.y": Parameter(0x06, 0.5), "shadow.l": Parameter(0x07, 1.75, 8),
    "mid.x": Parameter(0x08, 0.5), "mid.y": Parameter(0x09, 0.5), "mid.l": Parameter(0x0A, 1.75, 8),
    "high.x": Parameter(0x0B, 0.5), "high.y": Parameter(0x0C, 0.5), "high.l": Parameter(0x0D, 1.75, 8),
    "master.x": Parameter(0x0E, 0.5), "master.y": Parameter(0x0F, 0.5),
    "exposure": Parameter(0x26, 0.01), "contrast": Parameter(0x28, 0.1),
    "brightness": Parameter(0x2A, 0.1), "saturation": Parameter(0x2C, 0.1),
    "hdr.high": Parameter(0x2E, 0.1), "hdr.shadow": Parameter(0x30, 0.1),
    "clarity": Parameter(0x32, 0.1), "structure": Parameter(0x33, 0.1),
    "vignette": Parameter(0x37, 0.01), "sharpen.amount": Parameter(0x3F, 0.1),
    "sharpen.radius": Parameter(0x40, 0.01), "sharpen.threshold": Parameter(0x41, 0.01),
    "noise.luma": Parameter(0x42, 0.1), "noise.detail": Parameter(0x43, 1),
    "noise.color": Parameter(0x44, 0.1), "noise.single": Parameter(0x45, 0.1),
    "grain.impact": Parameter(0x46, 0.1), "grain.size": Parameter(0x47, 0.1),
    "viewer.zoom": Parameter(0x224, 0.01), "sharpen.halo": Parameter(0x22A, 0.1),
    "layer.opacity": Parameter(0x230, 0.1),
    "hdr.white": Parameter(0x250, 0.1), "hdr.black": Parameter(0x251, 0.1),
}
PARAMETER_NAMES = {value.identifier: key for key, value in PARAMETERS.items()}
COMMANDS = {
    "redo": 0x78, "cull.prev": 0x8D, "cull.next": 0x8E, "zoom.fit": 0xC4, "crop": 0x155,
    "curve.pick": 0x161, "curve.luma_pick": 0x163, "skin.pick": 0x168,
    "keystone": 0x173, "luma.range": 0x24E, "compare": 0x252,
}
BANKS = {
    "Exposure": EXPOSURE,
    "3-Way": EXPOSURE,
    "Skin Tone": ("viewer.zoom", "layer.opacity"),
    "Finishing": ("vignette", "sharpen.amount", "sharpen.radius", "sharpen.threshold", "sharpen.halo", "layer.opacity",
                  "noise.luma", "noise.detail", "noise.color", "grain.impact", "grain.size", "noise.single"),
}
LABELS = {
    "vignette": "Vignette", "sharpen.amount": "Sharp Amt", "sharpen.radius": "Sharp Rad",
    "sharpen.threshold": "Sharp Thr", "sharpen.halo": "Halo", "layer.opacity": "Layer Opac",
    "noise.luma": "Luma NR", "noise.detail": "NR Detail", "noise.color": "Color NR", "noise.single": "Pixel NR",
    "grain.impact": "Grain Amt", "grain.size": "Grain Size", "viewer.zoom": "Viewer Zoom",
}
TARGET_SETTLE = 0.12
FEEDBACK_TIMEOUT = 0.65


class CaptureOneStock(CaptureOneLayout):
    customize = True
    tool_buttons = {5: ("curve.pick", "Curve Pick"), 6: ("skin.pick", "Pick Skin"),
                    7: ("curve.luma_pick", "Luma Pick"), 8: ("luma.range", "Luma Range"),
                    9: ("crop", "Crop"), 10: ("keystone", "Keystone")}
    mf_buttons = {0: ("cull.prev", "Prev Photo"), 1: ("cull.next", "Next Photo"),
                  4: ("zoom.fit", "Zoom Fit"), 5: ("compare", "Compare"), 7: ("redo", "Redo")}
    skin_buttons = {}
    skin_axes = ((None, None, "viewer.zoom"),) * 2
    status_title = "Capture One Stock"

    def __init__(self, hub, *, layout=None, foreground=None, window_allowed=None):
        super().__init__(mapped_slots(layout, BANKS, PARAMETERS), foreground)
        self.hub = hub
        self.window_allowed = window_allowed if window_allowed is not None else self.foreground.is_primary_window
        self.target = None
        self.awaiting = {}
        self.read_after = 0
        self.primed = False
        self.status = "Waiting for native Tangent"

    def clear(self, now):
        super().clear(now)
        self.awaiting.clear()

    def reset_target(self, peer, now, *, discard=True):
        self.clear(now)
        self.snapshot = None
        self.primed = False
        self.read_after = now + TARGET_SETTLE
        if peer is not None and discard:
            peer.forget_values()

    def confirmed_foreground(self, peer, focus):
        return (focus is not None and focus.version in CAPTURE_ONE_VERSIONS
                and peer is not None and peer.ready and peer.pid == focus.process_id
                and self.foreground() == focus and self.window_allowed(focus))

    def update(self, now, sessions):
        self.hub.poll(now, sessions)
        focus = self.foreground()
        peer = self.hub.capture_one_clients.get(focus.process_id) if focus is not None else None
        confirmed = self.confirmed_foreground(peer, focus)
        target = (peer, peer.generation, focus) if confirmed else None
        if target != self.target or focus != self.focus or sessions != self.sessions:
            if self.target is not None and self.target[0] is not peer:
                self.target[0].forget_values()
            self.focus = focus
            self.sessions = sessions.copy()
            self.target = target
            self.reset_target(peer, now)
        self.status = "Waiting for native Tangent" if peer is None else "Bring main editor to front"
        if focus is not None and focus.version not in CAPTURE_ONE_VERSIONS:
            self.status = "Unsupported Capture One build"
        if confirmed:
            self.status = "Reading native controls"
            try:
                if now >= self.read_after:
                    self.sync(peer, focus, now)
            except (OSError, ValueError):
                self.hub.drop_capture_one(peer.pid)
                self.target = None
                self.reset_target(None, now)
        return focus is not None

    def sync(self, peer, focus, now):
        if not self.confirmed_foreground(peer, focus):
            return
        if not self.primed:
            peer.read_values(PARAMETER_NAMES)
            self.primed = True
            return
        for parameter, (watermark, deadline) in tuple(self.awaiting.items()):
            value, sequence = peer.values.get(parameter, (None, 0))
            if now > deadline or sequence > watermark:
                del self.awaiting[parameter]
                if now <= deadline and value is not None:
                    self.feedback[PARAMETER_NAMES[parameter]] = now + self.feedback_hold
        values = {PARAMETER_NAMES[parameter]: value for parameter, (value, _) in peer.values.items()
                  if parameter in PARAMETER_NAMES and value is not None}
        if not values:
            return
        if self.snapshot is None:
            self.fresh_since = now
        self.snapshot = Snapshot("capture-one", "", values, frozenset(values), frozenset(COMMANDS))
        self.send_pending(peer, focus, now)

    def send_pending(self, peer, focus, now):
        pending, self.pending = self.pending, []
        operations = []
        readback = set()
        action = False
        for captured, event in pending:
            if not 0 <= now - captured <= INPUT_AGE or captured < self.fresh_since:
                continue
            key = event["id"]
            if key in COMMANDS and event["reset"]:
                # Let Capture One finish changing its selection/tool before accepting another gesture.
                operations.append(("action", COMMANDS[key], 0))
                action = True
                break
            if key not in self.snapshot.values or not math.isfinite(event["delta"]):
                continue
            parameter = PARAMETERS[key]
            if event["reset"] or event["delta"]:
                operations.append(("reset" if event["reset"] else "change", parameter.identifier,
                                   parameter.delta(event["delta"])))
                readback.add(parameter.identifier)
        if not operations or not self.confirmed_foreground(peer, focus):
            return
        peer.apply(operations)
        if action:
            self.reset_target(peer, now)
        elif self.confirmed_foreground(peer, focus):
            for identifier in readback:
                self.awaiting[identifier] = peer.sequence, now + FEEDBACK_TIMEOUT
            peer.read_values(sorted(readback))

    def control_label(self, key):
        return LABELS.get(key, label(key))

    def reference_rows(self, face):
        return {("mf", 0, 0): line("Pick Skin, then click Viewer"),
                ("mf", 1, 0): line("Viewer Zoom"),
                ("mf", 1, 1): line(face("viewer.zoom"))}

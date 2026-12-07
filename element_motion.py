"""Shape encoder motion without buffering it or generating motion after release."""

from dataclasses import dataclass
import math

from element_settings import MotionResponse


GESTURE_GAP = 0.20
DEFAULT_RESPONSE = MotionResponse()


def response_gain(rate, response):
    """Fast turns gain speed, with a soft knee when rolloff is enabled."""
    speed = max(0.0, rate - 120) / 900
    blend = min(speed, 1.0)
    boost = 1 + response.acceleration * blend * blend * (3 - 2 * blend)
    return response.sensitivity * boost / math.sqrt(1 + response.rolloff * speed * speed)


@dataclass
class EncoderGesture:
    direction: int
    at: float
    deadzone_left: float


class MotionControls:
    def __init__(self, app):
        self.app = app
        self.responses = {}
        self.gestures = {}

    def apply_preferences(self, preferences):
        groups = ("knobs", "balls", "rings", "offset", "rgb") if self.app == "resolve" else ("knobs", "balls", "rings")
        responses = {group: getattr(preferences, self.app + "_" + group) for group in groups}
        if responses != self.responses:
            self.responses = responses
            self.clear()
            return True
        return False

    def clear(self):
        self.gestures.clear()

    def move(self, panel, index, movement, now, group=None):
        if not movement:
            return 0.0
        if group is None:
            is_ring = index % 3 == 2
            group = "knobs" if panel == "kb" else "rings" if is_ring else "balls"
        response = self.responses.get(group, DEFAULT_RESPONSE)
        direction = -1 if movement < 0 else 1
        if not (response.acceleration or response.rolloff or response.deadzone):
            return movement * response.sensitivity * (-1 if response.inverted else 1)
        key = group, panel, index
        gesture = self.gestures.get(key)
        elapsed = now - gesture.at if gesture else GESTURE_GAP
        if gesture is None or gesture.direction != direction or not 0 <= elapsed < GESTURE_GAP:
            gesture = self.gestures[key] = EncoderGesture(direction, now, response.deadzone)
            elapsed = 0.025
        gesture.at = now
        counts = abs(movement)
        usable = max(0.0, counts - gesture.deadzone_left)
        gesture.deadzone_left = max(0.0, gesture.deadzone_left - counts)
        rate = min(3000, counts / max(elapsed, 0.012))
        if response.inverted:
            direction = -direction
        return direction * usable * response_gain(rate, response)

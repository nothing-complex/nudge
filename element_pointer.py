"""Relative Windows mouse input from the Mf and the legacy Tk cursor mode."""

import math
import sys

WHEEL_DELTA = 120
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_WHEEL = 0x0008, 0x0010, 0x0800
BUTTON_FLAGS = {("left", True): MOUSEEVENTF_LEFTDOWN, ("left", False): MOUSEEVENTF_LEFTUP,
                ("right", True): MOUSEEVENTF_RIGHTDOWN, ("right", False): MOUSEEVENTF_RIGHTUP}
# Pixels per trackball count: small turns stay precise, quick spins cross the screen.
BALL_GAIN = 1.6
BALL_ACCELERATION = 0.22
# Ring counts per wheel notch.
RING_COUNTS_PER_NOTCH = 3


def pointer_pixels(delta):
    return delta * BALL_GAIN * (1 + abs(delta) * BALL_ACCELERATION)


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def precision_gain(x, y):
    """Keep small corrections 1:1, then blend up to the old sweep speed.

    Both axes use the same gain so acceleration doesn't bend a diagonal.
    Limit the gain on unusually large (batched) reports.
    """
    size = min(math.hypot(x, y), 12.0)
    fast = BALL_GAIN * (1 + size * BALL_ACCELERATION)
    return 1.0 + (fast - 1.0) * smoothstep((size - 2.0) / 8.0)


class Pointer:
    """Sends relative moves, wheel turns and button presses. Elsewhere than Windows it does nothing."""

    def __init__(self):
        self.available = sys.platform == "win32"
        self.reset_motion()
        # GetTickCount at the last pointer move, so OFX writes can tell these moves from the user's own.
        self.moved_at = 0
        self.clicked_at = 0  # the same for clicks and scrolls, which can change Resolve's selection
        self.tick = lambda: 0
        if self.available:
            import ctypes
            self.mouse_event = ctypes.windll.user32.mouse_event
            self.tick = ctypes.windll.kernel32.GetTickCount

    def send(self, flags, dx=0, dy=0, data=0):
        if self.available:
            self.mouse_event(flags, int(dx), int(dy), int(data) & 0xFFFFFFFF, 0)

    def reset_motion(self):
        self.remainder = [0.0, 0.0]
        self.wheel = 0.0
        self.reset_precision()

    def reset_precision(self):
        self.fraction = [0.0, 0.0]
        self.scroll_fraction = 0.0
        self.last_scroll = None
        self.scroll_activity = 0.0

    def move(self, x, y, *, precision=False):
        """x is right, y is up, in trackball counts."""
        carry = self.fraction if precision else self.remainder
        gain = precision_gain(x, y) if precision else None
        steps = []
        for axis, delta in enumerate((x, -y)):
            value = carry[axis] + (delta * gain if precision else pointer_pixels(delta))
            step = math.floor(value + 0.5) if precision else int(value)
            carry[axis] = value - step
            steps.append(step)
        dx, dy = steps
        if dx or dy:
            self.send(MOUSEEVENTF_MOVE, dx, dy)
            self.moved_at = self.tick() & 0xFFFFFFFF
        return dx, dy

    def scroll(self, counts, *, precision_at=None):
        """Only emit wheel events on ring input. Never coast into a different window."""
        if not counts:
            return 0
        if precision_at is None:
            self.wheel += counts * WHEEL_DELTA / RING_COUNTS_PER_NOTCH
            amount = int(self.wheel)
            self.wheel -= amount
        else:
            # Recent travel fades over 50 ms. Use capture time, not queue drain speed.
            dt = precision_at - self.last_scroll if self.last_scroll is not None else 0
            if dt < 0 or dt >= 0.15 or counts * self.scroll_activity < 0:
                self.scroll_activity = self.scroll_fraction = 0.0
            self.last_scroll = precision_at
            recent = abs(self.scroll_activity) * math.exp(-max(dt, 0) / 0.05)
            # Sample halfway through this report so a fast first turn can ramp up too.
            mix = smoothstep((recent + abs(counts) * 0.5 - 2) / 10)
            self.scroll_activity = math.copysign(min(16.0, recent + abs(counts)), counts)
            # Six counts per notch at a crawl, four at speed (Classic uses three).
            self.scroll_fraction += counts * (WHEEL_DELTA / 6 + mix * WHEEL_DELTA / 12)
            amount = int(self.scroll_fraction)
            self.scroll_fraction -= amount
        if amount:
            self.send(MOUSEEVENTF_WHEEL, data=amount)
            self.clicked_at = self.tick() & 0xFFFFFFFF
        return amount

    def click(self, button, pressed):
        self.send(BUTTON_FLAGS[button, pressed])
        if pressed:
            self.clicked_at = self.tick() & 0xFFFFFFFF

    def release(self):
        # The layout releases owned presses. Never release a physical mouse button here.
        self.reset_motion()

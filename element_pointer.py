"""Move the Windows mouse pointer from a panel trackball, for Tk A's opt-in cursor control."""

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


class Pointer:
    """Sends relative moves, wheel turns and button presses. Elsewhere than Windows it does nothing."""

    def __init__(self):
        self.available = sys.platform == "win32"
        self.remainder = [0.0, 0.0]
        self.wheel = 0.0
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

    def move(self, x, y):
        """x is right, y is up, in trackball counts."""
        for axis, delta in enumerate((x, -y)):
            self.remainder[axis] += pointer_pixels(delta)
        dx, dy = (int(value) for value in self.remainder)
        self.remainder = [self.remainder[0] - dx, self.remainder[1] - dy]
        if dx or dy:
            self.send(MOUSEEVENTF_MOVE, dx, dy)
            self.moved_at = self.tick() & 0xFFFFFFFF
        return dx, dy

    def scroll(self, counts):
        """Positive counts scroll up, like turning a ring clockwise."""
        self.wheel += counts * WHEEL_DELTA / RING_COUNTS_PER_NOTCH
        amount = int(self.wheel)
        self.wheel -= amount
        if amount:
            self.send(MOUSEEVENTF_WHEEL, data=amount)
            self.clicked_at = self.tick() & 0xFFFFFFFF
        return amount

    def click(self, button, pressed):
        self.send(BUTTON_FLAGS[button, pressed])
        if pressed:
            self.clicked_at = self.tick() & 0xFFFFFFFF

    def release(self):
        for button in ("left", "right"):
            self.click(button, False)
        self.remainder = [0.0, 0.0]
        self.wheel = 0.0

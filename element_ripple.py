"""Screenless Ripple controls for Resolve Color and Edit."""

from element_edit_controls import TK_NAVIGATION
from element_edit import JOG_LIFETIME, REFRAME_LIFETIME


A, B = 0, 7
A_MASK, B_MASK = 1 << A, 1 << B
TAP_SECONDS = 0.45
MARKER_COLORS = ("Blue", "Green", "Red", "Yellow", "Cyan", "Pink")
# Resolve reframing indices, ordered by Ripple x, y, dial for each wheel.
REFRAME_AXES = (1, 2, 0, 6, 7, 3, 8, 10, 4)
# Filled dot resets the ball's two axes. Hollow dot resets the dial.
REFRAME_RESETS = ((1, 2), (0,), (6, 7), (3,), (8, 10), (4,))


class RippleControls:
    def __init__(self, layout):
        self.layout = layout
        self.held = 0
        self.taps = {}

    def clear(self):
        self.held = 0
        self.taps.clear()

    def input(self, current, changes, deltas, now, fresh, captured_at):
        layout = self.layout
        color = layout.page == "color"
        edit = layout.page == "edit"
        if not (color or edit):
            return
        modifiers = B_MASK if color else A_MASK | B_MASK
        pressed = changes & current
        released = changes & ~current
        if not fresh:
            self.clear()
        else:
            for bit in (A_MASK, B_MASK):
                if bit & pressed & modifiers:
                    self.held |= bit
                    self.taps[bit] = now
            moved = any(deltas) if color or self.held & B_MASK else (
                any(deltas[i] for i in (0, 2, 5, 8) if i < len(deltas)))
            if moved or pressed & ~modifiers or self.held == A_MASK | B_MASK:
                self.taps.clear()
            for bit, index in ((A_MASK, A), (B_MASK, B)):
                if bit & released & modifiers:
                    self.held &= ~bit
                    start = self.taps.pop(bit, None)
                    if start is not None and now - start < TAP_SECONDS:
                        if color:
                            layout.pulse("tk", B)
                        elif layout.filter_edit:
                            layout.filter_edit("cuts" if index == A else "markers")
        # A modifier released in the same report as another control no longer
        # authorizes that control. Once Shift has been used, release is silent.
        if color:
            for index in range(B):
                bit = 1 << index
                if changes & bit:
                    layout.button("tk", index, bool(current & bit), now, fresh)
            if fresh:
                scale = layout.preferences.ripple_fine if self.held & B_MASK else 1.0
                for index, delta in enumerate(deltas):
                    if delta:
                        layout.move("tk", index, delta, now, scale=scale)
            return
        if not fresh or self.held == A_MASK | B_MASK:
            return
        if released & modifiers and (pressed & ~modifiers or any(deltas)):
            return
        if self.held & B_MASK:
            if layout.reframe_edit and now - captured_at <= REFRAME_LIFETIME:
                for index, delta in zip(REFRAME_AXES, deltas):
                    if delta:
                        layout.reframe_input(index, delta * layout.preferences.ripple_reframe_speed, now)
                for button, indices in enumerate(REFRAME_RESETS, 1):
                    if pressed & (1 << button):
                        for index in indices:
                            layout.reframe_input(index, None, now)
            return
        if layout.jog_edit and deltas and deltas[0] and now - captured_at <= JOG_LIFETIME:
            layout.jog_edit(deltas[0], bool(self.held & A_MASK), captured_at)
        if layout.jump_edit:
            for index, destination in TK_NAVIGATION.items():
                if index < len(deltas) and deltas[index]:
                    layout.jump_edit(destination, deltas[index], captured_at)
        if layout.mark_edit:
            scope = "clip" if self.held & A_MASK else "timeline"
            for index, marker in enumerate(MARKER_COLORS, 1):
                if pressed & (1 << index):
                    layout.show_marker_status(layout.mark_edit(scope, marker, now), now)
                    break

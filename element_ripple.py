"""Screenless Ripple controls for Resolve Color and Edit."""

from element_edit import JOG_LIFETIME, REFRAME_LIFETIME
from element_assignments import DIALS, OFF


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
                        else:
                            layout.run_edit_button(layout.configured("Edit", "ripple", "A/B taps", index), now, captured_at)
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
                for physical, (index, delta) in enumerate(zip(REFRAME_AXES, deltas)):
                    if physical in DIALS:
                        assigned = layout.configured("Edit", "ripple", "Dials · hold B", physical)
                        index = None if assigned == OFF else int(assigned)
                    if delta and index is not None:
                        layout.reframe_input(index, delta * layout.preferences.ripple_reframe_speed, now)
                for button in range(1, 7):
                    if pressed & (1 << button):
                        chosen = layout.assignment("Edit", "ripple", "Resets · hold B", button)
                        if chosen == OFF:
                            continue
                        axes = REFRAME_RESETS[int(chosen or button) - 1]
                        if not chosen and button % 2 == 0:
                            dial = layout.configured("Edit", "ripple", "Dials · hold B", DIALS[button // 2 - 1])
                            axes = () if dial == OFF else (int(dial),)
                        for index in axes:
                            layout.reframe_input(index, None, now)
            return
        if layout.jog_edit and deltas and deltas[0] and now - captured_at <= JOG_LIFETIME:
            layout.jog_edit(deltas[0], bool(self.held & A_MASK), captured_at)
        for index in DIALS:
            if index < len(deltas) and deltas[index]:
                layout.navigate_edit(layout.configured("Edit", "ripple", "Dials", index), deltas[index],
                                     captured_at, fast=bool(self.held & A_MASK))
        group = "Buttons · hold A" if self.held & A_MASK else "Buttons"
        for index in range(1, 7):
            if pressed & (1 << index):
                layout.run_edit_button(layout.configured("Edit", "ripple", group, index), now, captured_at,
                                       source=("tk", index))
                break

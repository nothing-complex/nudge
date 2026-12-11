"""Follow the Color page palette you click in Resolve, and give the HDR palette its own Kb page.

Nudge looks at which palette buttons under Resolve's viewer are lit once mouse and keyboard have gone
quiet (never during a turn, never on a timer), the same way Load effects automatically looks at the
Effects panel. With "HDR page", showing the HDR palette puts its number sliders on Kb and closing it
hands Kb back; with "All palettes", clicking Curves, Qualifier, Window and the rest switches Bt and Kb
to that tool too, as if its Bt key had been pressed.
"""

import re

FOLLOW_CHOICES = {"off": "Off", "hdr": "HDR page", "all": "All palettes"}
QUIET = 0.4  # seconds without mouse or keyboard use before a look
SETTLE = 0.35  # seconds after a panel press that may open a palette
INTERVAL = 0.6  # at most one look this often
HDR_BUTTON = "btnHdr"
PRIMARIES_BUTTON = "btnColorWheels"
BLACK_OFFSET = "hdr_black_offset"
HDR_PAGE = "hdr-page"

# Resolve's palette buttons (terminal automation ids, matched loosely) -> Bt tool labels in element_layout.
PALETTE_TOOLS = (("curve", "Curves"), ("qualif", "Qualifier"), ("window", "Windows"), ("sizing", "Sizing"),
                 ("btnkey", "Key"), ("blur", "Blur"), ("wheel", "Primary A"))
# HDR palette sliders with names Resolve doesn't spell out well; the rest are derived from the id.
HDR_LABELS = {"sliderBlackOffset": "Black Ofs", "sliderTemperature": "Temp", "sliderTemp": "Temp",
              "sliderTint": "Tint", "sliderHue": "Hue", "sliderSaturation": "Sat", "sliderSat": "Sat",
              "sliderContrast": "Contrast", "sliderPivot": "Pivot", "sliderMidDetail": "MD",
              "sliderMidtoneDetail": "MD", "sliderMidtone": "MD", "sliderColorBoost": "Col Boost", "sliderExposure": "Exposure"}


def palette_tool(button):
    """The Bt tool label for a lit palette button, or None."""
    name = button.casefold()
    return next((tool for token, tool in PALETTE_TOOLS if token in name), None)


def hdr_label(field):
    if field == BLACK_OFFSET:
        return "Black Ofs"
    slider = field.split(":", 1)[-1]
    if slider in HDR_LABELS:
        return HDR_LABELS[slider]
    words = re.findall(r"[A-Z][a-z]*|\d+", slider[len("slider"):] if slider.startswith("slider") else slider)
    return " ".join(words)[:9] or "HDR"


def hdr_slots(sliders, black_offset_knob=0, count=12):
    """{knob index: field} for the HDR page: Black Offset stays on the knob it has in the HDR shortcut
    bank (the first knob if unassigned); the palette's other sliders fill the rest in palette order."""
    slots = {black_offset_knob: BLACK_OFFSET}
    free = (index for index in range(count) if index != black_offset_knob)
    for slider in sliders:
        if slider == "sliderBlackOffset":
            continue
        index = next(free, None)
        if index is None:
            break
        slots[index] = f"hdr:{slider}"
    return slots


def parse_palettes(values):
    """Helper answer -> (set of lit palette buttons, HDR sliders in order)."""
    lit = {key.split(":", 1)[1] for key in values if key.startswith("palette:")}
    sliders = [key.split(":", 1)[1] for key, _ in sorted(
        ((key, value) for key, value in values.items() if key.startswith("hdrfield:")), key=lambda item: item[1])]
    return lit, sliders


class PaletteWatch:
    """When to look at Resolve's palette buttons, and what changed since the last look."""

    def __init__(self):
        self.seen_tick = None
        self.hint_at = None
        self.next_at = 0.0
        self.lit = None  # palette buttons lit at the last look (None = not looked yet)

    def hint(self, now):
        """A panel press that may have opened a palette (Bt HDR Wheels, a tool)."""
        self.hint_at = now

    def own_input(self, tick):
        if tick:
            self.seen_tick = int(tick)

    def due(self, now, tick, idle):
        if now < self.next_at:
            return False
        typed = tick is not None and tick != self.seen_tick and idle is not None and idle >= QUIET
        pressed = self.hint_at is not None and now - self.hint_at >= SETTLE
        if not (typed or pressed):
            return False
        if typed:
            self.seen_tick = tick
        self.hint_at = None
        self.next_at = now + INTERVAL
        return True

    def changed(self, lit):
        """Buttons newly lit since the last look (all of them on the first look)."""
        previous, self.lit = self.lit, set(lit)
        return set(lit) - (previous or set())

    def forget(self):
        self.lit = None


__all__ = ["BLACK_OFFSET", "FOLLOW_CHOICES", "HDR_BUTTON", "HDR_PAGE", "PRIMARIES_BUTTON", "PaletteWatch",
           "hdr_label", "hdr_slots", "palette_tool", "parse_palettes"]

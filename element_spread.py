"""Draw a control's value across the panels next to it.

While a supported control moves, the panel it sits on keeps showing the value and its
neighbours along the desk borrow their screens for pictures of that value: a wheel, a
tone curve, bars or a ruler. Each picture keeps within a screen's eight custom
characters. The panels' normal labels stay underneath as the default layer.
"""

from decimal import Decimal
from math import atan2, cos, degrees, hypot, sin, sqrt

from element_glyphs import CELL_HEIGHT, CELL_WIDTH, bitmap

ROWS = 5
COLUMNS = 32
SLOTS = 8

# Values Resolve shows when a control is untouched, and a comfortable full-scale swing.
WHEEL_NEUTRAL = {"lift": Decimal(0), "gamma": Decimal(0), "gain": Decimal(1), "offset": Decimal(25)}
WHEEL_SCALE = {"lift": 0.1, "gamma": 0.1, "gain": 0.2, "offset": 5.0}
DEFAULT_PIVOT = 0.435
# Reading one of these also reads its companion, so a picture can use both.
COMPANIONS = {"contrast": ("pivot",), "pivot": ("contrast",)}


class Canvas:
    """One 5x32 screen with its own eight custom characters."""

    def __init__(self):
        self.rows = [bytearray(b" " * COLUMNS) for _ in range(ROWS)]
        self.glyphs = []

    def glyph(self, rows):
        rows = tuple(rows)
        if rows not in self.glyphs:
            if len(self.glyphs) >= SLOTS:
                raise ValueError("A screen holds at most eight custom characters")
            self.glyphs.append(rows)
        return self.glyphs.index(rows)

    def text(self, row, column, text):
        for offset, code in enumerate(text.encode("ascii", "replace")):
            self.put(row, column + offset, code)

    def right(self, row, text, margin=1):
        self.text(row, COLUMNS - margin - len(text), text)

    def put(self, row, column, code):
        if 0 <= row < ROWS and 0 <= column < COLUMNS:
            self.rows[row][column] = code

    def payload(self):
        return [bytes(row) for row in self.rows], tuple(self.glyphs)


def shape(*rows):
    return bitmap(rows)


TICK = shape("..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..")
CENTRE_TICK = shape(".....", ".....", ".....", "..#..", "..#..", "..#..", "..#..", ".....")
BAR = shape(".....", ".....", ".....", ".....", "#####", "#####", ".....", ".....")
CAP_LEFT = shape(".....", ".....", ".....", ".....", "#....", "#....", "#....", ".....")
CAP_RIGHT = shape(".....", ".....", ".....", ".....", "....#", "....#", "....#", ".....")
CARET_UP = shape(".....", ".....", ".....", ".....", ".....", "..#..", ".###.", "#####")
CARET_DOWN = shape("#####", ".###.", "..#..", ".....", ".....", ".....", ".....", ".....")
CORNERS = (
    shape("###..", "#....", "#....", ".....", ".....", ".....", ".....", "....."),
    shape("..###", "....#", "....#", ".....", ".....", ".....", ".....", "....."),
    shape(".....", ".....", ".....", ".....", ".....", "#....", "#....", "###.."),
    shape(".....", ".....", ".....", ".....", ".....", "....#", "....#", "..###"),
)
CROSS = shape(".....", ".....", ".....", ".....", ".....", "..#..", ".###.", "..#..")


def number(value, places=2, sign=False):
    return format(float(value), f"{'+' if sign else ''}.{places}f")


def partial_bar(width, from_left=True):
    line = ("#" * width).ljust(CELL_WIDTH, ".") if from_left else ("#" * width).rjust(CELL_WIDTH, ".")
    return shape(".....", ".....", ".....", ".....", line, line, ".....", ".....")


def trace(level):
    rows = ["....."] * CELL_HEIGHT
    rows[CELL_HEIGHT - 1 - level] = ".###."
    return shape(*rows)


def plot(canvas, function, top=1, bottom=4, mark=None):
    """Draw y = function(x) with one dot per cell column, x and y from 0 to 1."""
    dots = (bottom - top + 1) * CELL_HEIGHT
    marked = None if mark is None else round(mark * (COLUMNS - 1))
    for column in range(COLUMNS):
        value = max(0.0, min(1.0, function((column + 0.5) / COLUMNS)))
        position = min(dots - 1, round(value * (dots - 1)))
        row = bottom - position // CELL_HEIGHT
        canvas.put(row, column, ord("o") if column == marked else canvas.glyph(trace(position % CELL_HEIGHT)))


def bipolar(canvas, row, first, last, amount):
    """Fill out from a centre tick. Amount runs from -1 to 1."""
    canvas.put(row, first, canvas.glyph(CAP_LEFT))
    canvas.put(row, last, canvas.glyph(CAP_RIGHT))
    middle = (first + last) // 2
    canvas.put(row, middle, canvas.glyph(CENTRE_TICK))
    reach = middle - first - 1
    dots = round(min(1.0, abs(amount)) * reach * CELL_WIDTH)
    whole, part = divmod(dots, CELL_WIDTH)
    step = 1 if amount > 0 else -1
    for index in range(1, whole + 1):
        canvas.put(row, middle + step * index, canvas.glyph(BAR))
    if part:
        canvas.put(row, middle + step * (whole + 1), canvas.glyph(partial_bar(part, amount > 0)))


def fill(canvas, row, first, last, fraction):
    canvas.put(row, last + 1, canvas.glyph(CAP_RIGHT))
    dots = round(max(0.0, min(1.0, fraction)) * (last - first + 1) * CELL_WIDTH)
    whole, part = divmod(dots, CELL_WIDTH)
    for column in range(first, first + whole):
        canvas.put(row, column, canvas.glyph(BAR))
    if part:
        canvas.put(row, first + whole, canvas.glyph(partial_bar(part)))


def chroma(red, green, blue):
    """Return a colour direction in degrees with red at 0, and its strength."""
    x = red - (green + blue) / 2
    y = (green - blue) * sqrt(3) / 2
    return degrees(atan2(y, x)) % 360, hypot(x, y)


def wheel_view(name, deltas):
    canvas = Canvas()
    canvas.text(0, 1, name.lower())
    left, right = 9, 22
    for corner, (row, column) in zip(CORNERS, ((0, left), (0, right), (4, left), (4, right))):
        canvas.put(row, column, canvas.glyph(corner))
    centre_column = (left + right) // 2
    canvas.put(2, centre_column, canvas.glyph(CROSS))
    angle, strength = chroma(*deltas)
    scale = min(1.0, strength / WHEEL_SCALE[name])
    # One cell spans 5 dots across and 8 down, so stretch the column reach to keep the wheel round.
    x = centre_column + round(cos(angle / 57.29578) * scale * 6)
    y = 2 - round(sin(angle / 57.29578) * scale * 2)
    canvas.put(y, x, canvas.glyph(shape(".....", ".###.", "#####", "#####", "#####", ".###.", ".....", ".....")))
    canvas.text(0, right + 2, "R")
    if strength:
        canvas.right(2, f"{angle:3.0f}")
        canvas.right(3, number(strength))
    return canvas


def rgb_view(name, deltas):
    canvas = Canvas()
    canvas.text(0, 1, f"{name.lower()} rgb")
    for row, (channel, delta) in enumerate(zip("RGB", deltas), start=1):
        canvas.text(row, 1, channel)
        amount = delta / WHEEL_SCALE[name]
        bipolar(canvas, row, 4, 30, amount / (1 + abs(amount)))  # never pins, like the grid bars
    return canvas


def tone_function(name, amount):
    if name == "lift":
        return lambda x: x + amount * (1 - x)
    if name == "gamma":
        exponent = 2 ** (-amount * 4)
        return lambda x: x ** exponent
    if name == "gain":
        return lambda x: x * (1 + amount)
    return lambda x: x + amount


def tone_view(name, amount):
    canvas = Canvas()
    canvas.text(0, 1, "tone")
    canvas.right(0, {"lift": "shadows", "gamma": "midtones", "gain": "highlights"}.get(name, "all"))
    plot(canvas, tone_function(name, amount))
    return canvas


def contrast_function(contrast, pivot):
    return lambda x: (x - pivot) * contrast + pivot


def contrast_view(contrast, pivot):
    canvas = Canvas()
    canvas.text(0, 1, "contrast")
    canvas.right(0, f"pivot {pivot:.2f}")
    plot(canvas, contrast_function(contrast, pivot), mark=pivot)
    return canvas


def tone_ruler_view(contrast, pivot):
    """Nine evenly spaced tones in, and where they land out."""
    canvas = Canvas()
    canvas.text(0, 1, "tones")
    canvas.right(0, f"pivot {pivot:.2f}")
    canvas.text(1, 0, "in")
    canvas.text(3, 0, "out")
    curve = contrast_function(contrast, pivot)
    first, span = 4, 26
    for step in range(9):
        tone = step / 8
        canvas.put(1, first + round(tone * span), canvas.glyph(TICK))
        canvas.put(3, first + round(max(0.0, min(1.0, curve(tone))) * span), canvas.glyph(TICK))
    canvas.put(2, first + round(pivot * span), canvas.glyph(CARET_UP))
    canvas.text(4, first, "black")
    canvas.right(4, "white")
    return canvas


def saturation_view(saturation):
    canvas = Canvas()
    canvas.text(0, 1, "saturation")
    canvas.right(0, number(saturation / 50))
    fill(canvas, 2, 1, 29, saturation / 100)
    canvas.put(3, 15, canvas.glyph(CARET_UP))
    canvas.text(4, 1, "grey")
    canvas.text(4, 14, "1.0")
    canvas.right(4, "vivid")
    return canvas


HUE_ORDER = "RYGCBM"
HUE_NAMES = {"R": "red", "Y": "yellow", "G": "green", "C": "cyan", "B": "blue", "M": "magenta"}


def hue_view(hue):
    canvas = Canvas()
    shift = (hue - 50) / 50 * 180
    canvas.text(0, 1, "hue")
    canvas.right(0, f"{shift:+.0f} deg")
    canvas.text(1, 1, "    ".join(HUE_ORDER) + "    R")
    # Each letter is five cells and 60 degrees apart. Red may wrap to the far end.
    column = round(1 + (shift % 360) / 60 * 5)
    canvas.put(2, min(COLUMNS - 1, column), canvas.glyph(CARET_UP))
    if abs(shift) >= 1:
        toward = HUE_NAMES["Y" if shift > 0 else "M"]
        canvas.text(4, 1, f"red leans to {toward}")
    return canvas


def wheel_fields(fields):
    for name in WHEEL_NEUTRAL:
        if fields == tuple(f"{name}_{channel}" for channel in "rgb"):
            return name
    return None


def views_for(fields, values):
    """Return the pictures for a moving control, nearest neighbour first."""
    def value(key, default=None):
        found = values.get(key, default)
        return None if found is None else float(found)

    wheel = wheel_fields(tuple(fields))
    if wheel is not None:
        neutral = float(WHEEL_NEUTRAL[wheel])
        deltas = [value(field) for field in fields]
        if None in deltas:
            return []
        deltas = [delta - neutral for delta in deltas]
        master = sum(deltas) / 3
        views = [wheel_view(wheel, deltas)]
        if wheel != "offset":
            views.append(tone_view(wheel, master / WHEEL_SCALE[wheel] * 0.25))
        views.append(rgb_view(wheel, deltas))
        return views
    if len(fields) != 1:
        return []
    field = fields[0]
    if field in ("contrast", "pivot"):
        contrast, pivot = value("contrast", 1.0), value("pivot", DEFAULT_PIVOT)
        if contrast is None or pivot is None:
            return []
        return [contrast_view(contrast, pivot), tone_ruler_view(contrast, pivot)]
    if field == "saturation" and value(field) is not None:
        return [saturation_view(value(field))]
    if field == "hue" and value(field) is not None:
        return [hue_view(value(field))]
    for name in ("lift", "gamma", "gain"):
        if field == f"{name}_y" and value(field) is not None:
            return [tone_view(name, (value(field) - float(WHEEL_NEUTRAL[name])) / WHEEL_SCALE[name] * 0.25)]
    return []


def neighbours(route, source, prefer="left"):
    """Order the other screens by distance from the source panel. Ties go to the preferred side."""
    positions = [index for index, (name, _) in enumerate(route) if name == source]
    if not positions:
        return []
    first, last = positions[0], positions[-1]

    def distance(index):
        return first - index if index < first else index - last

    def side(index):
        return (index > last) if prefer == "left" else (index < first)

    others = [index for index, (name, _) in enumerate(route) if name != source]
    return [route[index] for index in sorted(others, key=lambda index: (distance(index), side(index)))]


def spread(route, source, fields, values, options=None):
    """Map screens beside the source panel to pictures of its value.

    With custom characters these are (rows, glyphs) per screen. Element panels ignore custom
    characters, so by default they are firmware cell grids, one per neighbouring panel.
    """
    from element_glyphs import CUSTOM_GLYPHS_WORK
    if not CUSTOM_GLYPHS_WORK:
        import element_spread_grid
        options = options or element_spread_grid.DEFAULT_OPTIONS
        return element_spread_grid.place(route, source, element_spread_grid.views_for(fields, values, options),
                                         prefer=element_spread_grid.side_for(fields, options), options=options)
    views = views_for(tuple(fields), values)
    return {surface: view.payload() for surface, view in zip(neighbours(route, source), views)}





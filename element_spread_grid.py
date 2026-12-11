"""Nearby-panel pictures built from the Element firmware's own cell grid.

Element panels ignore custom characters, but any panel seen so far (Bt, Mf, Tk) can switch
to a 3x3 grid of cells. Each cell holds either a short label or a pixel meter that fills
between two points on a 0-100 scale, with an end tick at the second point. Two meters side
by side make one bar that grows left or right from a centre line.

While a control moves, the panels beside it borrow their screens for one of these grids.
The Mf grid takes both of its screens: cells on the left, three text lines above a ruler on
the right, used here for a title. The Kb has not been seen in grid mode, so it is skipped.
"""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

GRID_PANELS = ("bt", "mf", "tk")
GREY = 0x02
MARK = 0x04
EMPTY_METER = ("meter", 0, 1, 1)
BLANK = ("text", 0, b" ")
TEXT_LIMIT = 9

WHEEL_NEUTRAL = {"lift": 0.0, "gamma": 0.0, "gain": 1.0, "offset": 25.0}
WHEEL_SCALE = {"lift": 0.1, "gamma": 0.1, "gain": 0.2, "offset": 5.0}
DEFAULT_PIVOT = 0.435

# Display ranges for the Edit reframe controls, by knob label. Bipolar ranges grow from the centre.
REFRAME_RANGES = {
    "Zoom": (0.0, 4.0), "Position X": (-1920.0, 1920.0), "Position Y": (-1080.0, 1080.0),
    "Rotation": (-180.0, 180.0), "Opacity": (0.0, 100.0), "Crop Left": (0.0, 1000.0),
    "Crop Top": (0.0, 1000.0), "Crop Right": (0.0, 1000.0), "Crop Btm": (0.0, 1000.0),
    "Yaw": (-1.5, 1.5), "Pitch": (-1.5, 1.5),
}
SHORT = {"Position X": "POS X", "Position Y": "POS Y", "Crop Left": "CROP L", "Crop Top": "CROP T",
         "Crop Right": "CROP R", "Crop Btm": "CROP B"}


SCENES = ("wheels", "contrast", "saturation", "hue", "reframe", "ofx")
LABEL_STYLES = {"grey": GREY, "marker": MARK, "plain": 0}
METER_STYLES = {"solid": 0, "grey": GREY}


@dataclass(frozen=True)
class ReadoutOptions:
    """How nearby-panel readouts look and where they go. The defaults are the 1.3.0 behaviour."""

    scenes: frozenset = frozenset(SCENES)
    curves: bool = True  # text tone curves for Lift, Gamma, Gain and Contrast
    balance: bool = True  # warm/cool and green/magenta bars for the wheels
    reach: str = "all"  # "all": numbers next door, graphics further out; "one": numbers next door only
    sides: str = "both"  # "both", "left" or "right" of the control's panel
    kb: bool = True  # draw readouts on the Kb as text
    labels: str = "grey"  # highlight for the name cell: grey, marker or plain
    meters: str = "solid"  # meter fill: solid or grey
    hue_names: bool = True  # "< RED-MAG" / "RED-YEL >" under the hue bar
    layout: str = "nearby"  # "nearby": pictures go beside the control; "fixed": each kind has its own panel
    numbers: str = "bt"  # fixed layout: the panel that shows the numbers
    graphics: str = "mf"  # fixed layout: the panel that shows curves and bars, or "off"
    ties: str = "ball"  # nearby layout, two panels equally close: "ball" follows the ball's side, or "left"/"right"

    @classmethod
    def from_preferences(cls, preferences):
        scenes = frozenset(scene for scene in SCENES if getattr(preferences, f"readout_{scene}", True))
        return cls(scenes=scenes, curves=getattr(preferences, "readout_curves", True),
                   balance=getattr(preferences, "readout_balance", True),
                   reach=getattr(preferences, "readout_reach", "all"),
                   sides=getattr(preferences, "readout_sides", "both"),
                   kb=getattr(preferences, "readout_kb", True),
                   labels=getattr(preferences, "readout_labels", "grey"),
                   meters=getattr(preferences, "readout_meters", "solid"),
                   hue_names=getattr(preferences, "readout_hue_names", True),
                   layout=getattr(preferences, "readout_layout", "nearby"),
                   numbers=getattr(preferences, "readout_numbers", "bt"),
                   graphics=getattr(preferences, "readout_graphics", "mf"),
                   ties=getattr(preferences, "readout_ties", "ball"))


DEFAULT_OPTIONS = ReadoutOptions()


def styled(picture, options):
    """Apply the chosen label highlight and meter fill to a grid picture (text pictures pass through)."""
    if not isinstance(picture, GridPicture) or options == DEFAULT_OPTIONS:
        return picture
    label_attr, meter_attr = LABEL_STYLES.get(options.labels, GREY), METER_STYLES.get(options.meters, 0)
    cells = {}
    for cell, payload in picture.cells.items():
        if payload[0] == "text" and payload[1] & GREY:
            payload = ("text", label_attr, payload[2])
        elif payload[0] == "meter" and payload != EMPTY_METER:
            payload = ("meter", meter_attr, *payload[2:])
        cells[cell] = payload
    return GridPicture(cells, picture.title)


def scene_for(fields):
    """Which readout scene a moving Color control belongs to."""
    fields = tuple(fields)
    if len(fields) == 3 or any(name.endswith("_y") for name in fields):
        return "wheels"
    if fields and fields[0] in ("contrast", "pivot"):
        return "contrast"
    return fields[0] if fields else ""


def label(text, attr=0):
    """A cell label: upper case, printable ASCII, at most nine characters."""
    raw = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in str(text).upper())[:TEXT_LIMIT]
    return ("text", attr, (raw or " ").encode("ascii"))


def fill(fraction, attr=0):
    """A meter filled from the left edge to fraction (0-1) of the cell."""
    end = round(max(0.0, min(1.0, fraction)) * 100)
    return ("meter", attr, 0, end) if end > 0 else EMPTY_METER


def marker(fraction, attr=0):
    """A thin mark at fraction (0-1) of the cell."""
    at = round(max(0.0, min(1.0, fraction)) * 100)
    return ("meter", attr, max(0, at - 2), min(100, at + 2) if at < 98 else 100)


def bipolar(amount, attr=0):
    """Two cells forming one bar that grows left or right of their shared edge. amount is -1 to 1."""
    amount = max(-1.0, min(1.0, amount))
    size = round(abs(amount) * 100)
    if size == 0:
        return EMPTY_METER, EMPTY_METER
    if amount < 0:
        return ("meter", attr, 100, 100 - size), EMPTY_METER
    return EMPTY_METER, ("meter", attr, 0, size)


def wheel_bar(amount, attr=0):
    """A wheel bar that never runs out of room. amount is in WHEEL_SCALE units, unbounded.

    Small moves grow as before (the slope at zero is unchanged); one WHEEL_SCALE fills half the
    side, three fill three quarters, and the bar only approaches the end. The number beside it
    stays exact.
    """
    return bipolar(amount / (1 + abs(amount)), attr)


def span(low, high, attr=0):
    """A meter covering low..high (0-1), with the end tick on high."""
    a, b = (round(max(0.0, min(1.0, value)) * 100) for value in (low, high))
    if a == b:
        return marker(low, attr)
    return ("meter", attr, a, b)


def number(value, places=3, sign=False):
    text = f"{value:+.{places}f}" if sign else f"{value:.{places}f}"
    return text


@dataclass
class GridPicture:
    """Nine cells, across then down, and an optional title for the Mf's right screen."""

    cells: dict = field(default_factory=dict)
    title: str = ""

    def put(self, cell, payload):
        self.cells[cell] = payload

    def row(self, row, *payloads):
        for column, payload in enumerate(payloads):
            self.cells[row * 3 + column] = payload

    def text_lines(self):
        """The same picture in plain text, for a panel without the cell grid (the Kb).

        Row 0 is the title; rows 1-3 are the grid rows as three 10-character cells. Meters become
        runs of lit cells.
        """
        lines = [bytearray(b" " * 32) for _ in range(5)]
        title = (self.title or "").upper().encode("ascii", "replace")[:30]
        lines[0][1:1 + len(title)] = title
        for cell in range(9):
            row, column = divmod(cell, 3)
            start = column * 11
            payload = self.cells.get(cell, BLANK)
            if payload[0] == "text":
                text = payload[2][:10]
                lines[row + 1][start:start + len(text)] = text
            elif payload != EMPTY_METER:
                low, high = sorted(payload[2:4])
                for position in range(10):
                    middle = (position + 0.5) * 10
                    if low <= middle <= high or (high - low < 10 and position == min(9, int(high // 10))):
                        lines[row + 1][start + position] = 0xA0
        return [bytes(line) for line in lines], ()

    def rows_for(self, panel):
        """Map (display, row key) to payloads for one panel. Every cell is written so none is stale."""
        rows = {(0, ("cell", cell)): self.cells.get(cell, BLANK) for cell in range(9)}
        if panel == "mf":
            rows[1, ("ruler", 1)] = ((self.title or " ").upper()[:32].encode("ascii", "replace"), 0)
        return rows


def channel_rows(name, deltas):
    picture = GridPicture(title=f"{name} RGB")
    scale = WHEEL_SCALE[name]
    for row, (channel, delta) in enumerate(zip("RGB", deltas)):
        picture.row(row, label(f"{channel} {number(delta, 3, sign=True)}"), *wheel_bar(delta / scale))
    return picture


def balance_rows(name, deltas):
    red, green, blue = deltas
    scale = WHEEL_SCALE[name]
    master = (red + green + blue) / 3
    warmth = (red - blue) / 2
    tint = green - (red + blue) / 2
    picture = GridPicture(title=name)
    picture.row(0, label(name, GREY), *wheel_bar(master / scale))
    picture.row(1, label("WARM" if warmth >= 0 else "COOL"), *wheel_bar(warmth / scale))
    picture.row(2, label("GREEN" if tint >= 0 else "MAGENTA"), *wheel_bar(tint / scale))
    return picture


def contrast_rows(contrast, pivot):
    picture = GridPicture(title="contrast")
    picture.row(0, label("CONTRAST", GREY), fill(contrast / 2), label(number(contrast)))
    picture.row(1, label("PIVOT"), marker(pivot), label(number(pivot)))
    # How far shadows, midtones and highlights move: each meter runs from input to output.
    for column, tone in enumerate((0.15, 0.5, 0.85)):
        output = max(0.0, min(1.0, (tone - pivot) * contrast + pivot))
        picture.put(6 + column, span(tone, output))
    return picture


def saturation_rows(saturation):
    picture = GridPicture(title="saturation")
    # 50 is Resolve's untouched saturation: the bar grows left toward grey, right toward vivid.
    picture.row(0, label("SAT", GREY), *bipolar((saturation - 50) / 50))
    picture.row(1, label(number(saturation, 1)), label("< GREYER"), label("VIVID >"))
    return picture


def hue_rows(hue, names=True):
    # Resolve's hue runs 0-100 around a 50 centre; a full turn either way is 180 degrees.
    shift = hue - 50
    degrees = shift * 3.6
    picture = GridPicture(title="hue rotate")
    picture.row(0, label("HUE", GREY), *bipolar(shift / 50))
    if names:
        picture.row(1, label(f"{degrees:+.0f} DEG"), label("< RED-MAG"), label("RED-YEL >"))
    else:
        picture.row(1, label(f"{degrees:+.0f} DEG"), BLANK, BLANK)
    return picture


TEXT_ROWS, TEXT_COLUMNS = 5, 32
# Four heights inside one text row, top to bottom. These are plain ASCII, which every panel shows.
CURVE_MARKS = b"'-._"


def curve_lines(function, title="", mark=None):
    """A text-mode picture of a 0-1 tone curve across a whole screen, with an optional title.

    Each column samples the curve; its height picks a row and one of four marks within it.
    A pivot or chosen input shows as an inverted cell on the curve.
    """
    lines = [bytearray(b" " * TEXT_COLUMNS) for _ in range(TEXT_ROWS)]
    levels = TEXT_ROWS * len(CURVE_MARKS)
    for column in range(TEXT_COLUMNS):
        x = column / (TEXT_COLUMNS - 1)
        y = max(0.0, min(1.0, function(x)))
        step = min(levels - 1, int((1 - y) * levels))
        row, sub = divmod(step, len(CURVE_MARKS))
        lines[row][column] = CURVE_MARKS[sub]
        if mark is not None and column == round(mark * (TEXT_COLUMNS - 1)):
            lines[row][column] |= 0x80
    if title:
        text = title.upper().encode("ascii")[:12]
        lines[0][1:1 + len(text)] = text
    return [bytes(line) for line in lines], ()


def tone_function(name, amount):
    if name == "lift":
        return lambda x: x + amount * (1 - x)
    if name == "gamma":
        exponent = 2 ** (-amount * 4)
        return lambda x: x ** exponent
    if name == "gain":
        return lambda x: x * (1 + amount)
    return lambda x: x + amount


def master_rows(name, amount):
    picture = GridPicture(title=name)
    picture.row(0, label(name, GREY), *wheel_bar(amount))
    return picture


def views_for(fields, values, options=DEFAULT_OPTIONS):
    """Grid pictures for a moving Color control, nearest neighbour first, as the options allow."""
    if scene_for(fields) not in options.scenes:
        return []
    views = all_views(fields, values, options)
    if not options.curves:
        views = [view for view in views if isinstance(view, GridPicture)]
    if not options.balance and len(tuple(fields)) == 3:
        wheel = tuple(fields)[0].split("_")[0]
        views = [view for view in views if not (isinstance(view, GridPicture) and view.title == wheel)]
    if options.reach == "one":
        views = views[:1]
    return [styled(view, options) for view in views]


def all_views(fields, values, options=DEFAULT_OPTIONS):
    """Every grid picture for a moving Color control, nearest neighbour first."""
    def value(key, default=None):
        found = values.get(key, default)
        try:
            return None if found is None else float(found)
        except (TypeError, ValueError):
            return None

    fields = tuple(fields)
    for name, neutral in WHEEL_NEUTRAL.items():
        if fields == tuple(f"{name}_{channel}" for channel in "rgb"):
            deltas = [value(field) for field in fields]
            if None in deltas:
                return []
            deltas = [delta - neutral for delta in deltas]
            # Numbers nearest the control, then the curve, then the balance bars further out.
            views = [channel_rows(name, deltas)]
            if name != "offset":
                master = sum(deltas) / 3 / WHEEL_SCALE[name] * 0.25
                views.append(curve_lines(tone_function(name, master), f"{name} curve"))
            return views + [balance_rows(name, deltas)]
    if len(fields) != 1:
        return []
    name = fields[0]
    if name in ("contrast", "pivot"):
        contrast, pivot = value("contrast", 1.0), value("pivot", DEFAULT_PIVOT)
        if contrast is None or pivot is None:
            return []
        curve = curve_lines(lambda x: (x - pivot) * contrast + pivot, "contrast", mark=pivot)
        return [contrast_rows(contrast, pivot), curve]
    if name == "saturation" and value(name) is not None:
        return [saturation_rows(value(name))]
    if name == "hue" and value(name) is not None:
        return [hue_rows(value(name), options.hue_names)]
    for wheel in ("lift", "gamma", "gain"):
        if name == f"{wheel}_y" and value(name) is not None:
            amount = (value(name) - WHEEL_NEUTRAL[wheel]) / WHEEL_SCALE[wheel]
            return [master_rows(wheel, amount), curve_lines(tone_function(wheel, amount * 0.25), f"{wheel} curve")]
    return []


def parse(text):
    try:
        return float(Decimal(str(text).split("/")[0]))
    except (InvalidOperation, ValueError):
        return None


def range_meter(value, low, high, attr=0):
    """One cell for a value in a range: a centred bar when the range spans zero, a fill otherwise."""
    if low < 0 < high:
        extent = max(-low, high)
        amount = value / extent
        size = round(min(1.0, abs(amount)) * 50)
        if size == 0:
            return marker(0.5, attr)
        return ("meter", attr, 50, 50 + size) if amount > 0 else ("meter", attr, 50, 50 - size)
    return fill((value - low) / (high - low), attr)


def reframe_rows(recent):
    """Edit reframe values, most recent first: [(knob label, value text)], up to three rows."""
    picture = GridPicture(title=recent[0][0] if recent else "reframe")
    for row, (name, text) in enumerate(recent[:3]):
        number_value = parse(text)
        low, high = REFRAME_RANGES.get(name, (0.0, 1.0))
        meter = range_meter(number_value, low, high) if number_value is not None else EMPTY_METER
        picture.row(row, label(SHORT.get(name, name), GREY if row == 0 else 0), label(text), meter)
    return picture


def swing(value, start):
    """A start-relative bar for values without a known range: full scale is the larger of 1 and |start|."""
    if value is None or start is None:
        return EMPTY_METER, EMPTY_METER
    scale = max(1.0, abs(start))
    return bipolar((value - start) / scale)


def ofx_rows(info):
    """The turned OFX knob, its change since the turn began, then three more knobs on its page."""
    pages = info.get("count", info.get("pages", 1))
    picture = GridPicture(title=f"{info.get('effect', '')} {info.get('page', 1)}/{pages}")
    value, start = info.get("value", ""), info.get("start", "")
    name = info.get("short") or info.get("label", "")
    picture.row(0, label(name, GREY), label(value), BLANK)
    if info.get("kind") == "slider":
        picture.row(1, label("CHANGE"), *swing(parse(value), parse(start)))
    else:
        picture.row(1, label("WAS"), label(start), BLANK)
    others = info.get("others") or ()
    if isinstance(others, dict):
        others = others.values()
    for column, (short, text) in enumerate(list(others)[:3]):
        picture.put(6 + column, label(f"{str(short)[:4]} {text}"))
    return picture


def side_for(fields, options=DEFAULT_OPTIONS):
    """Which side wins when two panels are equally close. By default it follows the ball:
    Tk's left ball is Lift and its right ball Gain, so Gain reads to the right."""
    if options.ties in ("left", "right"):
        return options.ties
    names = " ".join(fields)
    return "right" if "gain" in names else "left"


def fixed_place(route, source, pictures):
    """Fixed layout: the first picture (the numbers) goes on one chosen panel and the next one (a curve or
    bars) on another. A picture whose panel is the control's own, or not on the desk, is left out, since
    the control's panel already shows its value."""
    placed = {}
    for picture, name in pictures:
        surfaces = [surface for surface in route if surface[0] == name]
        if name == source or not surfaces or surfaces[0] in placed:
            continue
        if isinstance(picture, GridPicture):
            placed[name, 0] = picture if name in GRID_PANELS else picture.text_lines()
        else:
            placed[surfaces[0]] = picture
    return placed


def place(route, source, pictures, prefer="left", options=DEFAULT_OPTIONS):
    """Give each picture its own neighbouring panel, nearest first: the first picture (the numbers)
    goes next to the control and each later one a panel further out, either side when the control's
    panel is in the middle of the desk.

    A grid goes on a grid-capable panel (both Mf screens); on the Kb it is drawn as text instead.
    A text picture, (lines, glyphs), takes the screen of its panel nearest the control.
    """
    from element_spread import neighbours
    if options.layout == "fixed":
        pictures = [styled(picture, options) for picture in pictures]
        targets = (options.numbers, options.graphics)
        return fixed_place(route, source, [(picture, name) for picture, name in zip(pictures, targets)
                                           if name != "off"])
    near = neighbours(route, source, prefer)
    positions = [index for index, (name, _) in enumerate(route) if name == source]
    if positions and options.sides in ("left", "right"):
        first, last = positions[0], positions[-1]
        keep = {route[index] for index in range(len(route))
                if (index < first if options.sides == "left" else index > last)}
        near = [surface for surface in near if surface in keep]
    if not options.kb:
        near = [surface for surface in near if surface[0] != "kb"]
    panels = list(dict.fromkeys(name for name, _ in near))
    pictures = [styled(picture, options) for picture in pictures]
    placed = {}
    for picture, name in zip(pictures, panels):
        nearest = next(surface for surface in near if surface[0] == name)
        if isinstance(picture, GridPicture):
            if name in GRID_PANELS:
                placed[name, 0] = picture
            else:
                placed[nearest] = picture.text_lines()
        else:
            placed[nearest] = picture
    return placed

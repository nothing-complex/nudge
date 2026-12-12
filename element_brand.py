"""Your own name or studio on the panels: at startup, on the screensavers, or both.

The text flows left to right across the screens in the desk order from Settings (Displays → Desk order),
so on any arrangement it reads in the order the panels sit, and the reveal sweeps across the real gaps
between them, wider beside the Tk. Big lettering draws each letter dot as one character cell, like the
NUDGE startup logo; a letter never straddles two screens. Text lettering uses the panels' own font.
"""

from dataclasses import dataclass
import random

from element_logo import DENSE, LIT, SPACE, SPARSE
from element_patterns import WIDTH, desk_columns, screen_rows

TEXT_LIMIT = 32
TAGLINE_LIMIT = 32
REVEAL_FRAMES = 16
HOLD_FRAMES = 12
FRAME_SECONDS = 0.2
BRAND_SECONDS = (REVEAL_FRAMES + HOLD_FRAMES) * FRAME_SECONDS
PREVIEW_SECONDS = 8.0
LETTER_WIDTH = 5
WORD_GAP = 3  # cells between words in big lettering
BIG_ROWS = 5

# Five by five dot letters. Anything else in the name shows as a space in big lettering.
FONT = {
    "A": (".###.", "#...#", "#####", "#...#", "#...#"), "B": ("####.", "#...#", "####.", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", ".####"), "D": ("####.", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "####.", "#....", "#####"), "F": ("#####", "#....", "####.", "#....", "#...."),
    "G": (".####", "#....", "#..##", "#...#", ".###."), "H": ("#...#", "#...#", "#####", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "#####"), "J": ("..###", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "###..", "#..#.", "#...#"), "L": ("#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#"), "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", ".###."), "P": ("####.", "#...#", "####.", "#....", "#...."),
    "Q": (".###.", "#...#", "#.#.#", "#..#.", ".##.#"), "R": ("####.", "#...#", "####.", "#..#.", "#...#"),
    "S": (".####", "#....", ".###.", "....#", "####."), "T": ("#####", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", ".###."), "V": ("#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#.#.#", "##.##", "#...#"), "X": ("#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "Y": ("#...#", ".#.#.", "..#..", "..#..", "..#.."), "Z": ("#####", "...#.", "..#..", ".#...", "#####"),
    "0": (".###.", "#..##", "#.#.#", "##..#", ".###."), "1": ("..#..", ".##..", "..#..", "..#..", ".###."),
    "2": ("####.", "....#", ".###.", "#....", "#####"), "3": ("####.", "....#", ".###.", "....#", "####."),
    "4": ("#..#.", "#..#.", "#####", "...#.", "...#."), "5": ("#####", "#....", "####.", "....#", "####."),
    "6": (".###.", "#....", "####.", "#...#", ".###."), "7": ("#####", "....#", "...#.", "..#..", "..#.."),
    "8": (".###.", "#...#", ".###.", "#...#", ".###."), "9": (".###.", "#...#", ".####", "....#", ".###."),
    "&": (".##..", "#..#.", ".##.#", "#..#.", ".##.#"), "-": (".....", ".....", "#####", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", "..#.."), "!": ("..#..", "..#..", "..#..", ".....", "..#.."),
    "'": ("..#..", "..#..", ".....", ".....", "....."), "+": (".....", "..#..", ".###.", "..#..", "....."),
    "/": ("....#", "...#.", "..#..", ".#...", "#...."), ":": (".....", "..#..", ".....", "..#..", "....."),
    "?": ("####.", "....#", "..##.", ".....", "..#.."), "#": (".#.#.", "#####", ".#.#.", "#####", ".#.#."),
}

SHOW_CHOICES = {"off": "Off", "startup": "Startup", "screensavers": "Screensavers", "both": "Both"}
LETTERING_CHOICES = {"big": "Big", "text": "Text"}
# Looks from the NUDGE logo tests: how letter dots and the background are drawn.
STYLE_CHOICES = {"solid": "Solid", "junk": "Junk fill", "on_static": "On static", "inverted": "Inverted",
                 "shimmer": "Shimmer", "wide": "Wide"}
SPREAD_CHOICES = {"desk": "Across the desk", "every": "Every screen", "fill": "Fill all", "custom": "Custom"}
# Physical addresses stay fixed when the user changes desk order.
SCREEN_KEYS = {("bt", 0): "brand_bt", ("mf", 0): "brand_mf_left", ("mf", 1): "brand_mf_right",
               ("tk", 0): "brand_tk", ("kb", 0): "brand_kb"}
SCREEN_FIELDS = {field: limit for key in SCREEN_KEYS.values()
                 for field, limit in ((key, TEXT_LIMIT), (key + "_tagline", TAGLINE_LIMIT))}
REVEAL_CHOICES = {"decode": "Decode", "type": "Type", "sweep": "Sweep", "none": "None"}
STARTUP_CHOICES = {"after": "After NUDGE", "instead": "Instead of NUDGE"}
BRAND_CHOICES = {"brand_show": SHOW_CHOICES, "brand_lettering": LETTERING_CHOICES, "brand_style": STYLE_CHOICES,
                 "brand_spread": SPREAD_CHOICES, "brand_reveal": REVEAL_CHOICES, "brand_startup": STARTUP_CHOICES}
DEFAULTS = {"brand_show": "off", "brand_lettering": "big", "brand_style": "solid", "brand_spread": "desk",
            "brand_reveal": "decode", "brand_startup": "after"}
INVERT = 0x80  # codes 0x80-0xFF are the same characters drawn inverted
FAINT = (0x00, 0x1C, 0x1B)  # the junk codes that light the fewest dots
SPECKLE = 0.4  # share of speckled cells in On static and Inverted


def clean(text, limit=TEXT_LIMIT):
    """Printable ASCII only (what the panels' font has), trimmed to limit."""
    text = "".join(" " if char.isspace() else char for char in str(text))
    return " ".join("".join(char for char in text if " " <= char <= "~").split())[:limit].strip()


def choice(preferences, key):
    value = getattr(preferences, key, DEFAULTS[key]) if not isinstance(preferences, dict) else preferences.get(key)
    return value if value in BRAND_CHOICES[key] else DEFAULTS[key]


@dataclass(frozen=True)
class BrandOptions:
    text: str = ""
    tagline: str = ""
    show: str = "off"
    lettering: str = "big"
    style: str = "solid"
    spread: str = "desk"
    reveal: str = "decode"
    startup: str = "after"
    screens: tuple = ()

    @classmethod
    def from_preferences(cls, preferences):
        """From Preferences, or from a dict of the same keys (the Settings Test button sends one)."""
        get = preferences.get if isinstance(preferences, dict) else (lambda key, default: getattr(preferences, key, default))
        screens = tuple((surface, clean(get(key, "")), clean(get(key + "_tagline", ""), TAGLINE_LIMIT))
                        for surface, key in SCREEN_KEYS.items()) if get("brand_spread", "") == "custom" else ()
        return cls(clean(get("brand_text", "")), clean(get("brand_tagline", ""), TAGLINE_LIMIT),
                   *(choice(preferences, key) for key in ("brand_show", "brand_lettering", "brand_style",
                                                          "brand_spread", "brand_reveal", "brand_startup")),
                   screens=screens)

    @property
    def has_content(self):
        if self.spread == "custom":
            return any(title or subtitle for _, title, subtitle in self.screens)
        return bool(self.text)

    @property
    def at_startup(self):
        return self.has_content and self.show in ("startup", "both")

    @property
    def on_screensavers(self):
        return self.has_content and self.show in ("screensavers", "both")

    @property
    def scale(self):
        return 2 if self.style == "wide" and self.lettering == "big" else 1

    def replace(self, **changes):
        return BrandOptions(**{**self.__dict__, **changes})


def big_width(word, scale=1):
    return len(word) * (LETTER_WIDTH * scale + 1) - 1 if word else 0


def flow(words, sizer, gap, capacity):
    """Fill screens left to right with whole words where they fit. Returns [[word, ...] per screen]."""
    screens, line, used = [], [], 0
    for word in words:
        width = sizer(word)
        while width > capacity and len(word) > 1:  # a word wider than a screen is split at the screen edge
            cut = max(1, len(word) * capacity // width)
            while cut > 1 and sizer(word[:cut]) > capacity:
                cut -= 1
            if line:
                screens.append(line)
                line, used = [], 0
            screens.append([word[:cut]])
            word = word[cut:]
            width = sizer(word)
        needed = width + (gap if line else 0)
        if line and used + needed > capacity:
            screens.append(line)
            line, used = [], 0
            needed = width
        line.append(word)
        used += needed
    if line:
        screens.append(line)
    return screens


def big_line(words, scale=1):
    """One screen's big words as five rows of booleans, words WORD_GAP apart, each dot scale cells wide."""
    rows = [[] for _ in range(BIG_ROWS)]
    for number, word in enumerate(words):
        if number:
            for row in rows:
                row.extend([False] * WORD_GAP)
        for index, char in enumerate(word):
            glyph = FONT.get(char)
            if index:
                for row in rows:
                    row.append(False)
            for row in range(BIG_ROWS):
                for dot in (glyph[row] if glyph else "....."):
                    rows[row].extend([dot == "#"] * scale)
    return rows


def text_cells(cells, row, text):
    offset = max(0, (WIDTH - len(text)) // 2)
    for column, char in enumerate(text[:WIDTH]):
        if char != " ":
            cells[row][offset + column] = ord(char)


def split_name(text, count):
    """Balance visible letters, keeping spaces inside each fragment. Short names repeat."""
    letters = [index for index, char in enumerate(text) if char != " "]
    if len(letters) < count:
        return [text] * count
    cuts = [letters[round(i * len(letters) / count)] for i in range(count)] + [len(text)]
    return [text[start:end].strip() for start, end in zip(cuts, cuts[1:])]


def layout(surfaces, options):
    """What each screen shows when settled: {surface: [row cells]}, each cell a code or None (blank).

    Big lettering marks letter dots with LIT. Text lettering puts the name on the middle row with the
    tagline under it. Across the desk, the name flows over the screens in desk order, centred on the desk;
    with big letters the tagline follows on the next free screens.
    """
    surfaces = tuple(surfaces)
    lettering = options.lettering
    scale = options.scale
    words = options.text.upper().split() if lettering == "big" else options.text.split()
    sizer = (lambda word: big_width(word, scale)) if lettering == "big" else len
    gap = WORD_GAP if lettering == "big" else 1
    tag_words = options.tagline.split()
    blank = {surface: [[None] * WIDTH for _ in range(screen_rows(surface))] for surface in surfaces}
    if not surfaces:
        return blank
    if options.spread in ("custom", "fill"):
        if options.spread == "custom":
            lines = {surface: (name, tag) for surface, name, tag in options.screens}
        else:
            lines = dict(zip(surfaces, zip(split_name(options.text, len(surfaces)),
                                           split_name(options.tagline, len(surfaces)))))
            # Keep all parts of one word at the same scale.
            longest = max((name for name, _ in lines.values()), key=len)
            if big_width(longest, scale) > WIDTH:
                scale = 1
            if big_width(longest) > WIDTH or options.tagline or any(c not in FONT and c != " " for c in options.text.upper()):
                lettering = "text"
        for surface in surfaces:
            name, tag = lines.get(surface, ("", ""))
            if not name and not tag:
                continue
            big = lettering == "big" and name and not tag and all(c in FONT or c == " " for c in name.upper())
            size = scale if big_width(name, scale) <= WIDTH else 1
            if big and big_width(name) <= WIDTH:
                draw_line(blank[surface], name.upper().split(), "big", size, "")
            else:
                draw_line(blank[surface], (name or tag).split(), "text", 1, tag if name else "")
        return blank
    if not words or not surfaces:
        return blank
    if options.spread == "every":
        if lettering == "big" and sum(sizer(word) for word in words) + gap * (len(words) - 1) > WIDTH:
            if scale > 1:
                return layout(surfaces, options.replace(style="solid"))
            return layout(surfaces, options.replace(lettering="text"))
        for surface in surfaces:
            draw_line(blank[surface], words, lettering, scale, options.tagline)
        return blank
    lines = flow(words, sizer, gap, WIDTH)
    if len(lines) > len(surfaces) and lettering == "big":
        # Too long for big letters on this desk: try plain width, then text (32 characters a screen).
        if scale > 1:
            return layout(surfaces, options.replace(style="solid"))
        return layout(surfaces, options.replace(lettering="text"))
    lines = lines[:len(surfaces)]
    tag_lines = []
    if tag_words and lettering == "big":
        tag_lines = [" ".join(line) for line in flow(tag_words, len, 1, WIDTH)]
        if len(lines) + len(tag_lines) > len(surfaces):
            tag_lines = []
    first = (len(surfaces) - len(lines) - len(tag_lines)) // 2
    for index, line in enumerate(lines):
        surface = surfaces[first + index]
        draw_line(blank[surface], line, lettering, scale, None)
    for index, line in enumerate(tag_lines):
        text_cells(blank[surfaces[first + len(lines) + index]], BIG_ROWS // 2, line)
    if tag_words and lettering == "text":
        # Under the name, across the same screens and on to the next ones.
        tag_flow = [" ".join(line) for line in flow(tag_words, len, 1, WIDTH)]
        for offset, line in enumerate(tag_flow[:len(surfaces) - first]):
            text_cells(blank[surfaces[first + offset]], BIG_ROWS // 2 + 1, line)
    return blank


def draw_line(cells, words, lettering, scale, tagline):
    if lettering == "big":
        dots = big_line(words, scale)
        offset = (WIDTH - len(dots[0])) // 2
        for row in range(min(BIG_ROWS, len(cells))):
            for column, lit in enumerate(dots[row]):
                if lit:
                    cells[row][offset + column] = LIT
        return
    middle = len(cells) // 2 - (1 if tagline else 0)
    text_cells(cells, middle, " ".join(words))
    if tagline:
        text_cells(cells, middle + 1, tagline)


def paint(style, code, texture, speckle):
    """A settled cell in a style. code None is background; LIT is a big letter dot; else a character."""
    if code is None:
        if style == "on_static":
            return speckle
        return LIT if style == "inverted" else SPACE
    if code == LIT:
        if style == "junk":
            return texture
        if style == "inverted":
            return speckle
        return LIT
    if style == "inverted":
        return code | INVERT
    if style == "junk":
        return code | INVERT
    return code


def brand_frames(surfaces, options, seed=11):
    """REVEAL_FRAMES reveal steps then HOLD_FRAMES held (Shimmer twinkles), for every screen, as row payloads."""
    surfaces = tuple(surfaces)
    settled = layout(surfaces, options)
    dark = set()
    if options.spread == "custom":
        dark = set(surfaces) - {surface for surface, name, tag in options.screens if name or tag}
    columns, span = desk_columns(surfaces)
    desk_x = {surface: xs for surface, xs in columns}
    rnd = random.Random(seed)
    # Fixed textures per cell so letters and backgrounds keep their speckle while the name holds.
    # The speckle is mostly empty cells and the faintest junk codes, so the name stays readable through it.
    texture = {(surface, row, column): (rnd.choice(DENSE), rnd.choice(FAINT) if rnd.random() < SPECKLE else SPACE)
               for surface in surfaces for row in range(screen_rows(surface)) for column in range(WIDTH)}
    order = sorted({(desk_x[surface][column], row) for surface, cells in settled.items()
                    for row, line in enumerate(cells) for column, code in enumerate(line) if code is not None})
    rank = {key: index / max(1, len(order) - 1) for index, key in enumerate(order)}
    background = paint(options.style, None, SPACE, SPACE)
    frames = []
    for step in range(REVEAL_FRAMES + HOLD_FRAMES):
        progress = min(1.0, step / REVEAL_FRAMES)
        holding = step > REVEAL_FRAMES
        frame = {}
        for surface in surfaces:
            name, display = surface
            for row, line in enumerate(settled[surface]):
                if surface in dark:
                    frame[name, display, row] = bytes([SPACE]) * WIDTH
                    continue
                payload = bytearray()
                for column, code in enumerate(line):
                    x = desk_x[surface][column]
                    dense, sparse = texture[surface, row, column]
                    shown = paint(options.style, code, dense, sparse)
                    if holding and options.style == "shimmer" and code is not None and rnd.random() < 0.18:
                        shown = rnd.choice(DENSE) if code == LIT else code | INVERT
                    payload.append(reveal(options.reveal, shown, code is not None, progress, x / max(1, span),
                                          rank.get((x, row), 0), rnd, background))
                frame[name, display, row] = bytes(payload)
        frames.append(frame)
    return frames


def reveal(style, shown, filled, progress, place, rank, rnd, background=SPACE):
    """One cell partway through a reveal. place: 0-1 along the desk; rank: 0-1 among filled cells."""
    if style == "none" or progress >= 1:
        return shown
    if style == "type":
        # Filled cells appear one after another along the desk, a bright cursor block leading.
        if not filled:
            return shown
        if rank < progress:
            return shown
        return LIT if rank - progress < 0.06 and background != LIT else background
    if style == "sweep":
        # A band of static crosses the desk, gaps included, leaving the name behind it.
        edge = progress * 1.2 - 0.1
        if place < edge - 0.1:
            return shown
        if place < edge:
            return rnd.choice(DENSE + SPARSE)
        return SPACE
    # Decode: every cell flickers through junk and settles at random, like the NUDGE logo.
    if rnd.random() < progress:
        return shown
    return rnd.choice(DENSE) if filled else (rnd.choice(SPARSE + DENSE) if rnd.random() > progress else SPACE)


def corner_label(options, fallback, surface=None):
    """The screensaver corner: the name (with its tagline if it fits) in place of NUDGE and the version."""
    if not options.on_screensavers:
        return fallback
    if options.spread == "custom":
        return next(((name or tag)[:24].encode("ascii", "replace")
                     for screen, name, tag in options.screens if screen == surface), b"")
    label = options.text if not options.tagline else f"{options.text} - {options.tagline}"
    return (label if len(label) <= 24 else options.text[:24]).encode("ascii", "replace")


__all__ = ["BRAND_CHOICES", "BRAND_SECONDS", "BrandOptions", "DEFAULTS", "FONT", "FRAME_SECONDS",
           "LETTERING_CHOICES", "PREVIEW_SECONDS", "REVEAL_CHOICES", "SHOW_CHOICES", "SPREAD_CHOICES",
           "STARTUP_CHOICES", "STYLE_CHOICES", "brand_frames", "clean", "corner_label", "layout"]

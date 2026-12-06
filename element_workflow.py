"""Decode Resolve's native panel menus and route Mf shortcuts."""

from dataclasses import dataclass
from itertools import combinations
import re


MENU_A = 12
MENU_B = 18
MF_PLAY_REVERSE, MF_STOP, MF_PLAY_FORWARD = 13, 14, 15
MF_PLAYBACK = (MF_PLAY_REVERSE, MF_STOP, MF_PLAY_FORWARD)
MF_PLAYBACK_MASK = sum(1 << button for button in MF_PLAYBACK)
MF_PLAYBACK_KEYS = {MF_PLAY_REVERSE: ord("J"), MF_STOP: ord("K"), MF_PLAY_FORWARD: ord("L")}


@dataclass(frozen=True)
class MfShortcut:
    label: str
    menu_button: int
    native_key: int


# Physical Mf softkeys 0–11 are the four rows below the title on its left OLED.
# Preserve both native menus as an alternate bank for the remaining commands.
MF_SOFTKEYS = (
    MfShortcut("Prev Frame", MENU_A, 0),
    MfShortcut("Next Frame", MENU_A, 1),
    MfShortcut("Grab Still", MENU_B, 6),
    MfShortcut("Prev Node", MENU_B, 9),
    MfShortcut("Next Node", MENU_B, 10),
    MfShortcut("Play Still", MENU_B, 7),
    MfShortcut("Undo", MENU_A, 2),
    MfShortcut("Redo", MENU_A, 5),
    MfShortcut("Node OnOff", MENU_B, 4),
    MfShortcut("Add Serial", MENU_B, 0),
    MfShortcut("Add Par.", MENU_B, 1),
    MfShortcut("Loop", MENU_A, 8),
)
MF_BANK_NAMES = {MENU_A: "Timeline", MENU_B: "Nodes & Stills"}
MF_NATIVE_BANKS = {
    MENU_A: ("Prev Frame", "Next Frame", "Undo", "First Frm", "Last Frame", "Redo",
             "Prev Key", "Next Key", "Loop", "Dynamic", "Static Key", "Save"),
    MENU_B: ("Add Serial", "Add Par.", "Add Layer", "En/Dis All", "Node OnOff", "Delete Node",
             "Grab Still", "Play Still", "UnMix", "Prev Node", "Next Node", "Base Mem"),
}
MF_NATIVE_KEYS = {
    f"menu:{bank}:{index}": MfShortcut(label, bank, index)
    for bank, labels in MF_NATIVE_BANKS.items() for index, label in enumerate(labels)
}
MF_VERIFIED_ACTIONS = {
    "Base Mem": frozenset({"base mem", "base memory"}),
    "En/Dis All": frozenset({"en/dis all", "enable all", "disable all"}),
    "Prev Node": frozenset({"prev node", "prev. node", "previous node"}),
    "Next Node": frozenset({"next node"}),
}
BT_NODE_NAVIGATION = {"previous-node": MF_SOFTKEYS[3], "next-node": MF_SOFTKEYS[4]}
NATIVE_TITLES = {b"Menu A": MENU_A, b"Menu B": MENU_B}
MENU_SLOT_STARTS = (0, 11, 22)
MENU_SLOT_WIDTH = 10
MENU_ROW_WIDTH = 32
INVERSE_VIDEO = 0x80
NATIVE_LABEL_ALIASES = {
    "Base Mem All": "Base All",
    "Base Mem Reset": "Base Reset",
    "Primary >": "Prim A >",
    "Primary Adj": "Primary B",
    "Primary Adj >": "Prim B >",
    "En/Dis Node": "Node OnOff",
    "Invert Wipe": "Inv Wipe",
    "Default Ver": "Def Ver",
    "Preview Mem": "Prev Mem",
    "Color Boost": "Col Boost",
    "Master Offset": "Offset",
    "Wipe Position": "Wipe Pos",
}


def box_menu_label(label, highlighted=False):
    """Draw a centered label, retaining Resolve's highlight as a visible star."""
    if highlighted:
        label = "*" + label[:MENU_SLOT_WIDTH - 1]
    glyphs = label[:MENU_SLOT_WIDTH].center(MENU_SLOT_WIDTH).encode("ascii")
    return bytes(glyph | INVERSE_VIDEO for glyph in glyphs)


def box_menu_row(labels, highlighted_slots=()):
    cells = [box_menu_label(label, slot in highlighted_slots) if label else b" " * MENU_SLOT_WIDTH
             for slot, label in enumerate(labels)]
    return b" ".join(cells).ljust(MENU_ROW_WIDTH, b" ")


def native_menu_cells(row):
    """Return the original labels and highlighted slots, or None for an unclear row."""
    text = bytes(byte & 0x7F for byte in row)
    if len(text) != MENU_ROW_WIDTH or any(not 32 <= byte <= 126 for byte in text):
        return None
    spans_by_slot = _native_menu_spans(text)
    if spans_by_slot is None:
        return None

    labels = []
    highlighted_slots = []
    for slot, (start, end) in enumerate(spans_by_slot):
        name = text[start:end].decode("ascii")
        labels.append(name)
        emphasis = {bool(row[i] & INVERSE_VIDEO) for i in range(start, end) if text[i] != 32}
        if len(emphasis) > 1:
            return None
        if True in emphasis:
            highlighted_slots.append(slot)
    return labels, highlighted_slots


def native_menu_row(row):
    """Box the native Kb, Bt or Mf labels that can be located confidently."""
    cells = native_menu_cells(row)
    if cells is None:
        return row
    labels, highlighted_slots = cells
    return box_menu_row((NATIVE_LABEL_ALIASES.get(label, label) for label in labels), highlighted_slots)


def native_menu_slot(rows, labels):
    matches = []
    for row_index, row in enumerate(rows):
        decoded = native_menu_cells(row)
        if decoded:
            matches.extend(row_index * 3 + column for column, label in enumerate(decoded[0])
                           if label.casefold() in labels)
    return matches[0] if len(matches) == 1 else None


def _native_menu_spans(row):
    """Assign spatially laid-out phrases to the three physical slots."""
    words = tuple(re.finditer(rb"\S+", row))
    if not words:
        return ((0, 0),) * len(MENU_SLOT_STARTS)

    # Resolve centers labels at these anchors and clamps them at the display edge.
    # Some labels request left or right alignment. Long neighbors can leave a
    # single space between two labels, just as the words within each label do.
    gaps = {index for index in range(1, len(words))
            if words[index].start() - words[index - 1].end() > 1}
    options = []
    for count in range(len(gaps) + 1, min(len(words), len(MENU_SLOT_STARTS)) + 1):
        for cuts in combinations(range(1, len(words)), count - 1):
            if not gaps.issubset(cuts):
                continue
            stops = (0, *cuts, len(words))
            spans = [(words[start].start(), words[end - 1].end()) for start, end in zip(stops, stops[1:])]
            if any(end - start > 16 for start, end in spans):
                continue
            for anchors in combinations(MENU_SLOT_STARTS, count):
                distances = [_menu_label_distance(anchor, start, end) for anchor, (start, end) in zip(anchors, spans)]
                if max(distances) <= 3:
                    options.append((sum(distance ** 2 for distance in distances), anchors, spans))

    options.sort(key=lambda option: option[0])
    # Keep the native row when there is no clear correspondence to the buttons.
    if not options or (len(options) > 1 and options[1][0] - options[0][0] < 2):
        return None
    _, anchors, spans = options[0]
    assigned = dict(zip(anchors, spans))
    return tuple(assigned.get(anchor, (0, 0)) for anchor in MENU_SLOT_STARTS)


def _menu_label_distance(anchor, start, end):
    length = end - start
    remaining = MENU_SLOT_WIDTH - length
    centered = anchor + int(remaining / 2)
    positions = (centered, anchor, anchor + remaining)
    # Prefer the normal centered placement over left/right-aligned alternatives.
    return min(penalty + abs(start - max(0, min(MENU_ROW_WIDTH - length, position)))
               for penalty, position in zip((0, 2, 2), positions))


def native_menu(title):
    """Identify a stock Mf title row from the daemon, including inverse glyphs."""
    plain = bytes(byte & 0x7F for byte in title)
    return NATIVE_TITLES.get(b" ".join(plain.split()))


def softkey_pulses(index, confirmed_menu=None, stock=False):
    """Return native button indices to pulse for one physical Mf softkey."""
    if not 0 <= index < len(MF_SOFTKEYS):
        raise ValueError("Expected an Mf softkey index from 0 through 11")
    if stock:
        return (index,)
    shortcut = MF_SOFTKEYS[index]
    if confirmed_menu == shortcut.menu_button:
        return (shortcut.native_key,)
    return shortcut.menu_button, shortcut.native_key

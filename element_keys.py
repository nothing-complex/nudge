"""Built-in Resolve shortcuts and single user-defined Windows key combinations."""

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
VK_UP, VK_DOWN, VK_HOME = 0x26, 0x28, 0x24

# action key -> (button label, what it does, modifiers, virtual key)
RESOLVE_KEYS = {
    "key:highlight": ("Highlight", "Highlight (qualifier and window matte)", (VK_SHIFT,), ord("H")),
    "key:split-screen": ("Split View", "Split Screen", (VK_CONTROL, VK_MENU), ord("W")),
    "key:bypass": ("Bypass All", "Bypass All Grades", (VK_SHIFT,), ord("D")),
    "key:cinema-viewer": ("Cinema", "Cinema Viewer", (), ord("P")),
    "key:outside-node": ("Outside", "Add Outside Node", (VK_MENU,), ord("O")),
    "key:reset-grade": ("Reset Grade", "Reset Grades and Nodes", (VK_CONTROL,), VK_HOME),
    "key:next-version": ("Next Ver", "Next Version", (VK_CONTROL,), ord("N")),
    "key:previous-version": ("Prev Ver", "Previous Version", (VK_CONTROL,), ord("B")),
    "key:toggle-node": ("Node On/Off", "Enable/Disable Current Node", (VK_CONTROL,), ord("D")),
}
KEY_LABELS = {key: label for key, (label, _, _, _) in RESOLVE_KEYS.items()}


MODIFIERS = ((1, VK_CONTROL, "Ctrl"), (2, VK_MENU, "Alt"), (4, VK_SHIFT, "Shift"))
# Button labels use the ten-column text rows, never the shorter graphics cells.
SHORTCUT_LABEL_LIMIT = 10
KEY_NAMES = {
    **{vk: chr(vk) for vk in (*range(48, 58), *range(65, 91))},
    **{112 + i: f"F{i + 1}" for i in range(24)},
    **{96 + i: f"Num {i}" for i in range(10)},
    8: "Backspace", 9: "Tab", 13: "Enter", 32: "Space", 33: "Page Up", 34: "Page Down",
    35: "End", 36: "Home", 37: "Left", 38: "Up", 39: "Right", 40: "Down", 45: "Insert", 46: "Delete",
    106: "Num *", 107: "Num +", 109: "Num -", 110: "Num .", 111: "Num /",
    186: ";", 187: "=", 188: ",", 189: "-", 190: ".", 191: "/", 192: "Grave",
    219: "[", 220: "\\", 221: "]", 222: "'", 226: "OEM 102",
}


def chord(mask, vk):
    """One Windows virtual key with optional modifiers. Never a script or sequence."""
    if type(mask) is not int or not 0 <= mask <= 7 or type(vk) is not int or vk not in KEY_NAMES:
        return None
    if (mask & 2 and vk in (9, 32, 115)) or (mask & 3 == 3 and vk == 46):
        return None
    return "+".join([name for bit, _, name in MODIFIERS if bit & mask] + [KEY_NAMES[vk]])


def make_custom(mask, vk, label):
    if (not chord(mask, vk) or not isinstance(label, str) or not 1 <= len(label) <= SHORTCUT_LABEL_LIMIT
            or not label.isascii() or not label.isprintable() or label != label.strip()):
        return None
    return f"custom:{mask}:{vk}:{label}"


def custom_key(action):
    if not isinstance(action, str) or not action.startswith("custom:") or len(action) > 24:
        return None
    parts = action.split(":", 3)
    if len(parts) != 4 or not all(p.isascii() and p.isdecimal() for p in parts[1:3]):
        return None
    mask, vk, label = int(parts[1]), int(parts[2]), parts[3]
    return (mask, vk, label) if make_custom(mask, vk, label) == action else None


def resolve_key(action):
    if custom := custom_key(action):
        mask, vk, label = custom
        return label, chord(mask, vk), tuple(key for bit, key, _ in MODIFIERS if bit & mask), vk
    return RESOLVE_KEYS.get(action)


def is_resolve_key(action):
    return resolve_key(action) is not None


__all__ = ["KEY_LABELS", "RESOLVE_KEYS", "SHORTCUT_LABEL_LIMIT", "chord", "custom_key", "make_custom", "resolve_key", "is_resolve_key"]

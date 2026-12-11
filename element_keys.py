"""Resolve keyboard actions on panel buttons (Bt Keys, Mf Shortcuts): reach without screen positions.

Each action sends Resolve's default keyboard shortcut for it to the verified, focused Resolve project
window, only while no key is held. If you changed the shortcut in Resolve's Keyboard Customization, the
action follows Resolve's default, not yours.
"""

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
VK_UP, VK_DOWN, VK_HOME = 0x26, 0x28, 0x24

# action key -> (button label, what it does, modifiers, virtual key)
RESOLVE_KEYS = {
    "key:previous-grade": ("Prev Grade", "Apply Grade from One Clip Prior", (), 0xBB),  # =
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


def is_resolve_key(action):
    return action in RESOLVE_KEYS


__all__ = ["KEY_LABELS", "RESOLVE_KEYS", "is_resolve_key"]

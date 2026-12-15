"""Linux input edges. Resolve shortcuts stay on the original verified X window."""
import time

from element_focus import PlaybackKeys
from element_keys import chord, VK_CONTROL, VK_MENU, VK_SHIFT
from element_pointer import Pointer, BUTTON_FLAGS, MOUSEEVENTF_MOVE, MOUSEEVENTF_WHEEL, WHEEL_DELTA

SYMBOLS = {
    **{k: chr(k).lower() for k in (*range(48, 58), *range(65, 91))},
    **{112 + k: f"F{k+1}" for k in range(24)}, **{96 + k: f"KP_{k}" for k in range(10)},
    8: "BackSpace", 9: "Tab", 13: "Return", 32: "space", 33: "Prior", 34: "Next",
    35: "End", 36: "Home", 37: "Left", 38: "Up", 39: "Right", 40: "Down", 45: "Insert", 46: "Delete",
    106: "KP_Multiply", 107: "KP_Add", 109: "KP_Subtract", 110: "KP_Decimal", 111: "KP_Divide",
    186: "semicolon", 187: "equal", 188: "comma", 189: "minus", 190: "period", 191: "slash",
    192: "grave", 219: "bracketleft", 220: "backslash", 221: "bracketright", 222: "apostrophe",
    226: "less", VK_CONTROL: "Control_L", VK_MENU: "Alt_L", VK_SHIFT: "Shift_L",
}
KEY_CODES = {v.lower(): k for k, v in SYMBOLS.items()}
KEY_CODES.update({"page_up": 33, "page_down": 34, "iso_left_tab": 9, "kp_enter": 13,
                  "plus": 187, "underscore": 189, "colon": 186, "question": 191, "quotedbl": 222,
                  "braceleft": 219, "braceright": 221, "bar": 220, "asciitilde": 192})
MODS = {VK_SHIFT: 1, VK_CONTROL: 4, VK_MENU: 8}


def recorded_shortcut(name, state):
    if state & (64 | 128):
        return None  # Super or AltGr
    key = KEY_CODES.get(name.lower())
    mask = (state & 4) >> 2 | (state & 8) >> 2 | (state & 1) << 2
    return (mask, key) if chord(mask, key) else None


class X11Keys:
    def __init__(self, transport, current_project):
        self.transport, self.current = transport, current_project
        self.down = {}

    def playback_target(self, project):
        if not project or self.current() != project:
            return None
        try:
            return self.transport.target(project)
        except self.transport.errors:
            return None

    def shortcut_target(self, project, key, owned):
        t = self.transport
        try:
            if key not in SYMBOLS or t.root.query_pointer().mask & (1 | 4 | 8 | 64 | 128):
                return None
            if any(k in MODS and k not in owned for k in self.down):
                return None
            return self.playback_target(project)
        except t.errors:
            return None

    def event(self, vk, pressed, project, target):
        t = self.transport
        state = sum(MODS.get(v, 0) for v in self.down)
        code = t.display.keysym_to_keycode(t.XK.string_to_keysym(SYMBOLS[vk]))
        if not code:
            return False
        if pressed:
            if self.playback_target(project) != target or t.display.get_input_focus().focus != target:
                return False
        elif not t.belongs(target, project):
            return True  # original window closed, never release into its replacement
        kind = t.event.KeyPress if pressed else t.event.KeyRelease
        target.send_event(kind(window=target, root=t.root, child=t.X.NONE, time=t.X.CurrentTime,
                               root_x=0, root_y=0, event_x=0, event_y=0, state=state,
                               same_screen=1, detail=code),
                          event_mask=t.X.KeyPressMask if pressed else t.X.KeyReleaseMask)
        t.display.flush()
        return True

    def shortcut_events(self, downs, ups, project=None, target=None):
        sent = 0
        try:
            for vk in downs:
                if vk in self.down or not self.event(vk, True, project, target):
                    return sent
                self.down[vk] = (project, target)
                sent += 1
            for vk in ups:
                if vk in self.down and not self.event(vk, False, *self.down[vk]):
                    return sent
                self.down.pop(vk, None)
                sent += 1
        except self.transport.errors:
            pass
        return sent

    def playback_down(self, project, key, held):
        target = self.shortcut_target(project, key, ())
        if target and (not held or target == held) and self.shortcut_events([key], (), project, target):
            return target, key


class X11Playback(PlaybackKeys):
    def release(self, key):
        if key in self.held:
            self.repeat_key = None
            if not self.window.shortcut_events((), [key]):
                self.pending_up.add(key)
                return
            self.pending_up.discard(key)
            del self.held[key]
            if not self.held:
                self.project = self.target = None

    def repeat(self, now):
        key = self.repeat_key
        if key is None or now < self.repeat_at:
            return
        try:
            if (not self.pending_up and self.window.shortcut_target(self.project, key, ()) == self.target
                    and self.window.event(key, True, self.project, self.target)):
                self.repeat_at = now + self.REPEAT_INTERVAL
                return
        except self.window.transport.errors:
            pass
        self.clear()


class X11Pointer(Pointer):
    """XTest only affects the X desktop. Never inject into native Wayland clients."""
    def __init__(self, transport):
        from Xlib.ext import xtest
        self.transport = transport
        self.inject = xtest.fake_input
        self.pressed = set()
        super().__init__()
        self.tick = lambda: int(time.monotonic() * 1000)
        self.available = transport.display.has_extension("XTEST")

    def reset_precision(self):
        super().reset_precision()
        self.notches = 0

    def send(self, flags, dx=0, dy=0, data=0):
        if not self.available:
            return
        t = self.transport
        x, d = t.X, t.display
        try:
            if flags == MOUSEEVENTF_MOVE:
                p = t.root.query_pointer()
                bounds = d.screen()
                self.inject(d, x.MotionNotify, root=t.root,
                            x=max(0, min(p.root_x + dx, bounds.width_in_pixels - 1)),
                            y=max(0, min(p.root_y + dy, bounds.height_in_pixels - 1)))
            elif flags == MOUSEEVENTF_WHEEL:
                self.notches = data if data * self.notches < 0 else self.notches + data
                button = 4 if self.notches > 0 else 5
                for _ in range(min(32, abs(self.notches) // WHEEL_DELTA)):
                    self.inject(d, x.ButtonPress, detail=button)
                    self.inject(d, x.ButtonRelease, detail=button)
                self.notches = self.notches % WHEEL_DELTA if button == 4 else -(-self.notches % WHEEL_DELTA)
            else:
                button = 1 if flags in (BUTTON_FLAGS["left", True], BUTTON_FLAGS["left", False]) else 3
                if flags in (BUTTON_FLAGS["left", True], BUTTON_FLAGS["right", True]):
                    if t.root.query_pointer().mask & (x.Button1Mask if button == 1 else x.Button3Mask):
                        return
                    self.inject(d, x.ButtonPress, detail=button)
                    self.pressed.add(button)
                elif button in self.pressed:
                    self.inject(d, x.ButtonRelease, detail=button)
                    self.pressed.discard(button)
            d.flush()
        except t.errors:
            self.available = False

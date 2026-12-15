"""Visible Color palette fallback when Resolve doesn't register with AT-SPI.

Match the actual toolbar button, heading and field group in the foreground
project. Never move the desktop pointer or click through another application's
window. Unknown layout, disabled controls or a changed target cancel the turn.
"""
from functools import cached_property
from hashlib import sha256
import re
import time

from element_linux_tiles import TILES
from element_linux_hdr import LinuxBlackOffset

HDR = ("sliderTemperature", "sliderTint", "sliderHue", "sliderContrast", "sliderPivot",
       "sliderMidDetail", "sliderBlackOffset")
BT = {"Curves": "curves", "Windows": "windows", "Tracker": "tracker", "Blur": "blur",
      "Key": "key", "Qualifier": "qualifier", "HSL Fine": "qualifier", "Sizing": "sizing",
      "High Clip": "curves", "Low Clip": "curves", "HDR Wheels": "hdr", "Primary A": "primaries"}
# Width of the inner top border; controls are sorted in reading order.
ROWS = {"primaries": (44, 6), "hdr": (40, 7), "qualifier": (31, 12), "key": (44, 8),
        "curves": (46, 4), "sizing": (57, 8), "blur": (37, 9), "windows": (50, 12)}
PRIMARY = {"saturation": 3, "hue": 4, "luma_mix": 5}
HDR_FIELDS = {"hdr:" + name: i for i, name in enumerate(HDR)}
HDR_FIELDS["hdr_black_offset"] = 6


# The link icon has a transient highlighted state after a click. Include
# the whole link + R/G/B group so a partial selection can never count as RGB.
SOFT_CHANNELS = {
    "995918bd81d849569be9": "master", "b347f5a590df9e4ab991": "master",
    "35ed77904827c2ffc545": "R", "925305517e03008bcdbd": "G",
    "29d429f0eb66d72acfcc": "B", "c0651fba87132392f873": "R",
}
CHANNEL_BUTTONS = {"master": 101, "R": 123, "G": 150, "B": 177}


class View:
    def __init__(self, data, width):
        self.data, self.width = data, width
        self.height = len(data) // width

    def rect(self, x, y, w, h):
        if x < 0 or y < 0 or x + w > self.width or y + h > self.height:
            return b""
        return b"".join(self.data[start:start+w] for start in range(
            y * self.width + x, (y+h) * self.width + x, self.width))

    def locate(self, name):
        dx, dy, w, h, strip, digest = TILES[name]
        needle = bytes.fromhex(strip)
        pos = -1
        found = None
        for _ in range(32):
            pos = self.data.find(needle, pos+1)
            if pos < 0:
                return found
            y, x = divmod(pos, self.width)
            x, y = x-dx, y-dy
            if sha256(self.rect(x, y, w, h)).hexdigest().startswith(digest):
                if found is not None:
                    return None
                found = (x, y, w, h)
        return None

    def soft_channel(self):
        soft = self.locate("soft")
        if not soft or not self.locate("curves") or not self.locate("curves-on"):
            return None
        x, y = soft[:2]
        stamp = sha256(self.rect(x+86, y, 110, 27)).hexdigest()[:20]
        channel = SOFT_CHANNELS.get(stamp)
        return (x, y, channel) if channel else None

    def control(self, palette, index, channel="master"):
        heading = self.locate(palette)
        if not heading or not self.locate(palette + "-on"):
            return None
        left, top = heading[:2]
        if palette == "curves" and index >= 4:
            soft = self.soft_channel()
            if index > 7 or not soft or soft[2] != channel:
                return None
            x, y = soft[0]+70, soft[1]+43+(index-4)*27
            row = self.rect(x-5, y, 163, 1)
            thumb = re.search(rb"\x91{7}", row)
            if thumb and row.count(b"\x17") >= 135:
                return (x-2+thumb.start(), y, x-2+thumb.start(), y, row)
            return None
        width, count = ROWS[palette]
        # All six controls on the Primaries footer must agree, including the three
        # labels to the left of the target. No dependence on absolute X/Y.
        if palette == "primaries":
            footprint = ("373a85139f7da4a308e1", "a390e0221884cc068b25", "ccd75abc95714dbf5c60",
                         "7b7afecfefce6c6e4451", "f11e23f6464ebdade57c", "1abac8633f43c79a7d2c")
        boxes = []
        end = min(top+650, self.height)*self.width
        edge = self.right_start if palette in ("primaries", "hdr") else self.width
        needle = bytes([7])*width
        start = (top+22)*self.width
        while (pos := self.data.find(needle, start, end)) >= 0:
            start = pos+width
            y, x = divmod(pos, self.width)
            if (not left <= x < edge or self.data[pos-1] == 7 or self.data[pos+width:pos+width+1] == needle[:1]
                    or self.rect(x, y+1, 1, 1) != b"\x1f"):
                continue
            if palette == "primaries":
                label = self.rect(x-20, y+2, 19, 16)
                if len(boxes) >= count or sha256(label).hexdigest()[:20] != footprint[len(boxes)]:
                    continue
            content = self.rect(x, y+1, width, 18)
            if content and max(content) > 160:
                boxes.append((x, y, content))
        if len(boxes) != count or not 0 <= index < count:
            return None
        x, y, pixels = boxes[index]
        # Reset only when the numeric label itself is verified adjacent.
        reset = x-11 if palette in ("primaries", "hdr", "key", "qualifier", "windows") else None
        return x+width//2, y+9, reset, y+9, pixels

    @cached_property
    def right_start(self):
        for name in ("curves", "qualifier", "windows", "tracker", "key", "blur", "sizing"):
            if tile := self.locate(name):
                return tile[0]
        return self.width


class LinuxPalette:
    def __init__(self):
        self.transport = None
        self.side = 1

    def close(self):
        if self.transport:
            self.transport.close()
            self.transport = None

    def capture(self, project, valid, *, inspector=False):
        from element_linux_transport import X11Transport
        if not self.transport:
            self.transport = X11Transport()
        t = self.transport
        target = t.target(project)
        if not target or not valid():
            return None
        w = target
        for _ in range(32):
            if t.property(w, "_NET_WM_PID", t.atom.CARDINAL):
                break
            w = w.query_tree().parent
        else:
            return None
        g = w.get_geometry()
        if g.depth not in (24, 32) or not 640 <= g.width <= 10000 or g.height < 500:
            return None
        height = min(g.height, 720)
        top = 0 if inspector else g.height-height
        data = w.get_image(0, top, g.width, height, t.X.ZPixmap, 0xffffffff).data
        if len(data) != 4*g.width*height:
            return None
        return w, top, View(data[2::4], g.width)

    def gesture(self, project, valid, frame, x, y, dx=None, clicks=1):
        window, top, view = frame
        t = self.transport
        y += top
        if x is None or not 0 <= x+(dx or 0) < view.width:
            return False
        # Separate successive short drags so Qt does not open a numeric editor
        # on the second turn. Only offset a verified numeric cell, never a thumb.
        def event(kind, px, state):
            origin = t.root.translate_coords(window, px, y)
            window.send_event(kind(window=window, root=t.root, child=t.X.NONE, time=int(time.monotonic()*1000) & 0xffffffff,
                                   root_x=origin.x, root_y=origin.y, event_x=px, event_y=y,
                                   state=state, detail=0 if kind == t.event.MotionNotify else 1, same_screen=1))
            t.display.sync()
            time.sleep(.005)
        for _ in range(clicks):
            if (not valid() or not t.target(project) or not t.belongs(window, project)
                    or t.root.query_pointer().mask & 0x1fcd):
                return False
            event(t.event.ButtonPress, x, 0)
            try:
                if dx and valid() and t.target(project):
                    event(t.event.MotionNotify, x+dx, t.X.Button1Mask)
            finally:
                event(t.event.ButtonRelease, x+(dx or 0), t.X.Button1Mask)
        return True

    def open(self, request, valid):
        action = request.action
        circle = action == "circle-window"
        palette = "windows" if circle else "hdr" if action == "hdr-wheels" else BT.get(action)
        if not palette:
            return "Unavailable"
        project = request.project
        current = lambda: time.monotonic() < request.deadline and valid()
        frame = self.capture(project, current)
        if not frame:
            return "Unavailable"
        icon = frame[2].locate(palette + "-off")
        if icon and not self.gesture(project, current, frame, icon[0]+16, icon[1]+10):
            return "Unavailable"
        for _ in range(6):
            if icon:
                time.sleep(.025)
                frame = self.capture(project, current)
            if not frame:
                break
            view = frame[2]
            if view.locate(palette+"-on") and view.locate(palette):
                if circle:
                    tile = view.locate("circle")
                    if not tile or not self.gesture(project, current, frame, tile[0]+16, tile[1]+14):
                        return "Open Window"
                    return "Circle requested"
                return "HDR Wheels open" if palette == "hdr" else action
            if not icon:
                break
        return "Unavailable"

    def select_channel(self, project, valid, frame, channel):
        state = frame[2].soft_channel()
        if not state:
            return None
        x, y, selected = state
        if selected == channel:
            return frame
        if not self.gesture(project, valid, frame, x + CHANNEL_BUTTONS[channel], y + 13):
            return None
        for _ in range(5):
            time.sleep(.018)
            updated = self.capture(project, valid)
            if not updated or updated[:2] != frame[:2]:
                return None
            if updated[2].soft_channel() == (x, y, channel):
                return updated
        return None

    def adjust(self, request, valid):
        project, field = request.project, request.field
        channel = "master"
        if field in HDR_FIELDS:
            palette, index = "hdr", HDR_FIELDS[field]
        elif field in PRIMARY:
            palette, index = "primaries", PRIMARY[field]
        else:
            palette, _, index = field.partition(":")
            if ":" in index:
                index, _, channel = index.partition(":")
                if palette != "curves" or index not in ("4", "5", "6", "7") or channel not in ("R", "G", "B"):
                    return None, "No field"
            if palette not in ROWS or not index.isdecimal():
                return None, "No field"
            index = int(index)
        current = lambda: time.monotonic() < request.deadline and valid()
        frame = self.capture(project, current)
        if frame and palette == "curves" and 4 <= index <= 7:
            frame = self.select_channel(project, current, frame, channel)
        item = frame and frame[2].control(palette, index, channel)
        if not item:
            return None, "Open " + palette[:5]
        x, y, rx, ry, before = item
        again = self.capture(project, current)
        if (not again or again[:2] != frame[:2] or again[2].control(palette, index, channel) != item):
            return None, "Turn again"
        if request.movement is None:
            if rx is None:
                return None, "No reset"
            if palette == "curves" and index >= 4:
                # A double-click on Soft Clip's thumb does not reset it. Use the
                # neutral point within the verified 152px track for this row.
                origin = frame[2].locate("soft")[0] + 70
                center = origin + (76 if index in (4, 6) else 0)
                if center == x:
                    return None, "Centered"
                ok = self.gesture(project, current, frame, x, y, center - x)
            else:
                ok = self.gesture(project, current, frame, rx, ry, clicks=2)
        else:
            dx = max(-96, min(96, round(request.movement)))
            if rx == x:
                origin = frame[2].locate("soft")[0] + 70
                dx = max(origin-x, min(origin+152-x, dx))
            else:
                self.side *= -1
                x += self.side * 6
            ok = dx and self.gesture(project, current, frame, x, y, dx)
        if not ok:
            return None, "Turn again"
        for _ in range(3):
            time.sleep(.018)
            after = self.capture(project, current)
            item = after and after[2].control(palette, index, channel)
            if not item:
                break
            if item[-1] != before:
                return None, "Changed"
        return None, "No change"


class LinuxColor(LinuxBlackOffset):
    def __init__(self):
        super().__init__()
        from element_linux_effects import Effects
        self.visual = LinuxPalette()
        self.effects = Effects(self.visual)

    def close(self):
        self.visual.close()
        super().close()

    def probe(self, request, valid, scan_fx, follow):
        from Xlib import error
        try:
            current = lambda: time.monotonic() < request.deadline and valid()
            binding = self.effects.snapshot(request.project, current)[1] if scan_fx else None
            names = ("Primary A", "HDR Wheels", "Curves", "Qualifier", "Windows", "Sizing", "Blur", "Key")
            frame = self.visual.capture(request.project, current) if follow != "off" and not binding else None
            palettes = frozenset(name for name in (names if follow == "all" else names[:2]) if frame
                                 and frame[2].locate(BT[name]+"-on") and frame[2].locate(BT[name]))
            return binding, palettes
        except (error.XError, error.DisplayError, error.ConnectionClosedError, OSError, UnicodeError):
            return None, frozenset()

    def open_palette(self, request, valid):
        from Xlib import error
        try:
            status = self.visual.open(request, valid)
        except (error.XError, error.DisplayError, error.ConnectionClosedError, OSError, UnicodeError):
            return "Unavailable"
        if status == "Unavailable" and request.action == "hdr-wheels" and valid():
            return super().open_palette(request, valid)
        return status

    def select_channel(self, project, valid, frame, channel):
        state = frame[2].soft_channel()
        if not state:
            return None
        x, y, selected = state
        if selected == channel:
            return frame
        if not self.gesture(project, valid, frame, x + CHANNEL_BUTTONS[channel], y + 13):
            return None
        for _ in range(5):
            time.sleep(.018)
            updated = self.capture(project, valid)
            if not updated or updated[:2] != frame[:2]:
                return None
            if updated[2].soft_channel() == (x, y, channel):
                return updated
        return None

    def adjust(self, request, valid):
        from Xlib import error
        try:
            if request.field.startswith("linuxfx:"):
                return self.effects.adjust(request, valid)
            result = self.visual.adjust(request, valid)
        except (error.XError, error.DisplayError, error.ConnectionClosedError, OSError, UnicodeError):
            return None, "Unavailable"
        if result[1] == "Open hdr" and request.field == "hdr_black_offset" and valid():
            return super().adjust(request, valid)
        return result

"""Selected-node inspector recognition for tested Linux Resolve layouts.

The profiles identify enabled controls by their labels, reset button and
unkeyed diamond. Each decimal position has its own subpixel rendering.
Unknown rows are skipped. Ambiguous nodes or duplicate keys reject the binding.
"""
from decimal import Decimal
from hashlib import sha256
import re
import time

from element_ofx import FxBinding, FxParam, SLIDER, TOGGLE, OPTION
from element_linux_ocr import label, decimal
from element_linux_palette import View

DIGITS = (
    (11, ('dd2db994e19312', 'd07a5e86ae4e60')),
    (21, ('dd2db994e19312', 'd07a5e86ae4e60', 'e1e0f5574b617f', '4f80af70b82874', 'ebf71f36fd36f4', '79a185ace8279d', '52d68408e5d298', '9fff7e67cb5734', 'f433a4d5165a3e', 'd027ee0abb154f')),
    (28, ('dd2db994e19312', 'd07a5e86ae4e60', 'e1e0f5574b617f', '4f80af70b82874', 'ebf71f36fd36f4', '79a185ace8279d', '52d68408e5d298', '9fff7e67cb5734', 'f433a4d5165a3e', 'd027ee0abb154f')),
    (35, ('a2e7835c1f0aa3', '466b4318a32762', '6b0d01c25af359', 'c9d4835d11f294', 'e375cf13ebfb7b', 'c9d6832dedca68', '6495f0dfeb5dd4', '18f2474fa50b26', '3da6158b9cdded', 'b740738d140552')),
)

PROFILES = {
    "c4381c000ad7630f7801": ("Color Compressor", (
        ("Compress Hue", "dbba4779f529fd88e4e5"),
        ("Compress Saturation", "d59c860882917f4b233a"),
        ("Compress Luminance", "a8bf02feae5c843b3a9f"))),
    "374bd82611a4d970600f": ("Gaussian Blur", (("Strength", "4f34a68e867d8a1deec1"),)),
}


def number(view, x, y):
    digits = []
    for dx, hashes in DIGITS:
        glyph = sha256(view.rect(x+dx, y-4, 6, 9)).hexdigest()[:14]
        if glyph not in hashes:
            return None
        digits.append(str(hashes.index(glyph)))
    value = Decimal(digits[0] + "." + "".join(digits[1:]))
    return value if value <= 1 else None


def selected_node(view):
    # The inspector must be docked, with one selected, normal-scale Color node.
    left = view.width - 420
    nodes = []
    for m in re.finditer(rb"\xd1\xe6{92}\xd1", view.data):
        y, x = divmod(m.start(), view.width)
        x -= 3
        if x < 0 or x+100 > left or y < 85:
            continue
        if (view.rect(x,y+5,1,66) == b"\xe6"*66 and view.rect(x+99,y+5,1,66) == b"\xe5"*66
                and view.rect(x+4,y+75,92,1) == b"\xe5"*92):
            nodes.append((x, y, sha256(view.rect(x+5,y+57,90,15)).digest()))
            if len(nodes) > 1:
                return None
    return nodes[0] if nodes else None


def fingerprint(data):
    return sha256(data).hexdigest()[:16]


def matches(column, pattern, offset):
    raw = bytes.fromhex(pattern)
    start = column.find(raw, 110)
    while start >= 0:
        yield start + offset
        start = column.find(raw, start + len(raw))


def scan(view, *, collapsed=None):
    left = view.width - 420
    def crop(x, y, w, h):
        return view.rect(left+x, y, w, h)
    if (fingerprint(crop(4,58,140,27)) != "780b60209d8bbf2b"
            or fingerprint(crop(15,91,28,21)) != "22fb460bff4de9df"
            or fingerprint(crop(335,90,73,23)) != "ea04f376150da974"):
        return None, {}
    node = selected_node(view)
    if node is None:
        return None, {}
    stamp = sha256(crop(8,59,157,53)).hexdigest()[:20]
    profile = PROFILES.get(stamp)
    effect = profile[0] if profile else label(crop(48,93,271,16), 271)
    if not effect:
        return None, {}
    # Start with exact shapes only. OCR is never used to find click positions.
    buttons = view.data[left+392::view.width]
    arrows = view.data[left+20::view.width]
    resets = set(matches(buttons, "282676542127282828282828284e6a1c2628", 9))
    resets.update(matches(buttons, "2828d0811f27282828282828289eb81c2628", 9))
    headers = set(matches(arrows, "28282828284f826824252828282828", 7))
    headers.update(matches(arrows, "282828252627282828282725262828", 7))
    rows, coords, identity = [], {}, []
    group = ""
    for y in sorted(resets | headers):
        def signature(x, dy, width, height):
            return fingerprint(crop(x,y+dy,width,height))
        if signature(15,-10,28,21) == "22fb460bff4de9df":
            break
        if y in headers and signature(16,-7,14,15) in {"f62828160c7e3185", "ab53c745b9e03346"}:
            group = label(crop(32,y-8,300,16), 300)
            if (collapsed is not None and group and y + 10 <= view.height
                    and signature(16,-7,14,15) == "ab53c745b9e03346"):
                collapsed.append(y)
            identity.append((y,signature(32,-8,300,16)))
            continue
        if y not in resets or group is None:
            continue
        if signature(335,-11,73,23) == "ea04f376150da974":
            break
        if signature(374,-9,32,18) not in {"5850f64a7d9e2b74","6edc4b83b3eb7502"}:
            continue
        diamond = signature(351,-9,23,18)
        kind, displayed = SLIDER, ""
        name = None
        rect = (10,y-8,123,16)
        if diamond == "1544326318342555" and signature(280,-10,54,1) == "16f010b46c1490fb":
            if profile and not group:
                digest = sha256(crop(10,y-9,123,18) + crop(351,y-9,23,18)).hexdigest()[:20]
                name = next((key for key, value in profile[1] if digest == value), None)
            value = number(view, left+280, y) if name else None
            if value is None:
                value = decimal(crop(283,y-8,48,16),48)
            if value is None:
                continue
        elif diamond == "c0bdbb476e747a87":
            box = signature(138,-8,15,15)
            if box in {"1486fd587be4c3eb", "16796f19c74f91e2"}:
                kind, value = TOGGLE, Decimal(int(box == "16796f19c74f91e2"))
                rect = (159,y-9,186,16)
            # Studio uses a second arrow tint when the combo has keyboard focus.
            elif signature(310,-8,20,16) in {"58b25a811407ccb6", "bf012baeb72e818e"}:
                displayed = label(crop(144,y-8,162,16),162)
                if not displayed:
                    continue
                kind, value = OPTION, Decimal(0)
            else:
                continue
        else:
            continue
        raw = crop(*rect)
        name = name or label(raw,rect[2])
        if not name or "/" in name:
            continue
        key = group + "/" + name if group else name
        if key in coords:
            return None, {}
        rows.append(FxParam(key,group,name,value,kind=kind,text=displayed))
        coords[key] = y
        identity.append((y,kind,fingerprint(raw)))
    if not rows:
        return None, {}
    token = hash((view.width, stamp, effect, node, tuple(identity)))
    return FxBinding(effect, True, token, 0, tuple(rows)), coords


def inspect(view):
    return scan(view)[0]


class Effects:
    def __init__(self, visual):
        self.visual = visual

    def snapshot(self, project, valid):
        frame = self.visual.capture(project, valid, inspector=True)
        return frame, inspect(frame[2]) if frame else None

    def expand(self, request, valid):
        """Reveal verified groups only after an explicit OFX Knobs press."""
        current = lambda: time.monotonic() < request.deadline and valid()
        frame = self.visual.capture(request.project, current, inspector=True)
        if not frame:
            return "Open FX Settings"
        closed = []
        first = frame[2]
        binding, _ = scan(first, collapsed=closed)
        if not binding or request.action != f"linux-expand:{binding.token}":
            return "Re-arm FX"
        if not closed:
            return "FX ready"
        # Work upwards. Opening a group repaints unrelated dropdowns (e.g.
        # Mosaic Blur's Cell Shape). Require an unchanged effect header,
        # selected node and exact disclosure row at its original position.
        node = selected_node(first)
        left = first.width - 420
        count = 0
        for y in reversed(closed[-8:]):
            if not current():
                break
            again = self.visual.capture(request.project, current, inspector=True)
            if not again or frame[:2] != again[:2]:
                break
            view = again[2]
            if (view.width != first.width or view.height != first.height or selected_node(view) != node
                    or view.rect(left, 58, 420, 55) != first.rect(left, 58, 420, 55)
                    or view.rect(left, y-10, 420, 20) != first.rect(left, y-10, 420, 20)
                    or fingerprint(view.rect(left+16, y-7, 14, 15)) != "ab53c745b9e03346"):
                break
            if not self.visual.gesture(request.project, current, again, left+23, y):
                break
            count += 1
            # Resolve animates each disclosure. Overlapping animations can
            # leave a down arrow with the group's rows still hidden.
            time.sleep(.225)
        return "Read FX groups" if count else "Re-arm FX"

    def step(self, project, valid, frame, y, direction):
        t = self.visual.transport
        window, _, view = frame
        x = view.width - 420 + 138
        combo = t.display.intern_atom("_NET_WM_WINDOW_TYPE_COMBO")
        kind = t.display.intern_atom("_NET_WM_WINDOW_TYPE")
        children = {w.id for w in t.root.query_tree().children
                    if w.get_attributes().map_state == t.X.IsViewable}
        if not self.visual.gesture(project, valid, frame, x+180, y):
            return False
        for _ in range(6):
            time.sleep(.016)
            if not valid() or not t.target(project):
                return False
            for popup in reversed(t.root.query_tree().children):
                if (popup.id in children or popup.get_attributes().map_state != t.X.IsViewable
                        or popup.get_wm_transient_for() != window
                        or combo not in list(self.atoms(popup, kind, t.atom.ATOM))
                        or list(t.property(popup, "_NET_WM_PID", t.atom.CARDINAL)) != [project.process_id]):
                    continue
                g = popup.get_geometry()
                origin = t.root.translate_coords(window, x, y)
                if (g.width != 196 or abs(g.x-origin.x)>1 or g.y > origin.y+15
                        or g.y+g.height < origin.y-15 or not 34 <= g.height <= 2000):
                    continue
                raw = popup.get_image(6,0,1,g.height,t.X.ZPixmap,0xffffffff).data[2::4]
                matches = list(re.finditer(rb"\x1f{22}",raw))
                if len(matches) != 1:
                    continue
                center = matches[0].start()+11
                target = center + direction*22
                # At an endpoint, clicking the current row closes the list.
                if not 11 <= target < g.height-10:
                    target = center
                if not valid() or not t.target(project) or popup.get_wm_transient_for() != window:
                    return False
                pt = t.root.translate_coords(popup,60,target)
                for event, mask in ((t.event.ButtonPress,0), (t.event.ButtonRelease,t.X.Button1Mask)):
                    popup.send_event(event(window=popup,root=t.root,child=t.X.NONE,time=t.X.CurrentTime,
                                           root_x=pt.x,root_y=pt.y,event_x=60,event_y=target,state=mask,
                                           detail=1,same_screen=1))
                    t.display.sync()
                return True
        return False

    @staticmethod
    def atoms(window, name, kind):
        prop = window.get_full_property(name,kind)
        return () if prop is None else prop.value

    def adjust(self, request, valid):
        current = lambda: time.monotonic() < request.deadline and valid()
        _, token, key = request.field.split(":", 2)
        frame = self.visual.capture(request.project, current, inspector=True)
        if not frame:
            return None, "Re-arm FX"
        binding, positions = scan(frame[2])
        if not binding or str(binding.token) != token or key not in positions:
            return None, "Re-arm FX"
        param = next(p for p in binding.params if p.key == key)
        y = positions[key]
        again, check = self.snapshot(request.project, current)
        if not again or frame[:2] != again[:2] or check != binding:
            return None, "Re-arm FX"
        dx = None if request.movement is None else min(96, max(-96, round(request.movement)))
        if param.kind == TOGGLE:
            ok = dx is None and self.visual.gesture(request.project,current,frame,frame[2].width-275,y-1)
        elif param.kind == OPTION:
            ok = dx and self.step(request.project,current,frame,y,1 if dx>0 else -1)
        else:
            x = frame[2].width - (27 if dx is None else 114)
            if dx is not None:
                self.visual.side *= -1
                x += self.visual.side * 8
            ok = dx != 0 and self.visual.gesture(request.project,current,frame,x,y,dx)
        if not ok:
            return None, "Turn again"
        # Retry the read only. A mode change may replace other parameters.
        for _ in range(6):
            time.sleep(.024)
            updated, after = self.snapshot(request.project, current)
            if after is None:
                continue
            if (updated[:2] != frame[:2] or after.effect != binding.effect
                    or selected_node(updated[2]) != selected_node(frame[2])):
                return None, "Re-arm FX"
            if param.kind == SLIDER and after.token != binding.token:
                # A partially repainted row can briefly disappear after reset.
                continue
            new = next((p for p in after.params if p.key == key and p.kind == param.kind), None)
            if new and new.display != param.display:
                return (new.value, "") if param.kind == SLIDER else (None, new.display)
        return None, "No change"

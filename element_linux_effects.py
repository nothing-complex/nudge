"""Selected-node inspector recognition for tested Linux Resolve layouts.

The profiles identify enabled controls by their labels, reset button and
unkeyed diamond. Each decimal position has its own subpixel rendering.
An unknown glyph or ambiguous node border rejects the whole binding.
"""
from decimal import Decimal
from hashlib import sha256
import re
import time

from element_ofx import FxBinding, FxParam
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


def inspect(view):
    # The inspector must be docked, with one selected, normal-scale Color node.
    left = view.width - 420
    profile = PROFILES.get(sha256(view.rect(left+8, 59, 157, 53)).hexdigest()[:20])
    if not profile:
        return None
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
    if not nodes:
        return None
    effect, rows = profile
    params = []
    for i, (label, digest) in enumerate(rows):
        y = 156+i*25
        if sha256(view.rect(left+10,y-9,123,18) + view.rect(left+351,y-9,23,18)).hexdigest()[:20] != digest:
            return None
        if sha256(view.rect(left+374,y-9,32,18)).hexdigest()[:20] not in {'6edc4b83b3eb7502f1dd', '5850f64a7d9e2b74032b'}:
            return None
        value = number(view, left+280, y)
        if value is None:
            return None
        params.append(FxParam(label, "", label, value))
    return FxBinding(effect, True, hash((view.width, effect, nodes[0])), 0, tuple(params))


class Effects:
    def __init__(self, visual):
        self.visual = visual

    def snapshot(self, project, valid):
        frame = self.visual.capture(project, valid, inspector=True)
        return frame, inspect(frame[2]) if frame else None

    def adjust(self, request, valid):
        current = lambda: time.monotonic() < request.deadline and valid()
        _, token, key = request.field.split(":", 2)
        frame, binding = self.snapshot(request.project, current)
        if not binding or str(binding.token) != token:
            return None, "Re-arm FX"
        rows = [p.key for p in binding.params]
        if key not in rows:
            return None, "No field"
        index = rows.index(key)
        y = 156 + index*25
        again, check = self.snapshot(request.project, current)
        if not again or frame[:2] != again[:2] or check != binding:
            return None, "Re-arm FX"
        dx = None if request.movement is None else min(96, max(-96, round(request.movement)))
        x = frame[2].width - (27 if dx is None else 114)
        if dx is not None:
            self.visual.side *= -1
            x += self.visual.side * 8
        if dx == 0 or not self.visual.gesture(request.project, current, frame, x, y, dx):
            return None, "Turn again"
        # A reset button can remain highlighted during Qt's repaint. Retry only
        # the read, never the action, and reject a different selected node.
        after = None
        for _ in range(5):
            time.sleep(.018)
            _, after = self.snapshot(request.project, current)
            if after is None:
                continue
            if after.token != binding.token:
                return None, "Re-arm FX"
            value = after.params[index].value
            if value != binding.params[index].value:
                return value, ""
        return None, "No change" if after else "Re-arm FX"

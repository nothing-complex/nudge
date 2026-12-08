"""Track temporary OLED readouts backed by actual Resolve values."""

from dataclasses import dataclass

from element_spread import COMPANIONS
from element_value_map import ValueTarget


HOLD = 4.0
# Let Resolve consume the encoder event before starting the double-checked read.
SETTLE = 0.05
RETRY = 1.25


@dataclass
class Readout:
    target: ValueTarget
    first_move: float
    last_move: float
    values: tuple | None = None
    settled: bool = False


class Readouts:
    def __init__(self, paint):
        self.entries = {}
        self.paint = paint
        self.hold = HOLD
        # Called with (panel, fields, values) whenever a moving control reports a new value.
        self.listener = None

    def changed(self, panel, target):
        if panel == "tk":
            for row in range(1, 5):
                self.paint("tk", 0, row)
        else:
            self.paint(panel, 1 if panel == "mf" else 0, target.row)
            if panel == "kb" and len(target.fields) == 3:
                self.paint(panel, 0, 0)

    def move(self, panel, target, now):
        if target is None or self.hold <= 0:
            return
        key = panel, target.row, target.column
        entry = self.entries.get(key)
        if entry is None or entry.target != target or now >= entry.last_move + self.hold:
            self.entries[key] = Readout(target, now, now)
            if entry is not None and entry.values is not None:
                self.changed(panel, target)
        else:
            entry.last_move = now
            entry.settled = False

    def remove(self, keys):
        dirty = [(key[0], self.entries.pop(key)) for key in keys]
        for panel, entry in dirty:
            if entry.values is not None:
                self.changed(panel, entry.target)

    def clear(self, panel=None):
        self.remove([key for key in self.entries if panel is None or key[0] == panel])

    def expire(self, now):
        self.remove([key for key, entry in self.entries.items() if now >= entry.last_move + self.hold])

    def pending(self, now):
        fields = {field for entry in self.entries.values() if not entry.settled
                  and now >= entry.first_move + SETTLE and now < entry.last_move + RETRY
                  for field in entry.target.fields}
        if self.listener is not None:
            fields |= {companion for field in tuple(fields) for companion in COMPANIONS.get(field, ())}
        return sorted(fields)

    def update(self, values, capture_time):
        dirty = []
        for (panel, _, _), entry in self.entries.items():
            if (entry.settled or capture_time < entry.first_move + SETTLE
                    or not all(key in values for key in entry.target.fields)):
                continue
            result = tuple(values[key] for key in entry.target.fields)
            entry.settled = capture_time >= entry.last_move + SETTLE
            if result != entry.values:
                entry.values = result
                dirty.append((panel, entry.target))
        for panel, target in dirty:
            self.changed(panel, target)
            if self.listener is not None:
                keys = set(target.fields) | {c for field in target.fields for c in COMPANIONS.get(field, ())}
                self.listener(panel, target.fields, {key: values[key] for key in keys if key in values})

    def visible(self, panel, row):
        return [(entry.target, entry.values) for (name, base_row, _), entry in self.entries.items()
                if name == panel and row == base_row and entry.values is not None]

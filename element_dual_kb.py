"""Windows dual-Kb preview. One Resolve Kb, two separate HID sessions."""
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
from queue import Empty
from threading import Lock

from element_display import ElementPanel, claim_panel_display
from element_hid import ELEMENT_GEOMETRY, WindowsHid
from element_idle import LIGHT_TEXT
from element_layout import (GRADE, PRIMARY_ADJ, KNOBS, PRIMARY_B_KNOBS, PrimaryKnob,
                            KB_A, KB_B, grid, line, with_box)
from element_motion import MotionControls
from element_readout import Readouts
from element_settings import save_json
from element_workers import PanelWorkers

ROOT = Path(__file__).resolve().parent
PID = ELEMENT_GEOMETRY["kb"].pid
CONTROLS = {label: ("Primary", native) for label, native in KNOBS}
CONTROLS.update({label: ("Primary Adj", i) for i, label in enumerate(PRIMARY_B_KNOBS)})
DEFAULTS = {
    "A": ["Lift Y", "Gamma Y", "Gain Y", "Temperature", "Tint", "Color Boost",
          "Shadows", "Midtone Detail", "Highlights", "Contrast", "Pivot", "Saturation"],
    "B": ["Contrast", "Pivot", "Saturation", "Hue", "Luma Mix", "Offset",
          "Lift Y", "Gamma Y", "Gain Y", "R Offset", "G Offset", "B Offset"],
}
LABELS = {"Temperature": "Temp", "Midtone Detail": "Mid Detail"}
MAX_AGE = 0.35


def preview_settings(original):
    # Copy once. Keep the two profiles and logs physically separate.
    profile = ROOT / "preview-settings"
    profile.mkdir(exist_ok=True)
    for name in ("screens.json", "ofx-layouts.json"):
        src, dst = original.with_name(name), profile / name
        if src.is_file() and not dst.exists():
            with dst.open("xb") as out:
                out.write(src.read_bytes())
    return profile / "screens.json"


def load_banks(path):
    try:
        banks = json.loads(path.read_text(encoding="utf-8-sig"))
        if (isinstance(banks, dict) and set(banks) == {"A", "B"}
                and all(isinstance(row, list) and len(row) == 12
                        and all(isinstance(k, str) and (k in CONTROLS or not k) for k in row)
                        for row in banks.values())):
            return banks
    except (ValueError, RecursionError):
        pass
    raise ValueError("Check Kb2.json. Each bank needs 12 control names from the preview guide.")


def identity(path):
    return sha256(path.casefold().encode("utf-8")).hexdigest()


class KbPair:
    """Bind each USB path once. A missing primary must never promote the spare."""
    def __init__(self, path, log=None):
        self.path = path
        self.log = log
        self.lock = Lock()
        self.slots = []
        if path.exists():
            try:
                slots = json.loads(path.read_text(encoding="utf-8"))
                if (not isinstance(slots, list) or not 1 <= len(slots) <= 2
                        or not all(isinstance(v, str) and len(v) == 64 for v in slots)
                        or len(set(slots)) != len(slots)):
                    raise ValueError()
                self.slots = slots
            except (ValueError, RecursionError) as exc:
                raise ValueError("Rename kb-pair.json to pair your Kbs again.") from exc

    def choose(self, slot, devices):
        paths = {identity(path): path for pid, path, _ in devices if pid == PID}
        if len(paths) > 2:
            raise OSError("Preview supports at most two Kbs")
        with self.lock:
            slots = self.slots.copy()
            known = [key for key in slots if key in paths]
            unknown = sorted(key for key in paths if key not in slots)
            # With one remembered unit, do not claim a new path until both are present.
            if not slots or slots[0] in paths:
                for key in unknown:
                    if len(slots) < 2:
                        slots.append(key)
            elif not known and len(unknown) == 2:
                # Neither remembered path is here, e.g. both Kbs moved to new ports. Pair again.
                slots = unknown
                self.note("Neither paired Kb was found on its old USB port, so both were paired again. "
                          "If the roles are backwards, run Configure Kb 2.cmd and choose Swap panel roles")
            if len(self.slots) == 2 and len(known) == 1 and len(unknown) == 1:
                # Windows gives a Kb a new path on another USB port. Only two Kbs can be present,
                # so the unknown one takes the missing slot. A present Kb never changes role.
                missing = next(i for i, key in enumerate(slots) if key not in paths)
                slots[missing] = unknown[0]
                self.note(f"Kb {missing+1} was found on a new USB port and paired again")
            if slots != self.slots:
                save_json(self.path, slots)
                self.slots = slots
            if slot >= len(slots) or slots[slot] not in paths:
                if len(paths) < 2:
                    raise OSError(f"Waiting for Kb {slot+1}. Windows lists {len(paths)} Element-Kb. "
                                  "Check the cable, USB port or hub power of the Kb with a blank screen")
                raise OSError(f"Waiting for paired Kb {slot+1}")
            return paths[slots[slot]]

    def note(self, text):
        if self.log:
            self.log(text)

    def open(self, slot, panel_name):
        if panel_name != "kb":
            return ElementPanel(panel_name, auto_ripple=True)
        hid = WindowsHid()
        path = self.choose(slot, hid.devices())
        # Keep the hardware codec's real name for report sizes, OLED rows and resets.
        return ElementPanel("kb", hid=hid, path=path, display_claimed=True)


def open_pair(resources, log):
    banks = load_banks(ROOT / "Kb2.json")
    pair = KbPair(ROOT / "kb-pair.json", log)
    # Own the normal Kb mutex for the lifetime of BOTH workers, even during replug.
    resources.callback(claim_panel_display("kb"))
    workers = resources.enter_context(PanelWorkers(open_panel=lambda name: pair.open(0, name), log=log))
    second = resources.enter_context(PanelWorkers(("kb",), open_panel=lambda name: pair.open(1, name),
                                      log=lambda text: log("Kb 2: " + text)))
    workers.spare = Companion(second, banks)
    return workers


class Companion:
    def __init__(self, second, banks):
        self.second = second
        self.banks = banks
        self.bank = "A"
        self.last = {}
        self.notice_until = 0
        self.buttons = 0
        self.session = None
        self.context = None
        self.epoch = 0
        self.since = 0
        self.motion = MotionControls("resolve")
        self.readouts = Readouts(lambda *_: None)
        self.waiting()

    def marker(self):
        """What Settings shows for Kb 2 beside the normal panel chips."""
        return frozenset({"kb2" if self.second.sessions().get("kb") is not None else "kb2-off"})

    def draw(self, title, labels=None, theatre=False):
        rows = [line(title), *(grid(labels) if labels else [line("")]*4)]
        for row, data in enumerate(rows):
            if labels:
                for target, values in self.readouts.visible("kb", row):
                    data = with_box(data, target.column, "RGB" if len(values) == 3 else format(values[0], "f"))
            if theatre:
                data = data.translate(LIGHT_TEXT)
            if self.last.get(row) != data:
                self.second.display("kb", 0, row, data, priority=row == 0)
                self.last[row] = data

    def waiting(self):
        self.second.drain()
        self.readouts.clear()
        self.context = None
        self.buttons = 0
        self.draw("Kb 2  |  Waiting for Resolve")

    def invalidate(self, layout, now):
        self.epoch += 1
        self.since = now
        self.motion.clear()
        self.readouts.clear()
        hop = layout.offset_hop
        if hop:
            hop.pending = deque(((t, c) for t, c in hop.pending
                                 if not isinstance(c, PrimaryKnob) or c.spare is None), maxlen=128)

    def valid(self, change, now):
        return (change.spare == self.epoch and self.session is not None
                and self.second.sessions().get("kb") == self.session
                and 0 <= now - change.captured <= MAX_AGE)

    def route(self, layout, index, movement, now, at):
        label = self.banks[self.bank][index]
        if not label:
            return
        bank, native = CONTROLS[label]
        if movement is not None:
            movement = self.motion.move("kb", index, movement, now, "knobs")
            if self.buttons & (1 << KB_A):
                movement *= layout.preferences.resolve_fine
            if not movement:
                return
        change = PrimaryKnob(bank, index, native, movement, self.epoch, at)
        if layout.offset_hop is None and layout.confirmed_grading_tool() == (GRADE if bank == "Primary" else PRIMARY_ADJ):
            layout.send_primary_knob(change, now)
        elif layout.offset_hop is not None or layout.primary_menu_ready(layout.native_text("kb", 0)):
            layout.primary_knob_input(now, change)
        else:
            self.notice_until = now + 1

    def tick(self, layout, screens, now, blocked=False):
        sessions = self.second.sessions()
        session = sessions.get("kb")
        if self.session != session:
            self.buttons = 0
            self.session = session
            self.last.clear()
        ready = (session is not None and layout.active and layout.page == "color"
                 and not layout.stock and not blocked and {"kb", "bt"} <= layout.connected
                 and not layout.is_transitioning(now))
        primary = layout.confirmed_grading_tool(
            layout.offset_hop.rows if layout.offset_hop else None) if ready else None
        enabled = primary in (GRADE, PRIMARY_ADJ)
        context = (id(layout), session, enabled, layout.feedback_epoch)
        if context != self.context:
            self.context = context
            self.invalidate(layout, now)
            self.notice_until = 0
        if session is None:
            # Remove live values from the reconnect replay while the spare is gone.
            self.draw("Kb 2  |  Connecting")
            return
        self.motion.apply_preferences(layout.preferences)
        self.readouts.hold = layout.readouts.hold
        self.readouts.expire(now)
        for _ in range(self.second.input.maxsize):
            try:
                at, name, report = self.second.input.get_nowait()
            except Empty:
                break
            if not self.second.report_is_current(at, name, sessions):
                continue
            old, self.buttons = self.buttons, report["buttons"]
            # The reader can enqueue a sample a fraction after the focus tick.
            if at > now:
                at = now
            if not enabled or at < self.since or now-at > MAX_AGE:
                continue
            if self.buttons != old or any(report["deltas"]):
                screens.report("kb2", report, now, True)
            down = self.buttons & ~old
            if down & (1 << KB_B):
                self.bank = "B" if self.bank == "A" else "A"
                self.invalidate(layout, now)
                continue
            for index, delta in enumerate(report["deltas"]):
                if down & (1 << index):
                    self.route(layout, index, None, now, at)
                elif delta and not self.buttons & (1 << index):
                    self.route(layout, index, delta, now, at)
        if screens.mode in ("idle", "standby"):
            self.draw("")
        elif not enabled:
            title = ("Paused" if blocked or not layout.active else "Color only" if layout.page != "color"
                     else "Connect Kb 1 + Bt" if not {"kb", "bt"} <= layout.connected else "Select Primary")
            self.draw("Kb 2  |  " + title)
        else:
            title = f"Kb 2 {self.bank}   {'FINE' if self.buttons & (1<<KB_A) else 'A Fine'}     B Switch"
            if now < self.notice_until:
                title = "Kb 2  |  Check Primary page"
            self.draw(title, [LABELS.get(k,k) for k in self.banks[self.bank]], screens.theatre_mode)


"""Keep HID work and reconnect attempts off Resolve's socket loop."""

from dataclasses import dataclass, field
from functools import partial
from queue import Empty, Full, Queue
from threading import Condition, Event, Thread
import time

from element_display import ElementPanel, is_grid_row
from element_hid import ELEMENT_GEOMETRY


@dataclass
class ModuleSession:
    panel: ElementPanel
    started_at: float = field(default_factory=time.monotonic)
    stop: Event = field(default_factory=Event)


class PanelWorkers:
    def __init__(self, panel_names=tuple(ELEMENT_GEOMETRY), *,
                 open_panel=partial(ElementPanel, auto_ripple=True), retry_interval=1.0, log=None):
        self.panel_names = tuple(panel_names)
        self.open_panel = open_panel
        self.retry_interval = retry_interval
        self.log = log
        self.input = Queue(maxsize=256)
        self.stop = Event()
        self.condition = Condition()
        self.connected = {}
        self.latest = {name: {} for name in self.panel_names}
        self.pending = {name: {} for name in self.panel_names}
        self.threads = []

    def __enter__(self):
        try:
            for name in self.panel_names:
                worker = Thread(target=self.run, args=(name,), daemon=True)
                worker.start()
                self.threads.append(worker)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *exc):
        self.stop.set()
        with self.condition:
            self.condition.notify_all()
        for worker in self.threads:
            worker.join()

    def sessions(self):
        with self.condition:
            return {name: session.started_at for name, session in self.connected.items()}

    def devices(self):
        with self.condition:
            return frozenset(getattr(session.panel, "device", name) for name, session in self.connected.items())

    def report_is_current(self, timestamp, name, sessions):
        with self.condition:
            session = self.connected.get(name)
            return (session is not None and session.started_at == sessions.get(name)
                    and timestamp >= session.started_at)

    def run(self, name):
        last_open_error = None
        while not self.stop.is_set():
            try:
                with self.open_panel(name) as panel:
                    if self.stop.is_set():
                        return
                    last_open_error = None
                    self.run_open_panel(panel)
            except OSError as error:
                message = str(error)
                if self.log and message != last_open_error:
                    self.log(f"Waiting for Element-{name.capitalize()}: {message}")
                last_open_error = message
            self.stop.wait(self.retry_interval)

    def run_open_panel(self, panel):
        name = panel.name
        session = ModuleSession(panel)
        writer = Thread(target=self.write, args=(session,), daemon=True)
        with self.condition:
            # Custom characters go first so the rows that use them draw correctly.
            replay = sorted(self.latest[name].items(), key=lambda item: not isinstance(item[0][1], tuple))
            self.pending[name].update({key: (value, isinstance(key[1], tuple), False) for key, value in replay})
            self.connected[name] = session
        if self.log:
            label = "Tangent Ripple" if getattr(panel, "device", name) == "ripple" else f"Element-{name.capitalize()}"
            self.log(f"{label} connected")
        try:
            writer.start()
            self.read(session)
        except (OSError, ValueError, Full) as error:
            self.disconnect(session, error)
        finally:
            self.disconnect(session)
            if writer.ident is not None:
                writer.join()

    def disconnect(self, session, error=None):
        name = session.panel.name
        with self.condition:
            if session.stop.is_set():
                return
            session.stop.set()
            self.connected.pop(name, None)
            self.pending[name].clear()
            self.condition.notify_all()
        if error is not None and self.log:
            self.log(f"Element-{name.capitalize()} disconnected: {str(error) or 'input queue filled'}")

    def read(self, session):
        panel = session.panel
        blocked_buttons = None
        while not self.stop.is_set() and not session.stop.is_set():
            report = panel.read_input(timeout=0.05)
            if report is None:
                continue
            if blocked_buttons is None:
                # The first sample after opening has no earlier button state.
                # Held controls must be released before they can send a press.
                blocked_buttons = report["buttons"]
                continue
            blocked_buttons &= report["buttons"]
            report = {**report, "buttons": report["buttons"] & ~blocked_buttons}
            self.input.put_nowait((time.monotonic(), panel.name, report))

    def write(self, session):
        panel = session.panel
        pending = self.pending[panel.name]
        urgent_streak = 0
        try:
            while True:
                with self.condition:
                    self.condition.wait_for(lambda: pending or session.stop.is_set() or self.stop.is_set())
                    if session.stop.is_set() or self.stop.is_set():
                        return
                    # Keep the row queued during the cooldown so fresher content can replace it.
                    delay = getattr(panel, "next_write", 0.0) - time.monotonic()
                    if delay > 0:
                        self.condition.wait(delay)
                        continue
                    # Let one normal label through after two urgent writes.
                    oldest_normal = next((key for key, (_, urgent, _) in pending.items() if not urgent), None)
                    oldest_urgent = next((key for key, (_, urgent, _) in pending.items() if urgent), None)
                    key = (oldest_normal if urgent_streak >= 2 else oldest_urgent) or next(iter(pending))
                    payload, urgent, partial = pending.pop(key)
                    urgent_streak = min(2, urgent_streak + 1) if urgent else 0
                    display, row = key
                if is_grid_row(row) and row[0] == "cell":
                    if hasattr(panel, "write_cell"):
                        panel.write_cell(row[1], payload)
                elif is_grid_row(row):
                    if hasattr(panel, "write_ruler"):
                        text, wide = payload
                        panel.write_ruler(row[1], text, wide=wide)
                elif isinstance(row, tuple):
                    # Panels without custom character support keep their built-in font.
                    if hasattr(panel, "define_glyph"):
                        panel.define_glyph(display, row[1], payload)
                elif partial:
                    panel.write_row(display, row, payload, partial=True)
                else:
                    panel.write_row(display, row, payload)
        except (OSError, ValueError) as error:
            self.disconnect(session, error)

    def display(self, name, display, row, payload, *, priority=False, partial=False):
        with self.condition:
            key = display, row
            self.forget_other_mode(name, row)
            self.latest[name][key] = payload
            if name in self.connected:
                self.pending[name][key] = payload, priority, partial
                self.condition.notify_all()

    def forget_other_mode(self, name, row):
        """A panel shows either text rows or grid cells, so a reconnect replays only the newest mode."""
        if isinstance(row, tuple) and not is_grid_row(row):
            return
        other = (lambda key: not isinstance(key[1], tuple)) if is_grid_row(row) else (lambda key: is_grid_row(key[1]))
        for table in (self.latest[name], self.pending[name]):
            for key in [key for key in table if other(key)]:
                del table[key]

    def glyph(self, name, display, slot, rows):
        """Queue a custom character ahead of the rows that show it. Reconnects upload it again."""
        with self.condition:
            key = display, ("glyph", slot)
            rows = tuple(rows)
            self.latest[name][key] = rows
            if name in self.connected:
                self.pending[name][key] = rows, True, False
                self.condition.notify_all()

    def drain(self, screens=None, *, lifetime=2.0, input_filter=None):
        sessions = self.sessions() if screens is not None else None
        if screens is not None:
            for name in screens.buttons.keys() - sessions.keys():
                screens.buttons.pop(name, None)
        for _ in range(self.input.maxsize):
            try:
                timestamp, name, report = self.input.get_nowait()
            except Empty:
                break
            if screens is not None and self.report_is_current(timestamp, name, sessions):
                now = time.monotonic()
                if input_filter is not None:
                    report = input_filter(name, report, sessions[name], now - timestamp)
                    if report is None:
                        return
                screens.report(name, report, now, now - timestamp <= lifetime)

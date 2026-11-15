"""Move a single square across the Element OLEDs."""

from tangent_native import PANELS


# Follow the physical placement from left to right, including both Mf screens.
DISPLAY_ROUTE = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))
FRAME_INTERVAL = 0.1
STARTUP_FRAME_INTERVAL = FRAME_INTERVAL
IDLE_SECONDS = 120.0
SQUARE_STRIDE = 4
SQUARE = b"\xa0"  # A single inverse space lights one display cell.
GAP_FRAMES = 3
WIDE_GAPS = {(("mf", 1), ("tk", 0)), (("tk", 0), ("kb", 0))}


def travel_path(surfaces):
    path = []
    previous = None
    for surface in surfaces:
        if (previous, surface) in WIDE_GAPS:
            path.extend([None] * GAP_FRAMES)
        name, display = surface
        panel = PANELS[name]
        path.extend((name, display, panel.rows // 2, column)
                    for column in range(1, panel.columns, SQUARE_STRIDE))
        previous = surface
    return path


STARTUP_SECONDS = len(travel_path(DISPLAY_ROUTE)) * STARTUP_FRAME_INTERVAL


def idle_frame(phase: int, surfaces=DISPLAY_ROUTE, startup=False) -> dict[tuple[str, int, int], bytes]:
    """Leave all screens dark while the square crosses a wide gap."""
    path = travel_path(surfaces)
    if not path:
        return {}

    last_step = len(path) - 1
    if startup:
        step = min(phase, last_step)
    else:
        step = phase % max(1, 2 * last_step)
        step = min(step, 2 * last_step - step)

    frame = {(name, display, row): b" " * PANELS[name].columns
             for name, display in surfaces for row in range(PANELS[name].rows)}
    if (cell := path[step]) is not None:
        name, display, row, column = cell
        frame[name, display, row] = (b" " * column + SQUARE).ljust(PANELS[name].columns)
    return frame


class PanelScreens:
    """Keep live OLED rows current underneath the animation."""

    def __init__(self, emit, panels, enabled=True, trace=None):
        self.emit = emit
        self.enabled = enabled
        self.trace = trace
        self.surfaces = tuple((name, display) for name, display in DISPLAY_ROUTE if name in panels)
        self.waiting_rows = {
            (name, display, row): (b"Waiting for Resolve" if (display, row) == (0, 0) else b"")
            .ljust(PANELS[name].columns, b" ")
            for name, display in self.surfaces for row in range(PANELS[name].rows)
        }
        self.base_rows = self.waiting_rows.copy()
        self.shown_rows = {}
        self.buttons = {}
        self.mode = None
        self.intro_until = 0.0
        self.last_activity = 0.0
        self.started = 0.0
        self.phase = None

    def waiting(self, now, play_intro=False):
        self.base_rows = self.waiting_rows.copy()
        self.last_activity = now
        self.intro_until = now + STARTUP_SECONDS if play_intro else now
        self.advance(now)
        if self.mode is None:
            self.draw(self.base_rows)

    def connected(self, now):
        self.last_activity = now
        if now >= self.intro_until:
            self.intro_until = now + STARTUP_SECONDS

    def focused(self, now):
        self.last_activity = now

    def set_enabled(self, enabled, now):
        self.enabled = enabled
        self.intro_until = now
        self.last_activity = now
        self.advance(now)

    def report(self, name, report, now, fresh):
        if not fresh:
            return
        buttons = report["buttons"]
        previous = self.buttons.get(name, 0)
        self.buttons[name] = buttons
        if buttons != previous or any(report["deltas"]):
            self.last_activity = now
            self.intro_until = now
            self.advance(now)

    def display(self, name, display, row, payload):
        key = name, display, row
        self.base_rows[key] = payload
        if self.mode is None:
            self.write(key, payload)

    def write(self, key, payload):
        if self.shown_rows.get(key) != payload:
            self.shown_rows[key] = payload
            self.emit(*key, payload)

    def draw(self, rows):
        for key, payload in rows.items():
            self.write(key, payload)

    def advance(self, now):
        mode = None
        if self.enabled:
            if now < self.intro_until:
                mode = "startup"
            elif now - self.last_activity >= IDLE_SECONDS and not any(self.buttons.values()):
                mode = "idle"
        if mode != self.mode:
            self.mode = mode
            self.started = now
            self.phase = None
            if self.trace:
                self.trace(f"PANEL DISPLAYS {mode + ' pattern' if mode else 'normal'}")
            if mode is None:
                self.draw(self.base_rows)
        if mode is not None:
            startup = mode == "startup"
            interval = STARTUP_FRAME_INTERVAL if startup else FRAME_INTERVAL
            phase = int((now - self.started) / interval)
            if phase != self.phase:
                self.phase = phase
                self.draw(idle_frame(phase, self.surfaces, startup=startup))

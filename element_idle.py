"""Move a single square across the Element OLEDs."""

from tangent_native import PANELS


# Follow the physical placement from left to right, including both Mf screens.
DISPLAY_ROUTE = (("bt", 0), ("mf", 0), ("mf", 1), ("tk", 0), ("kb", 0))
FRAME_INTERVAL = 0.1
STARTUP_FRAME_INTERVAL = FRAME_INTERVAL
IDLE_SECONDS = 120.0
STANDBY_SECONDS = 15 * 60
SQUARE_STRIDE = 4
SQUARE = b"\xa0"  # A single inverse space lights one display cell.
GAP_FRAMES = 3
WIDE_GAPS = {(("mf", 1), ("tk", 0)), (("tk", 0), ("kb", 0))}


def travel_path(surfaces, gap_frames=GAP_FRAMES):
    path = []
    previous = None
    for surface in surfaces:
        if (previous, surface) in WIDE_GAPS:
            path.extend([None] * gap_frames)
        name, display = surface
        panel = PANELS[name]
        path.extend((name, display, panel.rows // 2, column)
                    for column in range(1, panel.columns, SQUARE_STRIDE))
        previous = surface
    return path


STARTUP_SECONDS = len(travel_path(DISPLAY_ROUTE)) * STARTUP_FRAME_INTERVAL


def idle_frame(phase: int, surfaces=DISPLAY_ROUTE, startup=False, gap_frames=GAP_FRAMES) -> dict[tuple[str, int, int], bytes]:
    """Leave all screens dark while the square crosses a wide gap."""
    path = travel_path(surfaces, gap_frames)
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

    def __init__(self, emit, panels, enabled=True, trace=None, *, prioritize_live=False):
        self.emit = emit
        self.enabled = enabled
        self.trace = trace
        self.prioritize_live = prioritize_live
        self.surfaces = tuple((name, display) for name, display in DISPLAY_ROUTE if name in panels)
        self.waiting_rows = {
            (name, display, row): (b"Waiting for Resolve" if (display, row) == (0, 0) else b"")
            .ljust(PANELS[name].columns, b" ")
            for name, display in self.surfaces for row in range(PANELS[name].rows)
        }
        self.blank_rows = {key: b" " * len(row) for key, row in self.waiting_rows.items()}
        self.base_rows = self.waiting_rows.copy()
        self.shown_rows = {}
        self.buttons = {}
        self.mode = None
        self.intro_until = 0.0
        self.last_activity = 0.0
        self.started = 0.0
        self.phase = None
        self.display_override = None
        self.startup_animation = True
        self.idle_seconds = IDLE_SECONDS
        self.standby_seconds = STANDBY_SECONDS
        self.animation_speed = 1.0
        self.gap_frames = GAP_FRAMES

    def introduction_length(self):
        return len(travel_path(DISPLAY_ROUTE, self.gap_frames)) * STARTUP_FRAME_INTERVAL / self.animation_speed

    def apply_preferences(self, preferences, now):
        self.startup_animation = preferences.startup_animation
        self.idle_seconds = preferences.idle_minutes * 60
        self.standby_seconds = max(self.idle_seconds, preferences.standby_minutes * 60) if preferences.standby_minutes else float("inf")
        if (self.animation_speed, self.gap_frames) != (preferences.animation_speed, preferences.animation_gap):
            self.animation_speed, self.gap_frames = preferences.animation_speed, preferences.animation_gap
            self.started, self.phase = now, None
        if not self.startup_animation:
            self.intro_until = now

    def waiting(self, now, play_intro=False):
        self.base_rows = self.waiting_rows.copy()
        self.last_activity = now
        self.intro_until = now + self.introduction_length() if play_intro and self.startup_animation else now
        self.advance(now)
        if self.mode is None and self.display_override is None:
            self.draw(self.base_rows)

    def connected(self, now):
        self.last_activity = now
        if self.startup_animation and now >= self.intro_until:
            self.intro_until = now + self.introduction_length()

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
        self.publish(name, display, row, payload, priority=False)

    def urgent(self, name, display, row, payload):
        self.publish(name, display, row, payload, priority=True)

    def publish(self, name, display, row, payload, *, priority):
        key = name, display, row
        self.base_rows[key] = payload
        if self.mode is None and self.display_override is None:
            self.write(key, payload, priority=priority)

    def write(self, key, payload, *, priority=False):
        if self.shown_rows.get(key) != payload:
            self.shown_rows[key] = payload
            if priority and self.prioritize_live:
                self.emit(*key, payload, priority=True)
            else:
                self.emit(*key, payload)

    def draw(self, rows):
        for key, payload in rows.items():
            self.write(key, payload)

    def override(self, rows, now):
        if rows is None:
            if self.display_override is not None:
                self.display_override = None
                self.focused(now)
                self.draw(self.base_rows)
            return
        self.display_override = rows
        for key, blank in self.blank_rows.items():
            self.write(key, rows.get(key, blank))

    def advance(self, now):
        if self.display_override is not None:
            return
        mode = None
        inactivity = now - self.last_activity
        if self.enabled:
            if now < self.intro_until:
                mode = "startup"
            elif inactivity >= self.idle_seconds and not any(self.buttons.values()):
                mode = "standby" if inactivity >= self.standby_seconds else "idle"
        if mode != self.mode:
            self.mode = mode
            self.started = now
            self.phase = None
            if self.trace:
                self.trace(f"PANEL DISPLAYS {mode or 'normal'}")
            if mode is None:
                self.draw(self.base_rows)
            elif mode == "standby":
                self.draw(self.blank_rows)
        if mode in ("startup", "idle"):
            startup = mode == "startup"
            interval = (STARTUP_FRAME_INTERVAL if startup else FRAME_INTERVAL) / self.animation_speed
            phase = int((now - self.started) / interval)
            if phase != self.phase:
                self.phase = phase
                self.draw(idle_frame(phase, self.surfaces, startup=startup, gap_frames=self.gap_frames))

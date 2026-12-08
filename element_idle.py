"""Keep live Element OLED labels current beneath idle and startup animation."""

from math import ceil

from element_patterns import (
    CODE_SETTLE_SECONDS, DEFAULT_PATTERN, DISPLAY_ROUTE, GAP_FRAMES, MIN_FRAME_SECONDS,
    SCREENSAVER_PATTERNS,
)
from element_glyphs import GLYPH_SETS
from element_settings import APP_NAME, APP_VERSION
from tangent_native import PANELS


IDLE_SECONDS = 120.0
STANDBY_SECONDS = 15 * 60
VERSION_HOLD_SECONDS = 0.9
VERSION_FALL_STEP = 0.32
VERSION_CARD_SECONDS = VERSION_HOLD_SECONDS + 5 * VERSION_FALL_STEP
VERSION_LABEL = f"{APP_NAME} {APP_VERSION}".encode("ascii")


class PanelScreens:
    """Keep live OLED rows current underneath the animation."""

    def __init__(self, emit, panels, enabled=True, trace=None, *, prioritize_live=False, animate=None,
                 define_glyph=None):
        self.emit = emit
        self.define_glyph = define_glyph
        self.loaded_glyphs = None
        self.animate = animate or emit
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
        self.pattern = DEFAULT_PATTERN
        self.animation_frames = ()
        self.rain_cycle = 0

    def reset_animation(self, now):
        self.started, self.phase = now, None
        self.animation_frames = ()
        self.rain_cycle = 0

    def animation_interval(self):
        return max(MIN_FRAME_SECONDS, SCREENSAVER_PATTERNS[self.pattern].interval / self.animation_speed)

    def make_animation(self, startup, background=None):
        frames = SCREENSAVER_PATTERNS[self.pattern].frames
        if self.pattern == "travelling_square":
            return tuple(frames(self.surfaces, gap_frames=self.gap_frames, startup=startup))
        if self.pattern == "code_rain":
            settle_frames = ceil(CODE_SETTLE_SECONDS / self.animation_interval()) if background is None else 0
            return tuple(frames(self.surfaces, background=background, settle_frames=settle_frames,
                                seed=31 + self.rain_cycle))
        return tuple(frames(self.surfaces, gap_frames=self.gap_frames))

    def start_intro(self, now):
        self.reset_animation(now + VERSION_CARD_SECONDS)
        self.animation_frames = self.make_animation(startup=True)
        self.intro_until = self.started + len(self.animation_frames) * self.animation_interval() + VERSION_CARD_SECONDS

    def apply_preferences(self, preferences, now):
        self.startup_animation = preferences.startup_animation
        self.idle_seconds = preferences.idle_minutes * 60
        self.standby_seconds = max(self.idle_seconds, preferences.standby_minutes * 60) if preferences.standby_minutes else float("inf")
        choices = preferences.screensaver_pattern, preferences.animation_speed, preferences.animation_gap
        if (self.pattern, self.animation_speed, self.gap_frames) != choices:
            self.pattern, self.animation_speed, self.gap_frames = choices
            if self.startup_animation and self.enabled and now < self.intro_until:
                self.start_intro(now)
            else:
                self.reset_animation(now)
        if not self.startup_animation:
            self.intro_until = now

    def waiting(self, now, play_intro=False):
        self.base_rows = self.waiting_rows.copy()
        self.last_activity = now
        self.intro_until = now
        if play_intro and self.enabled and self.startup_animation:
            self.start_intro(now)
        self.advance(now)
        if self.mode is None and self.display_override is None:
            self.draw(self.base_rows)

    def connected(self, now):
        self.last_activity = now
        if self.startup_animation and self.enabled and now >= self.intro_until:
            self.start_intro(now)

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

    def write(self, key, payload, *, priority=False, partial=False):
        if self.shown_rows.get(key) != payload:
            self.shown_rows[key] = payload
            if priority and self.prioritize_live:
                self.emit(*key, payload, priority=True)
            elif partial:
                self.animate(*key, payload)
            else:
                self.emit(*key, payload)

    def draw(self, rows, *, partial=False):
        for key, payload in rows.items():
            self.write(key, payload, partial=partial)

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
            if mode == "idle":
                self.reset_animation(now + VERSION_CARD_SECONDS)
            elif mode != "startup":
                self.reset_animation(now)
            if self.trace:
                self.trace(f"PANEL DISPLAYS {mode or 'normal'}")
            if mode is None:
                self.draw(self.base_rows)
            elif mode == "standby":
                self.draw(self.blank_rows)
        if mode not in ("startup", "idle") or not self.surfaces:
            return
        closing = (self.intro_until if mode == "startup" else self.last_activity + self.standby_seconds)
        closing -= VERSION_CARD_SECONDS
        if now >= closing:
            self.draw_version(now - closing)
        elif now < self.started:
            self.draw_version(now - (self.started - VERSION_CARD_SECONDS))
        else:
            self.draw_animation(now, startup=mode == "startup")

    def load_glyphs(self, name):
        """Upload a pattern's custom characters once, before the first frame that uses them."""
        if name is None or self.define_glyph is None or name == self.loaded_glyphs:
            return
        for panel, display in self.surfaces:
            for slot, rows in enumerate(GLYPH_SETS[name]):
                self.define_glyph(panel, display, slot, rows)
        self.loaded_glyphs = name

    def draw_version(self, elapsed):
        falling = elapsed >= VERSION_HOLD_SECONDS
        row = int((elapsed - VERSION_HOLD_SECONDS) / VERSION_FALL_STEP) if falling else 0
        rows = self.blank_rows.copy()
        for panel, display in self.surfaces:
            key = panel, display, row
            if key in rows:
                width = len(rows[key])
                column = (width - len(VERSION_LABEL)) // 2 + int(falling)
                rows[key] = (b" " * column + VERSION_LABEL).ljust(width)
        self.draw(rows)

    def draw_animation(self, now, *, startup):
        if not self.animation_frames:
            self.animation_frames = self.make_animation(startup)
        interval = self.animation_interval()
        step = int((now - self.started) / interval)
        if self.pattern == "code_rain":
            next_step = 0 if self.phase is None else self.phase + 1
            if step > next_step:
                # Skipping beats would replace multiple rows of steady text.
                step = next_step
                self.started = now - step * interval
        if self.pattern == "code_rain" and not startup and step >= len(self.animation_frames):
            # Keep the text already on screen when the next set of drops begins.
            self.rain_cycle += 1
            self.animation_frames = self.make_animation(False, self.animation_frames[-1])
            self.started, self.phase = now, None
            step = 0
        phase = min(step, len(self.animation_frames) - 1) if startup else step % len(self.animation_frames)
        if phase != self.phase:
            self.phase = phase
            pattern = SCREENSAVER_PATTERNS[self.pattern]
            self.load_glyphs(pattern.glyphs)
            self.draw(self.blank_rows | self.animation_frames[phase], partial=pattern.partial_rows)

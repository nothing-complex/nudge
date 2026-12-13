"""Keep live Element OLED labels current beneath idle and startup animation."""

import logging
from math import ceil
from time import localtime

from element_patterns import (
    CODE_SETTLE_SECONDS, DEFAULT_PATTERN, DISPLAY_ROUTE, GAP_FRAMES, MIN_FRAME_SECONDS,
    SCREENSAVER_PATTERNS, desk_route, is_grid_row,
)
from element_glyphs import CUSTOM_GLYPHS_WORK, GLYPH_SETS
from element_brand import (BRAND_SECONDS, FRAME_SECONDS as BRAND_FRAME_SECONDS, HOLD_FRAMES, PREVIEW_SECONDS,
                           REVEAL_FRAMES, BrandOptions, brand_frames, corner_label)
from element_logo import FRAME_SECONDS as LOGO_FRAME_SECONDS, LOGO_SECONDS, logo_frames
from element_settings import APP_NAME, APP_VERSION, CLASSIC_PATTERN
from element_spread import neighbours
from element_spread_grid import GridPicture
from tangent_native import PANELS


IDLE_SECONDS = 120.0
STANDBY_SECONDS = 15 * 60
VERSION_LABEL = f"{APP_NAME} {APP_VERSION}".encode("ascii")
SIGNATURE = f"{APP_NAME.upper()} {APP_VERSION}".encode("ascii")
# On the screensavers your name opens the screensaver and comes back this often.
BRAND_REPEAT_SECONDS = 60.0
# Borrowed screens hand back from the outside in, one step at a time.
HANDBACK_STEP = 0.12


# Only printable inverse text. Custom glyph slots and live meter graphics have their own encoding.
LIGHT_TEXT = bytes.maketrans(bytes(range(0xa0, 0xff)), bytes(range(0x20, 0x7f)))


class PanelScreens:
    """Keep live OLED rows current underneath the animation."""

    def __init__(self, emit, panels, enabled=True, trace=None, *, prioritize_live=False, animate=None,
                 define_glyph=None):
        self.emit = emit
        self.define_glyph = define_glyph
        self.surface_glyphs = {}
        self.spread_enabled = True
        self.theatre_mode = False
        self.borrowed = {}
        self.spread_source = None
        self.spread_until = 0.0
        self.handback = {}
        self.animate = animate or emit
        self.enabled = enabled
        self.trace = trace
        self.prioritize_live = prioritize_live
        self.panels = tuple(panels)
        self.surfaces = tuple((name, display) for name, display in DISPLAY_ROUTE if name in panels)
        self.waiting_rows = {
            (name, display, row): (b"Waiting for Resolve" if (display, row) == (0, 0) else b"")
            .ljust(PANELS[name].columns, b" ")
            for name, display in self.surfaces for row in range(PANELS[name].rows)
        }
        self.blank_rows = {key: b" " * len(row) for key, row in self.waiting_rows.items()}
        self.base_rows = self.waiting_rows.copy()
        self.shown_rows = {}
        self.grid_panels = set()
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
        self.wall_clock = localtime
        self.classic = False
        self.logo_from = None
        self.logo_frames = ()
        self.brand = BrandOptions()
        self.brand_from = None
        self.brand_cache = {}
        self.preview = None
        self.preview_surfaces = None
        self.preview_from = 0.0
        self.preview_until = 0.0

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

    def intro_seconds(self):
        if self.classic:
            return 0.0
        if not self.brand.at_startup:
            return LOGO_SECONDS
        return BRAND_SECONDS + (LOGO_SECONDS if self.brand.startup == "after" else 0)

    def start_intro(self, now):
        self.logo_from = None if self.classic else now
        self.start_pass(now + self.intro_seconds())

    def start_pass(self, start):
        self.reset_animation(start)
        self.animation_frames = self.make_animation(startup=True)
        self.intro_until = self.started + len(self.animation_frames) * self.animation_interval()

    def apply_preferences(self, preferences, now):
        theatre = getattr(preferences, "theatre_mode", False)
        if theatre != self.theatre_mode:
            self.theatre_mode = theatre
            if self.display_override is not None:
                self.override(self.display_override, now)
            elif self.mode is None:
                self.draw(self.live_rows())
        self.classic = getattr(preferences, "display_style", "current") == "classic"
        surfaces = tuple(surface for surface in desk_route(getattr(preferences, "desk_order", ""))
                         if surface[0] in self.panels)
        if surfaces != self.surfaces:
            # Screensavers and nearby readouts follow the panels' order on the desk.
            self.release_all()
            self.surfaces = surfaces
            self.reset_animation(now)
        # Without custom characters the pictures use the panels' firmware cell grid instead.
        self.signature = getattr(preferences, "screensaver_signature", True)
        self.spread_enabled = getattr(preferences, "panel_focus", True) and not self.classic
        if not self.spread_enabled:
            self.release_all()
        self.startup_animation = preferences.startup_animation
        brand = BrandOptions.from_preferences(preferences)
        if brand != self.brand:
            self.brand = brand
            if self.mode == "idle" and self.brand_from is not None and not brand.on_screensavers:
                self.brand_from = None
                self.reset_animation(now)
        self.idle_seconds = preferences.idle_minutes * 60
        self.standby_seconds = max(self.idle_seconds, preferences.standby_minutes * 60) if preferences.standby_minutes else float("inf")
        pattern = preferences.screensaver_pattern
        if (self.classic or not CUSTOM_GLYPHS_WORK) and SCREENSAVER_PATTERNS[pattern].glyphs is not None:
            pattern = CLASSIC_PATTERN
        choices = pattern, preferences.animation_speed, preferences.animation_gap
        if (self.pattern, self.animation_speed, self.gap_frames) != choices:
            self.pattern, self.animation_speed, self.gap_frames = choices
            if self.startup_animation and self.enabled and now < self.intro_until:
                # Changing the pattern must not replay the launch logo.
                self.start_pass(max(now, self.started))
            else:
                self.reset_animation(now)
        if not self.startup_animation:
            self.intro_until = now

    def live_rows(self):
        """The default labels, with any screens a moving control has borrowed drawn over them."""
        rows = self.base_rows.copy()
        for (name, display), lines in self.borrowed.items():
            if isinstance(lines, GridPicture):
                continue
            for row, payload in enumerate(lines):
                rows[name, display, row] = payload
        return rows

    def load_surface_glyphs(self, surface, glyphs):
        if self.define_glyph is None:
            return
        loaded = self.surface_glyphs.get(surface, ())
        for slot, rows in enumerate(glyphs):
            if slot >= len(loaded) or loaded[slot] != rows:
                self.define_glyph(*surface, slot, rows)
        self.surface_glyphs[surface] = tuple(glyphs) + tuple(loaded[len(glyphs):])

    def show_spread(self, source, pictures, now, hold):
        """Borrow the screens beside a moving control until hold seconds after its last change.

        pictures maps a screen to (lines, glyphs), or to a GridPicture that takes over the
        whole panel (both Mf screens) in the firmware's cell grid.
        """
        if (not self.spread_enabled or hold <= 0 or self.mode is not None
                or self.display_override is not None):
            return
        grid_panels = {surface[0] for surface, picture in pictures.items() if isinstance(picture, GridPicture)}
        for surface in [surface for surface in self.borrowed
                        if surface not in pictures and surface[0] not in grid_panels]:
            self.release(surface)
        for surface, picture in pictures.items():
            if surface not in self.surfaces or surface[0] == source:
                continue
            name = surface[0]
            if isinstance(picture, GridPicture):
                for screen in self.surfaces:
                    if screen[0] == name:
                        self.borrowed[screen] = picture
                for (display, row), payload in picture.rows_for(name).items():
                    if (name, display) in self.surfaces:
                        self.write((name, display, row), payload, priority=True)
                continue
            lines, glyphs = picture
            self.load_surface_glyphs(surface, glyphs)
            self.borrowed[surface] = tuple(lines)
            for row, payload in enumerate(lines):
                self.write((*surface, row), payload, priority=True)
        self.spread_source = source
        self.spread_until = now + hold
        self.handback.clear()

    def release(self, surface):
        picture = self.borrowed.pop(surface, None)
        if picture is None:
            return
        self.handback.pop(surface, None)
        # A grid takes the whole panel, so every screen of it is handed back together.
        screens = [surface]
        if isinstance(picture, GridPicture):
            screens += [screen for screen in tuple(self.borrowed) if screen[0] == surface[0]]
            for screen in screens[1:]:
                self.borrowed.pop(screen, None)
                self.handback.pop(screen, None)
        if self.mode is None and self.display_override is None:
            for name, display in screens:
                for row in range(PANELS[name].rows):
                    key = name, display, row
                    self.write(key, self.base_rows[key])

    def release_all(self):
        for surface in tuple(self.borrowed):
            self.release(surface)

    def advance_spread(self, now):
        if not self.borrowed or now < self.spread_until:
            return
        if not self.handback:
            order = list(reversed([surface for surface in neighbours(self.surfaces, self.spread_source)
                                   if surface in self.borrowed]))
            self.handback = {surface: self.spread_until + step * HANDBACK_STEP for step, surface in enumerate(order)}
        for surface, due in tuple(self.handback.items()):
            if now >= due:
                self.release(surface)

    def waiting(self, now, play_intro=False):
        self.borrowed.clear()
        self.handback.clear()
        self.base_rows = self.waiting_rows.copy()
        self.last_activity = now
        self.intro_until = now
        if play_intro and self.enabled and self.startup_animation:
            self.start_intro(now)
        self.advance(now)
        if self.mode is None and self.display_override is None:
            self.draw(self.live_rows())

    def connected(self, now):
        # A Resolve reconnect is activity, not a new Nudge launch.
        self.last_activity = now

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
            # Touch wins: a borrowed panel shows its own controls again as soon as it is used.
            if name != self.spread_source:
                for surface in [surface for surface in self.borrowed if surface[0] == name]:
                    self.release(surface)
            self.advance(now)

    def display(self, name, display, row, payload):
        self.publish(name, display, row, payload, priority=False)

    def urgent(self, name, display, row, payload):
        self.publish(name, display, row, payload, priority=True)

    def publish(self, name, display, row, payload, *, priority):
        key = name, display, row
        self.base_rows[key] = payload
        if self.mode is None and self.display_override is None and (name, display) not in self.borrowed:
            self.write(key, payload, priority=priority)

    def write(self, key, payload, *, priority=False, partial=False):
        name, _, row = key
        grid = is_grid_row(row)
        if (self.theatre_mode and not grid and key[:2] not in self.borrowed
                and (self.mode is None or self.display_override is not None)):
            payload = payload.translate(LIGHT_TEXT)
        if grid != (name in self.grid_panels):
            # Switching between text rows and grid cells blanks what the other mode showed.
            (self.grid_panels.add if grid else self.grid_panels.discard)(name)
            for shown in [shown for shown in self.shown_rows if shown[0] == name]:
                del self.shown_rows[shown]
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
                self.draw(self.live_rows())
            return
        self.borrowed.clear()
        self.handback.clear()
        self.display_override = rows
        for key, blank in self.blank_rows.items():
            self.write(key, rows.get(key, blank))

    def brand_on_screensavers(self):
        return self.brand.on_screensavers and not self.classic

    def preview_brand(self, options, now, replay=True):
        """Settings' Test button: show the name on the panels for a few seconds, whatever they were doing.

        Sent again while typing (replay False), it redraws the settled name without starting the reveal again.
        """
        order = options.get("desk_order") if isinstance(options, dict) else None
        self.preview_surfaces = (tuple(s for s in desk_route(order) if s[0] in self.panels) if order else None)
        if not isinstance(options, BrandOptions):
            options = BrandOptions.from_preferences(options)
        if replay or self.preview is None:
            self.preview_from = now if replay else now - REVEAL_FRAMES * BRAND_FRAME_SECONDS
        self.preview = options
        self.preview_until = now + PREVIEW_SECONDS
        self.borrowed.clear()
        self.handback.clear()
        self.mode = "preview"
        self.advance(now)

    def stop_preview(self, now):
        if self.preview is not None:
            self.preview_until = now
            self.advance(now)

    def brand_rows(self, options, elapsed, surfaces=None):
        """The name's frame elapsed seconds into its reveal; the hold loops (Shimmer keeps twinkling)."""
        surfaces = surfaces or self.surfaces
        key = options, surfaces
        frames = self.brand_cache.get(key)
        if frames is None:
            if len(self.brand_cache) > 8:
                self.brand_cache.clear()
            frames = self.brand_cache[key] = tuple(brand_frames(surfaces, options))
        step = max(0, int(elapsed / BRAND_FRAME_SECONDS))
        if step >= len(frames):
            step = REVEAL_FRAMES + (step - REVEAL_FRAMES) % HOLD_FRAMES
        return self.blank_rows | frames[step]

    def advance(self, now):
        if self.display_override is not None:
            return
        if self.preview is not None:
            if now < self.preview_until and self.surfaces:
                try:
                    rows = self.brand_rows(self.preview, now - self.preview_from, self.preview_surfaces)
                except Exception:
                    # A draft logo is optional. Restore the live labels on this
                    # tick and keep the panel session alive if rendering fails.
                    logging.getLogger(__name__).exception("Signature preview stopped")
                else:
                    self.draw(rows)
                    return
            self.preview = None
            self.preview_surfaces = None
            self.mode = "preview"  # whatever comes next redraws in full
        mode = None
        inactivity = now - self.last_activity
        if self.enabled:
            if now < self.intro_until:
                mode = "startup"
            elif inactivity >= self.idle_seconds and not any(self.buttons.values()):
                mode = "standby" if inactivity >= self.standby_seconds else "idle"
        if mode != self.mode:
            self.mode = mode
            if mode is not None:
                self.borrowed.clear()
                self.handback.clear()
            if mode == "idle":
                self.brand_from = now if self.brand_on_screensavers() else None
                self.reset_animation(now + BRAND_SECONDS if self.brand_from is not None else now)
            elif mode != "startup":
                self.reset_animation(now)
            if self.trace:
                self.trace(f"PANEL DISPLAYS {mode or 'normal'}")
            if mode is None:
                self.draw(self.live_rows())
            elif mode == "standby":
                self.draw(self.blank_rows)
        if mode is None:
            self.advance_spread(now)
        if mode not in ("startup", "idle") or not self.surfaces:
            return
        if now < self.started:
            if mode == "startup" and self.logo_from is not None:
                self.draw_logo(now - self.logo_from)
            elif mode == "idle" and self.brand_from is not None:
                self.draw(self.brand_rows(self.brand, now - self.brand_from))
        elif (mode == "idle" and self.brand_on_screensavers()
              and now >= (self.brand_from or self.started) + BRAND_SECONDS + BRAND_REPEAT_SECONDS
              and now + BRAND_SECONDS < self.last_activity + self.standby_seconds):
            self.brand_from = now
            self.reset_animation(now + BRAND_SECONDS)
            self.draw(self.brand_rows(self.brand, 0))
        else:
            self.draw_animation(now, startup=mode == "startup")

    def load_glyphs(self, name):
        """Upload a pattern's custom characters once, before the first frame that uses them."""
        if name is None:
            return
        for surface in self.surfaces:
            self.load_surface_glyphs(surface, GLYPH_SETS[name])

    def draw_logo(self, elapsed):
        """Big NUDGE on every screen, decoding out of junk characters into solid letters.

        With your name set for startup it follows NUDGE, or plays instead of it, across every screen.
        """
        if self.brand.at_startup:
            if self.brand.startup == "instead":
                self.draw(self.brand_rows(self.brand, elapsed))
                return
            if elapsed >= LOGO_SECONDS:
                self.draw(self.brand_rows(self.brand, elapsed - LOGO_SECONDS))
                return
        # The last screen on the desk shows the version instead of the logo (unless it is the only one).
        version = self.surfaces[-1] if len(self.surfaces) > 1 else None
        targets = tuple(surface for surface in self.surfaces if surface != version)
        if not self.logo_frames or {key[:2] for key in self.logo_frames[0]} != set(targets):
            self.logo_frames = tuple(logo_frames(targets))
        step = min(int(elapsed / LOGO_FRAME_SECONDS), len(self.logo_frames) - 1)
        rows = self.blank_rows | self.logo_frames[step]
        if version is None:
            self.draw(rows)
            return
        name, display = version
        for row in range(PANELS[name].rows):
            key = name, display, row
            width = len(self.blank_rows[key])
            rows[key] = VERSION_LABEL.center(width) if row == 2 else b" " * width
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
        pattern = SCREENSAVER_PATTERNS[self.pattern]
        if pattern.live is not None and not startup:
            moment = self.wall_clock()
            if moment != self.phase:
                self.phase = moment
                self.load_glyphs(pattern.glyphs)
                self.draw(self.signed(self.blank_rows | pattern.live(self.surfaces, moment)))
            return
        if phase != self.phase:
            self.phase = phase
            self.load_glyphs(pattern.glyphs)
            frame = self.animation_frames[phase]
            # Panels drawing grid cells this frame must not get text rows, which would end grid mode.
            grid = {name for name, _, row in frame if is_grid_row(row)}
            rows = {key: payload for key, payload in self.blank_rows.items() if key[0] not in grid} | frame
            self.draw(self.signed(rows), partial=pattern.partial_rows)

    def signed(self, rows):
        """Put a small Nudge name and version in the bottom right corner of the last screen."""
        if not self.surfaces or self.classic or not getattr(self, "signature", True):
            return rows
        name, display = self.surfaces[-1]
        last = max((row for panel, screen, row in rows if (panel, screen) == (name, display)
                    and not isinstance(row, tuple)), default=None)
        if any(panel == name and is_grid_row(row) for panel, _, row in rows):
            return rows
        if last is None:
            return rows
        key = name, display, last
        line = bytearray(rows[key])
        label = corner_label(self.brand if not self.classic else BrandOptions(), SIGNATURE, (name, display))
        if not label:
            return rows
        label = b" " + label
        line[len(line) - len(label):] = label
        return rows | {key: bytes(line)}

"""On-demand desktop settings for the tray application."""

from dataclasses import asdict, replace
import json
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from element_motion import response_gain
from element_assignments import DEFAULT, HDR_GROUP, OFF, OFX_GROUP, PANELS, RGB_GROUP, WINDOWS_COLOR_ACTIONS, groups
from element_settings import (
    CAPTURE_MODES, JOG_LIMITS, MOTION_LIMITS, NUMBER_LIMITS, SETTING_CHOICES, MotionResponse, Preferences,
    apply_changes, read_settings, save_preferences,
)


BACKGROUND, PAPER, INK, MUTED = "#141D29", "#1B2837", "#EFF4FB", "#A8B8CB"
RAIL, ACTIVE, ACCENT, BORDER = "#101823", "#243951", "#93BEF1", "#34465D"
FIELD, PLOT = "#25364B", "#121E2E"
PAGES = ("Grading", "Edit", "Assignments", "Capture One", "Displays")
PAGE_CONTEXT = {"Grading": "DaVinci Resolve · Color page", "Edit": "DaVinci Resolve · Edit page"}
PRESETS = {
    "Balanced": MotionResponse(),
    "Precision": MotionResponse(sensitivity=0.55, rolloff=0.8),
    "Fast sweep": MotionResponse(sensitivity=1, acceleration=0.85, rolloff=0.35),
}


def flat_settings(preferences):
    result = {}
    for group, value in asdict(preferences).items():
        if isinstance(value, dict) and group != "assignments":
            result.update({f"{group}.{key}": setting for key, setting in value.items()})
        else:
            result[group] = value
    return result


def settings_limits(path):
    group, _, key = path.partition(".")
    if group in ("jog", "navigation", "ripple_navigation"):
        return JOG_LIMITS[key]
    return MOTION_LIMITS[key] if key else NUMBER_LIMITS[group]


class PreferencesWindow:
    def __init__(self, preferences, submit, app_name, icon, exiting, *, pages=PAGES, devices=frozenset,
                 warp_shortcuts=False):
        self.submit = submit
        self.exiting = exiting
        self.defaults = flat_settings(Preferences())
        self.baseline = flat_settings(preferences)
        self.assignments = preferences.assignments.copy()
        self.warp_shortcuts = warp_shortcuts
        self.assignment_choice = None
        self.results = SimpleQueue()
        self.pending = False
        self.needs_save = False
        self.closed = False
        self.page = "Grading"
        self.control = {"Grading": "Knobs", "Capture One": "Knobs"}
        self.nav = {}
        self.detect_devices = devices
        self.devices = frozenset()
        self.chart_job = None
        self.chart = None
        self.poll_job = None

        self.root = root = tk.Tk()
        root.title(f"{app_name} · Settings")
        root.configure(bg=BACKGROUND)
        root.geometry(f"{min(1160, root.winfo_screenwidth()-70)}x{min(800, root.winfo_screenheight()-90)}")
        root.minsize(790, 565)
        try:
            root.iconbitmap(str(icon))
        except tk.TclError:
            pass
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _: self.close())
        root.bind("<Control-Return>", lambda _: self.apply())
        self.style()
        self.variables = {
            key: (tk.BooleanVar(root, value) if type(value) is bool
                  else tk.StringVar(root, SETTING_CHOICES.get(key, {}).get(value, str(value))))
            for key, value in self.baseline.items() if key != "assignments"
        }
        for variable in self.variables.values():
            variable.trace_add("write", self.draft_changed)

        layout = tk.Frame(root, bg=BACKGROUND)
        layout.pack(fill="both", expand=True)
        rail = tk.Frame(layout, bg=RAIL, width=170)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        brand = tk.Frame(rail, bg=RAIL)
        brand.pack(fill="x", padx=17, pady=(23, 24))
        try:
            self.brand_mark = tk.PhotoImage(master=root, file=str(Path(icon).with_suffix(".png")))
            if self.brand_mark.width() > 40:
                self.brand_mark = self.brand_mark.subsample((self.brand_mark.width() + 39) // 40)
            tk.Label(brand, image=self.brand_mark, bg=RAIL, borderwidth=0).pack(side="left", padx=(0, 6))
        except tk.TclError:
            pass
        self.text(brand, app_name, 17, INK, RAIL, bold=True).pack(side="left")
        for page in pages:
            row = tk.Frame(rail, bg=RAIL)
            row.pack(fill="x", padx=10, pady=3)
            marker = tk.Frame(row, bg=RAIL, width=3)
            marker.pack(side="left", fill="y")
            link = tk.Button(row, text=page, anchor="w", command=lambda name=page: self.show_page(name),
                             bd=0, padx=13, pady=9, bg=RAIL, fg=MUTED, activebackground=ACTIVE,
                             activeforeground=INK, font=("Segoe UI", 11), cursor="hand2", takefocus=True,
                             highlightbackground=RAIL, highlightcolor=ACCENT, highlightthickness=1)
            link.pack(side="left", fill="x", expand=True)
            self.nav[page] = link, marker

        content = tk.Frame(layout, bg=BACKGROUND)
        content.pack(side="right", fill="both", expand=True)
        heading = tk.Frame(content, bg=BACKGROUND)
        heading.pack(fill="x", padx=24, pady=(21, 17))
        names = tk.Frame(heading, bg=BACKGROUND)
        names.pack(side="left")
        self.title = self.text(names, "", 26, INK, BACKGROUND, bold=True)
        self.title.pack(anchor="w")
        self.context = self.text(names, "", 10, MUTED, BACKGROUND)
        ttk.Button(heading, text="Export profile…", command=self.export_profile).pack(side="right")
        ttk.Button(heading, text="Import profile…", command=self.import_profile).pack(side="right", padx=(0, 7))

        footer = tk.Frame(content, bg=RAIL, padx=24, pady=12)
        footer.pack(side="bottom", fill="x")
        tk.Frame(content, bg=BORDER, height=1).pack(side="bottom", fill="x")
        self.status = self.text(footer, "", 10, MUTED, RAIL)
        self.status.pack(side="left", fill="x", expand=True)
        self.apply_button = ttk.Button(footer, text="Apply changes", command=self.apply, style="Primary.TButton")
        self.apply_button.pack(side="right", padx=(8, 0))
        ttk.Button(footer, text="Close", command=self.close).pack(side="right", padx=(8, 0))
        self.reset_button = ttk.Button(footer, text="Reset page", command=self.reset_page)
        self.reset_button.pack(side="right")

        surface = tk.Frame(content, bg=BACKGROUND)
        surface.pack(fill="both", expand=True, padx=(24, 12))
        self.scroll = tk.Canvas(surface, background=BACKGROUND, highlightthickness=0)
        self.scroll.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(surface, orient="vertical", command=self.scroll.yview)

        def scroll_state(first, last):
            scrollbar.set(first, last)
            if float(first) > 0 or float(last) < 1:
                if not scrollbar.winfo_manager():
                    scrollbar.pack(side="right", fill="y", padx=(5, 0))
            elif scrollbar.winfo_manager():
                scrollbar.pack_forget()

        self.scroll.configure(yscrollcommand=scroll_state)
        self.body = tk.Frame(self.scroll, bg=BACKGROUND)
        self.window = self.scroll.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _: self.scroll.configure(scrollregion=self.scroll.bbox("all")))
        self.scroll.bind("<Configure>", lambda event: self.scroll.itemconfigure(self.window, width=event.width))
        root.bind("<MouseWheel>", self.wheel, add="+")
        if root.tk.call("tk", "windowingsystem") == "x11":
            root.bind("<Button-4>", self.wheel, add="+")
            root.bind("<Button-5>", self.wheel, add="+")

        if not self.refresh_devices():
            self.show_page(self.page)
        self.draft_changed()
        self.poll_job = root.after(80, self.poll)

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=PAPER, foreground=INK, bordercolor=BORDER,
                        darkcolor=PAPER, lightcolor=PAPER, focuscolor=ACCENT)
        style.configure("TButton", padding=(11, 6), relief="flat")
        style.map("TButton", background=[("pressed", ACTIVE), ("active", FIELD)],
                  bordercolor=[("focus", ACCENT), ("active", "#55708F")])
        style.configure("Primary.TButton", background=ACCENT, foreground=RAIL, bordercolor=ACCENT, padding=(15, 6),
                        lightcolor=ACCENT, darkcolor=ACCENT)
        style.map("Primary.TButton", background=[("disabled", FIELD), ("active", "#B6D5FA")],
                  bordercolor=[("disabled", BORDER), ("focus", INK)],
                  foreground=[("disabled", MUTED)])
        style.configure("Active.TButton", background=ACTIVE, foreground=ACCENT, bordercolor="#547AA5")
        style.configure("TCheckbutton", padding=(0, 4))
        style.map("TCheckbutton", background=[("active", PAPER)])
        self.scale_style(style)
        self.toggle_style(style)
        for field in ("TCombobox", "TSpinbox"):
            style.configure(field, fieldbackground=FIELD, insertcolor=INK, arrowcolor=MUTED, padding=(6, 4))
            style.map(field, fieldbackground=[("readonly", FIELD)], bordercolor=[("focus", ACCENT)])
        self.root.option_add("*TCombobox*Listbox.background", FIELD)
        self.root.option_add("*TCombobox*Listbox.foreground", INK)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACTIVE)
        self.root.option_add("*TCombobox*Listbox.selectForeground", INK)
        style.configure("Vertical.TScrollbar", background=BORDER, troughcolor=BACKGROUND, arrowcolor=MUTED,
                        darkcolor=BORDER, lightcolor=BORDER, relief="flat", arrowsize=11)

    def scale_style(self, style):
        track = tk.PhotoImage(master=self.root, width=7, height=14)
        track.put("#455C78", to=(0, 6, 7, 9))
        thumb = tk.PhotoImage(master=self.root, width=13, height=14)
        hover = tk.PhotoImage(master=self.root, width=13, height=14)
        for graphic, color in ((thumb, ACCENT), (hover, "#D3E7FF")):
            graphic.put(color, to=(2, 2, 11, 12))
            graphic.put(color, to=(1, 4, 12, 10))
        self.scale_images = track, thumb, hover
        style.element_create("Nudge.Scale.trough", "image", track, border=(2, 0), sticky="ew")
        style.element_create("Nudge.Scale.slider", "image", thumb, ("active", hover), ("focus", hover))
        style.layout("Horizontal.TScale", [("Nudge.Scale.trough", {"sticky": "ew", "children": [
            ("Nudge.Scale.slider", {"side": "left", "sticky": ""}),
        ]})])

    def toggle_style(self, style):
        off = tk.PhotoImage(master=self.root, width=34, height=16)
        on = tk.PhotoImage(master=self.root, width=34, height=16)
        for graphic, track, thumb, x in ((off, FIELD, MUTED, 3), (on, ACCENT, RAIL, 17)):
            graphic.put(track, to=(3, 1, 29, 15))
            graphic.put(track, to=(0, 4, 32, 12))
            graphic.put(thumb, to=(x+2, 3, x+9, 13))
            graphic.put(thumb, to=(x, 5, x+11, 11))
        self.toggle_images = off, on
        style.element_create("Nudge.Checkbutton.indicator", "image", off, ("selected", on))
        style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Nudge.Checkbutton.indicator", {"side": "left", "sticky": "w"}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "w"}),
            ]}),
        ]})])

    @staticmethod
    def text(parent, message, size, color, bg, *, bold=False, wrap=0):
        return tk.Label(parent, text=message, bg=bg, fg=color, anchor="w", justify="left",
                        font=("Segoe UI", size, "bold" if bold else "normal"), wraplength=wrap,
                        borderwidth=0, padx=0, pady=0)

    def wheel(self, event):
        if str(event.widget).startswith(str(self.scroll)):
            steps = {4: -1, 5: 1}.get(event.num)
            self.scroll.yview_scroll((steps if steps is not None else -int(event.delta / 120)) * 3, "units")

    def columns(self):
        band = tk.Frame(self.body, bg=BACKGROUND)
        band.pack(fill="x")
        left = tk.Frame(band, bg=BACKGROUND)
        right = tk.Frame(band, bg=BACKGROUND)
        wide = None

        def arrange(event):
            nonlocal wide
            split = event.width >= 760
            if wide == split:
                return
            wide = split
            band.columnconfigure(0, weight=1, uniform="cards" if split else "")
            band.columnconfigure(1, weight=int(split), uniform="cards" if split else "")
            left.grid(row=0, column=0, sticky="nsew", padx=(0, 7) if split else 0)
            right.grid(row=0 if split else 1, column=1 if split else 0, sticky="nsew", padx=(7, 0) if split else 0)

        band.bind("<Configure>", arrange)
        return left, right

    def card(self, title=None, parent=None, *, stretch=False):
        card = tk.Frame(parent or self.body, bg=PAPER, highlightbackground=BORDER, highlightthickness=1,
                        padx=15, pady=12)
        card.pack(fill="both" if stretch else "x", expand=stretch, pady=(0, 13))
        if title:
            self.text(card, title, 13, INK, PAPER, bold=True).pack(fill="x", pady=(0, 7))
        return card

    def row(self, card, title, description, *, separator=True):
        if separator:
            tk.Frame(card, bg=BORDER, height=1).pack(fill="x")
        frame = tk.Frame(card, bg=PAPER, pady=5)
        frame.pack(fill="x")
        frame.columnconfigure(0, weight=1)
        copy = tk.Frame(frame, bg=PAPER)
        copy.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        heading = self.text(copy, title, 10, INK, PAPER, bold=True, wrap=177)
        heading.pack(fill="x")
        note = self.text(copy, description, 9, MUTED, PAPER, wrap=177)
        note.pack(fill="x", pady=(2, 0))

        def wrap(event):
            heading.configure(wraplength=event.width)
            note.configure(wraplength=event.width)

        copy.bind("<Configure>", wrap)
        return frame

    def number(self, card, key, title, description, increment):
        row = self.row(card, title, description)
        low, high = settings_limits(key)
        variable = self.variables[key]
        spin = ttk.Spinbox(row, from_=low, to=high, increment=increment, width=6, textvariable=variable,
                           justify="right")
        spin.grid(row=0, column=2, padx=(10, 0))
        slider = ttk.Scale(row, from_=low, to=high, orient="horizontal", length=106)
        slider.grid(row=0, column=1, sticky="e")
        syncing = False

        def entry_changed(*_):
            nonlocal syncing
            try:
                value = self.parse(key)
            except ValueError:
                return
            syncing = True
            try:
                if slider.winfo_exists():
                    slider.set(value)
            finally:
                syncing = False

        def turn(raw):
            if not syncing:
                value = max(low, min(high, round(float(raw) / increment) * increment))
                variable.set(str(round(value)) if isinstance(self.defaults[key], int) else f"{value:.4g}")

        entry_changed()
        slider.configure(command=turn)
        token = variable.trace_add("write", entry_changed)
        slider.bind("<Destroy>", lambda _: variable.trace_remove("write", token))

    def check(self, card, key, title, description):
        row = self.row(card, title, description)
        variable = self.variables[key]
        switch = ttk.Checkbutton(row, variable=variable, width=4)
        switch.grid(row=0, column=1, sticky="e")

        def label_state(*_):
            switch.configure(text="On" if variable.get() else "Off")

        label_state()
        token = variable.trace_add("write", label_state)
        switch.bind("<Destroy>", lambda _: variable.trace_remove("write", token))

    def show_page(self, page):
        self.page = page
        self.chart = None
        self.preset_buttons = {}
        for widget in self.body.winfo_children():
            widget.destroy()
        for name, (link, marker) in self.nav.items():
            selected = page == name
            background = ACTIVE if selected else RAIL
            link.configure(bg=background, fg=INK if selected else MUTED, highlightbackground=background)
            marker.configure(bg=ACCENT if selected else RAIL)
        self.title.configure(text=page)
        self.reset_button.configure(text="Reset to defaults" if page == "Assignments" else "Reset page")
        context = PAGE_CONTEXT.get(page, "")
        if self.ripple and page in self.control.keys() | {"Edit"}:
            context = f"{context} · Tangent Ripple" if context else "Tangent Ripple"
        if context:
            self.context.configure(text=context)
            self.context.pack(anchor="w", pady=(4, 0))
        else:
            self.context.pack_forget()
        if page in self.control:
            app = "resolve" if page == "Grading" else "capture"
            if app == "capture":
                connection = self.card()
                row = self.row(connection, "Connection mode", "Restart Nudge to switch modes.", separator=False)
                ttk.Combobox(row, state="readonly", width=22, values=tuple(CAPTURE_MODES.values()),
                             textvariable=self.variables["capture_mode"]).grid(row=0, column=1, columnspan=2, sticky="e")
            self.motion_page(app)
            if app == "resolve" and self.ripple:
                card = self.card("Ripple fine adjustment")
                self.number(card, "ripple_fine", "Fine multiplier", "Hold B while grading to slow the wheels.", .05)
            if app == "resolve" and self.has_element("kb"):
                card = self.card("Fine adjustments")
                self.number(card, "resolve_fine", "Fine multiplier", "Hold Kb A on Color or Edit.", .05)
                self.number(card, "wipe_speed", "Gallery wipe", "How far the divider moves for a given turn.", .05)
            elif app == "capture" and self.has_element("kb"):
                card = self.card("Fine adjustments")
                self.number(card, "capture_fine", "Fine multiplier", "Hold Kb A in regular Capture One banks.", .05)
        elif page == "Edit":
            self.edit_page()
        elif page == "Assignments":
            self.assignment_page()
        else:
            self.displays_page()
        self.scroll.yview_moveto(0)

    @property
    def ripple(self):
        return "ripple" in self.devices

    def has_element(self, name):
        return not self.ripple or name in self.devices

    def assignment_page(self):
        choices = groups()
        pages = ["Color", "Edit"]
        if "Capture One" in self.nav:
            pages.append("Capture One")
        if self.warp_shortcuts:
            pages.append("Global")
        if self.assignment_choice is None:
            panel = next((name for name in ("ripple", "kb", "tk", "mf", "bt") if name in self.devices), "bt")
            self.assignment_choice = "Color", panel, ""
        page, panel, group = self.assignment_choice
        banks = [title for context, hardware, title in choices if (context, hardware) == (page, panel)]
        if group not in banks:
            group = banks[0]
        self.assignment_choice = page, panel, group
        select = self.card()
        self.text(select, "Choose what each button or dial does.", 11, INK, PAPER, bold=True).pack(anchor="w")
        detail = ("A Warp shortcut replaces this button’s normal press across all pages and banks."
                  if page == "Global" else
                  "Assignments follow the active page and bank. Default uses the original layout.")
        self.text(select, detail,
                  10, MUTED, PAPER, wrap=540).pack(anchor="w", pady=(3, 10))
        layout = self.row(select, "Element Tk layout", "Baselight-style adds clip transforms on Edit and changes the rings on Color Primary A.")
        preset = ttk.Combobox(layout, state="readonly", width=20, textvariable=self.variables["tk_layout"],
                              values=tuple(SETTING_CHOICES["tk_layout"].values()))
        preset.grid(row=0, column=1, sticky="e")
        preset.bind("<<ComboboxSelected>>", lambda _: self.show_page("Assignments"))
        if self.warp_shortcuts:
            warp = self.row(select, "Tangent Hub / Warp",
                            "Assign a panel button to hand the controls to Tangent Hub.")
            ttk.Button(warp, text="Warp shortcut", command=self.show_warp_assignments).grid(row=0, column=1, sticky="e")
        selectors = tk.Frame(select, bg=PAPER)
        selectors.pack(fill="x")
        display_panels = {shown: value for value, shown in PANELS.items()}
        for column, (name, value, options) in enumerate((
                ("Page", page, pages), ("Panel", PANELS[panel], tuple(display_panels)), ("Bank", group, banks))):
            selectors.columnconfigure(column, weight=1)
            self.text(selectors, name, 9, MUTED, PAPER).grid(row=0, column=column, sticky="w", padx=(0, 7))
            entry = ttk.Combobox(selectors, values=options, state="readonly", width=13)
            entry.set(value)
            entry.grid(row=1, column=column, sticky="ew", padx=(0, 7), pady=(4, 0))

            def choose(_, field=column, widget=entry):
                updated = list(self.assignment_choice)
                updated[field] = display_panels[widget.get()] if field == 1 else widget.get()
                self.assignment_choice = tuple(updated)
                self.show_page("Assignments")

            entry.bind("<<ComboboxSelected>>", choose)
        self.assignment_rows(choices[self.assignment_choice])

    def show_warp_assignments(self):
        _, panel, _ = self.assignment_choice
        self.assignment_choice = "Global", panel, "Warp shortcut"
        self.show_page("Assignments")

    def assignment_rows(self, group):
        card = self.card(group.title)
        status = "Connected" if group.panel in self.devices else "Available to configure before connecting"
        self.text(card, status, 9, MUTED, PAPER).pack(anchor="w", pady=(0, 7))
        if group.title == HDR_GROUP:
            self.text(card, "The assigned knob takes over in every Color bank. Keep Resolve’s HDR Wheels visible. "
                      "Turn to adjust Black Offset and press to reset."
                      + (" Requires the Remote Panel route and desktop accessibility on Linux."
                         if sys.platform.startswith("linux") else ""),
                      10, MUTED, PAPER, wrap=540).pack(anchor="w", pady=(0, 7))
        if group.title in (RGB_GROUP, OFX_GROUP):
            self.text(card, "Windows only. Assign the matching shortcut on Element Bt to open this bank.",
                      10, MUTED, PAPER, wrap=540).pack(anchor="w", pady=(0, 7))
        if group.panel == "tk" and self.parse("tk_layout") == "baselight":
            scope = {"Edit": "middle and right controls on Edit",
                     "Color": "rings and the right ball on Primary A"}.get(group.page)
            if scope:
                self.text(card, f"The Baselight-style preset overrides the {scope}.",
                          10, MUTED, PAPER, wrap=540).pack(anchor="w", pady=(0, 7))
        actions = sorted(group.actions.items(), key=lambda entry: entry[1].casefold())
        if sys.platform.startswith("linux") and (group.page, group.panel) == ("Color", "bt"):
            actions = [(action, label if action not in WINDOWS_COLOR_ACTIONS else label + " · Windows")
                       for action, label in actions]
        labels = {title: action for action, title in actions}
        if group.page != "Global" and group.title != HDR_GROUP:
            labels = {"Disabled": OFF, **labels}
        for index, name in group.slots.items():
            default = ("Default · Normal button action" if group.page == "Global"
                       else f"Default · {group.name(group.defaults.get(index, DEFAULT) or DEFAULT)}")
            if (group.page, group.panel, group.title) == ("Color", "bt", "Keys"):
                default = "Default · Resolve key"
            if group.title == HDR_GROUP:
                default = "Default · Normal knob action"
            options = {default: DEFAULT, **labels}
            row = self.row(card, name, "")
            entry = ttk.Combobox(row, state="readonly", width=32 if group.page == "Global" else 26,
                                 values=tuple(options))
            current = group.selected(self.assignments, index)
            entry.set(next((label for label, action in options.items() if action == current), default))
            entry.grid(row=0, column=1, sticky="e")
            def choose(_, key=group.key(index), widget=entry, values=options):
                self.set_assignment(key, values[widget.get()])
            entry.bind("<<ComboboxSelected>>", choose)
        ttk.Button(card, text="Reset all assignments…", command=self.reset_all_assignments).pack(
            anchor="w", pady=(14, 0))

    def set_assignment(self, key, action):
        if action:
            self.assignments[key] = action
        else:
            self.assignments.pop(key, None)
        self.draft_changed()

    def reset_all_assignments(self):
        if (self.assignments or self.parse("tk_layout") != "standard") and messagebox.askyesno(
                "Reset all assignments", "Restore the original controls for every panel and page?",
                parent=self.root):
            self.assignments.clear()
            self.set_value("tk_layout", "standard")
            self.show_page("Assignments")
            self.draft_changed()

    def refresh_devices(self):
        devices = self.detect_devices()
        if devices == self.devices:
            return False
        self.devices = devices
        page = self.page
        if "Displays" in self.nav:
            row = self.nav["Displays"][0].master
            if devices == {"ripple"}:
                row.pack_forget()
                if page == "Displays":
                    page = "Grading"
            elif not row.winfo_manager():
                row.pack(fill="x", padx=10, pady=3)
        self.show_page(page)
        return True

    def motion_groups(self, app):
        groups = {}
        if self.has_element("kb"):
            groups["Knobs"] = app + "_knobs"
            if app == "resolve" and sys.platform == "win32":
                groups["RGB LGG"] = "resolve_rgb"
        wheel = app + ("_ripple_" if self.ripple else "_")
        groups.update({"Trackballs": wheel + "balls", "Dials" if self.ripple else "Rings": wheel + "rings"})
        if app == "resolve" and self.has_element("mf"):
            groups["Mf Offset"] = "resolve_offset"
        return groups

    def motion_page(self, app):
        groups = self.motion_groups(app)
        current = self.control[self.page]
        if current not in groups:
            current = "Dials" if self.ripple and current == "Rings" else (
                "Rings" if not self.ripple and current == "Dials" else next(iter(groups)))
            self.control[self.page] = current
        self.motion_group = groups[current]
        selector = tk.Frame(self.body, bg=BACKGROUND)
        selector.pack(fill="x", pady=(0, 14))
        self.text(selector, "Tune", 10, MUTED, BACKGROUND, bold=True).pack(side="left", padx=(0, 12))
        def select(name):
            if name != self.control[self.page]:
                self.control[self.page] = name
                self.show_page(self.page)

        for name in groups:
            style = "Active.TButton" if name == self.control[self.page] else "TButton"
            ttk.Button(selector, text=name, style=style, command=lambda item=name: select(item)).pack(
                side="left", padx=(0, 6))

        left, right = self.columns()
        card = self.card("Motion response", left, stretch=True)
        path = self.motion_group + "."
        self.number(card, path+"sensitivity", "Sensitivity", "Scales movement at every speed.", .05)
        self.number(card, path+"acceleration", "Acceleration", "Boosts faster turns.", .05)
        self.number(card, path+"rolloff", "Rolloff", "Softens fast or large turns.", .05)
        self.number(card, path+"deadzone", "Start dead zone", "Ignore initial counts of a gesture.", 1)
        self.check(card, path+"inverted", "Reverse direction", "Applies to both axes on a trackball.")

        preview = self.card("Response curve", right, stretch=True)
        self.chart = tk.Canvas(preview, bg=PLOT, height=161, highlightthickness=0)
        self.chart.pack(fill="both", expand=True, pady=(0, 10))
        self.chart.bind("<Configure>", lambda _: self.schedule_chart())
        self.schedule_chart()
        presets = tk.Frame(preview, bg=PAPER)
        presets.pack(fill="x")
        self.text(presets, "Presets", 9, MUTED, PAPER, bold=True).pack(anchor="w", pady=(0, 5))
        for name, preset in PRESETS.items():
            button = ttk.Button(presets, text=name, command=lambda response=preset: self.use_preset(response))
            button.pack(side="left", padx=(0, 6))
            self.preset_buttons[name] = button

        if self.motion_group == "resolve_offset":
            base = self.card("Mf Master Offset")
            self.number(base, "offset_speed", "Ring speed", "Base movement for Master Offset.", .05)
            self.check(base, "mf_color_offset", "RGB Offset ball", "Use the Mf ball to adjust Offset color.")
            self.number(base, "offset_ball_speed", "Ball speed", "Base movement for the RGB Offset ball.", .01)

    def edit_page(self):
        left, right = self.columns()
        if self.has_element("kb") or self.has_element("mf") or self.has_element("tk") or self.ripple:
            legacy = self.card("Older Resolve versions", right)
            self.check(legacy, "legacy_clip_at_playhead", "Use clip at playhead",
                       "When Resolve cannot report the selection, use a single video clip under the playhead.")
        if self.ripple or self.has_element("mf"):
            card = self.card("Timeline jog" if self.ripple else "Mf jog ring", left)
            self.jog_curve(card, "jog")
            description = "Per count while holding A. Ripple jogs with the left ball." if self.ripple else (
                "Per count while holding Mf A.")
            self.number(card, "jog.fast_seconds", "Fast step (seconds)", description, .01)
            self.number(card, "jog.fast_max_seconds", "Maximum fast seek (seconds)",
                        "Caps each held-A jump. Raise this for faster long scrubs.", .5)
            self.number(card, "jog.max_frames", "Maximum queued frames", "Caps a delayed Resolve seek.", 1)
        if sys.platform == "win32" and self.has_element("mf"):
            transport = self.card("Mf transport", left)
            self.check(transport, "mf_playback_shortcuts", "Use Resolve shortcuts for playback",
                       "Uses Resolve’s J, K and L shortcuts. Turn off to use native Element buttons.")
        group = "ripple_navigation" if self.ripple else "navigation"
        navigation = self.card("Ripple navigation dials" if self.ripple else "Tk navigation rings",
                               right)
        self.jog_curve(navigation, group)
        self.number(navigation, group+"_spacing", "Jump spacing", "Higher values jump less often.", 1)
        if self.has_element("kb") or self.has_element("tk"):
            framing = self.card("Element clip adjustments", right)
            self.number(framing, "reframe_speed", "Reframe speed", "Applies to Kb and the Baselight-style Tk layout.", .05)
        if self.ripple:
            framing = self.card("Ripple clip adjustments", right)
            self.number(framing, "ripple_reframe_speed", "Reframe speed",
                        "Hold B to adjust the selected clip.", .05)

    def jog_curve(self, card, group):
        self.number(card, group+".nudge_counts", "First step (counts)", "Counts for one small move.", 1)
        self.number(card, group+".sweep_counts", "Sweep step (counts)", "Lower values step farther.", 1)
        self.number(card, group+".acceleration", "Acceleration", "Boosts fast, sustained turns.", .05)
        self.number(card, group+".rolloff", "Rolloff", "Softens the end of a sweep.", .05)
        self.check(card, group+".inverted", "Reverse direction", "Turn clockwise to go backward.")

    def displays_page(self):
        left, right = self.columns()
        look = self.card("Look", left)
        row = self.row(look, "Display style", "Classic Nudge shows the panels as they looked in 1.2.13.")
        ttk.Combobox(row, state="readonly", width=18, textvariable=self.variables["display_style"],
                     values=tuple(SETTING_CHOICES["display_style"].values())).grid(row=0, column=1, sticky="e")
        feedback = self.card("Control feedback", left)
        self.number(feedback, "feedback_hold", "Value hold (seconds)", "Set to 0 to show control labels only.", .25)
        self.check(feedback, "panel_focus", "Use nearby panels",
                   "While a value changes, the panels beside it show a picture of it.")
        idle = self.card("Idle and standby", left)
        self.check(idle, "screensaver", "Screensaver", "Play the selected pattern when the panels are idle.")
        self.number(idle, "idle_minutes", "Start after (minutes)", "Wait this long after the last panel input.", .25)
        self.number(idle, "standby_minutes", "Blank after (minutes)", "Set to 0 to keep animating while idle.", .5)
        motion = self.card("Panel animation", right)
        row = self.row(motion, "Pattern", "Used at startup and when idle.")
        ttk.Combobox(row, state="readonly", width=18, textvariable=self.variables["screensaver_pattern"],
                     values=tuple(SETTING_CHOICES["screensaver_pattern"].values())).grid(row=0, column=1, sticky="e")
        self.check(motion, "startup_animation", "Startup animation", "Play one pass when Nudge or Resolve connects.")
        self.number(motion, "animation_speed", "Animation speed", "Changes how quickly the pattern moves.", .05)
        self.number(motion, "animation_gap", "Gap pause (frames)", "Extra pause at the wider gaps in travelling patterns.", 1)

    def use_preset(self, preset):
        for key, value in asdict(preset).items():
            if key != "inverted":
                self.set_value(self.motion_group + "." + key, value)

    def set_value(self, key, value):
        if key == "assignments":
            self.assignments = value.copy()
            if self.page == "Assignments":
                self.show_page(self.page)
            self.draft_changed()
            return
        self.variables[key].set(SETTING_CHOICES.get(key, {}).get(value, value))

    def parse(self, key):
        raw = self.variables[key].get()
        expected = self.defaults[key]
        if key in SETTING_CHOICES:
            return next((choice for choice, title in SETTING_CHOICES[key].items() if title == raw), expected)
        if type(expected) is bool:
            return raw
        low, high = settings_limits(key)
        try:
            value = type(expected)(raw)
        except ValueError as error:
            raise ValueError(f"Enter a value from {low:g} to {high:g}.") from error
        if not low <= value <= high:
            raise ValueError(f"Enter a value from {low:g} to {high:g}.")
        return value

    def changes(self):
        dirty = {}
        if self.assignments != self.baseline["assignments"]:
            dirty["assignments"] = self.assignments.copy()
        for key in self.variables:
            try:
                value = self.parse(key)
            except ValueError as error:
                field = key.rsplit(".", 1)[-1].replace("_", " ").capitalize()
                raise ValueError(f"{field} needs a valid number. {error}") from error
            if value != self.baseline[key]:
                dirty[key] = value
        return dirty

    def draft_changed(self, *_):
        self.schedule_chart()
        try:
            dirty = bool(self.changes()) or self.needs_save
        except ValueError:
            dirty = True
        self.apply_button.state(["!disabled" if dirty and not self.pending else "disabled"])
        if not self.pending:
            self.status.configure(text="Unsaved changes" if dirty else "No pending changes")

    def schedule_chart(self):
        if self.chart is not None and self.chart_job is None:
            self.chart_job = self.root.after_idle(self.draw_chart)

    def draw_chart(self):
        self.chart_job = None
        if self.chart is None or not self.chart.winfo_exists():
            return
        chart = self.chart
        try:
            prefix = self.motion_group + "."
            curve = MotionResponse(**{key: self.parse(prefix+key) for key in asdict(MotionResponse())})
        except ValueError:
            return
        width, height = chart.winfo_width(), chart.winfo_height()
        if width < 100 or height < 90:
            return
        for name, preset in PRESETS.items():
            active = replace(curve, inverted=False) == preset
            self.preset_buttons[name].configure(style="Active.TButton" if active else "TButton")
        chart.delete("all")
        rate = [i * 45 for i in range(41)]
        shaped = [(max(0, item - curve.deadzone * 40), item) for item in rate]
        output = [base * response_gain(speed, curve) for base, speed in shaped]
        maximum = max(1900, max(output) * 1.05)
        left, right, top, bottom = 15, width-15, 30, height-30
        scale = (bottom-top) / maximum
        points = [coordinate for i, value in enumerate(output)
                  for coordinate in (left+(right-left)*i/40, bottom-scale*value)]
        chart.create_polygon(left, bottom, *points, right, bottom, fill="#203957", outline="")
        for portion in (0, 0.33, 0.67, 1):
            y = bottom-(bottom-top)*portion
            chart.create_line(left, y, right, y, fill="#32465D")
        chart.create_line(left, bottom, right, bottom-scale*1800, fill="#7D92AD", dash=(4, 3))
        chart.create_line(*points, fill=ACCENT, width=2.5, joinstyle="round")
        font = ("Segoe UI", 9)
        chart.create_text(left, height-15, text="Slow turn", anchor="w", fill=MUTED, font=font)
        chart.create_text(right, height-15, text="Fast turn", anchor="e", fill=MUTED, font=font)
        chart.create_line(left, 15, left+17, 15, fill=ACCENT, width=2)
        chart.create_text(left+24, 15, text="Response", anchor="w", fill=INK, font=font)
        chart.create_line(left+104, 15, left+121, 15, fill="#7D92AD", dash=(4, 3))
        chart.create_text(left+128, 15, text="Linear reference", anchor="w", fill=MUTED, font=font)

    def reset_page(self):
        fields = set()
        motion_groups = set()
        if self.page in self.control:
            app = "resolve" if self.page == "Grading" else "capture"
            motion_groups.update(self.motion_groups(app).values())
            if app == "resolve" and self.ripple:
                fields.add("ripple_fine")
            if self.has_element("kb"):
                fields.add(app + "_fine")
                if app == "resolve":
                    fields.add("wipe_speed")
            if app == "resolve" and self.has_element("mf"):
                fields.update(("mf_color_offset", "offset_speed", "offset_ball_speed"))
        elif self.page == "Edit":
            navigation = "ripple_navigation" if self.ripple else "navigation"
            motion_groups.add(navigation)
            fields.update((navigation + "_spacing", "legacy_clip_at_playhead"))
            if self.ripple or self.has_element("mf"):
                motion_groups.add("jog")
            if sys.platform == "win32" and self.has_element("mf"):
                fields.add("mf_playback_shortcuts")
            if self.ripple:
                fields.add("ripple_reframe_speed")
            if self.has_element("kb") or self.has_element("tk"):
                fields.add("reframe_speed")
        elif self.page == "Assignments":
            group = groups()[self.assignment_choice]
            for index in group.slots:
                self.assignments.pop(group.key(index), None)
            self.show_page(self.page)
            self.draft_changed()
            return
        else:
            fields.update(("display_style", "feedback_hold", "panel_focus", "screensaver", "screensaver_pattern", "startup_animation", "idle_minutes",
                           "standby_minutes", "animation_speed", "animation_gap"))
        for key, value in self.defaults.items():
            if key in fields or key.partition(".")[0] in motion_groups:
                self.set_value(key, value)

    def import_profile(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Settings profile", "*.json")])
        if path:
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                if not isinstance(data, dict) or not data.keys() & asdict(Preferences()).keys():
                    raise ValueError("This file does not contain recognized settings.")
                for key, value in flat_settings(read_settings(data)).items():
                    self.set_value(key, value)
                self.status.configure(text="Profile loaded. Apply to use it.")
            except (OSError, ValueError, RecursionError) as error:
                messagebox.showerror("Import settings", str(error), parent=self.root)

    def export_profile(self):
        try:
            draft = apply_changes(apply_changes(Preferences(), self.baseline), self.changes())
        except ValueError as error:
            messagebox.showerror("Export settings", str(error), parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                            filetypes=[("Settings profile", "*.json")], initialfile="Panel settings.json")
        if path:
            try:
                save_preferences(Path(path), draft)
                self.status.configure(text="Profile exported")
            except OSError as error:
                messagebox.showerror("Export settings", str(error), parent=self.root)

    def apply(self):
        if self.pending:
            return
        try:
            changes = self.changes()
        except ValueError as error:
            messagebox.showerror("Check settings", str(error), parent=self.root)
            return
        if changes or self.needs_save:
            self.pending = True
            self.status.configure(text="Applying…")
            self.draft_changed()
            self.submit(changes, lambda preferences, saved: self.results.put((changes, preferences, saved)))

    def poll(self):
        self.poll_job = None
        if self.exiting.is_set():
            self.close()
            return
        self.refresh_devices()
        try:
            changes, preferences, saved = self.results.get_nowait()
        except Empty:
            pass
        else:
            self.pending = False
            self.needs_save = not saved
            try:
                modified = self.changes()
            except ValueError:
                modified = {**self.variables, "assignments": self.assignments}
            self.baseline = flat_settings(preferences)
            for key, value in self.baseline.items():
                if key not in modified or modified[key] == changes.get(key):
                    self.set_value(key, value)
            self.draft_changed()
            self.status.configure(text=("Mode saved. Restart to switch." if "capture_mode" in changes else "Settings applied")
                                  if saved else "Applied. Could not save to disk.")
        self.poll_job = self.root.after(80, self.poll)

    def close(self):
        if not self.closed:
            self.closed = True
            for job in (self.poll_job, self.chart_job):
                if job is not None:
                    self.root.after_cancel(job)
            self.root.destroy()

    def lift(self):
        if not self.closed:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

"""Linux session controls shared by the desktop tray and the no-host window."""
from dataclasses import dataclass
from pathlib import Path
import os
import time
from threading import Event, Thread

from element_settings import APP_VERSION, SETTING_CHOICES

SPEEDS = dict(enumerate((.1, .25, .5, 1., 2.), 10))
CURSORS = dict(enumerate(SETTING_CHOICES["mf_cursor"], 20))


@dataclass(frozen=True)
class Item:
    id: int
    label: str = ""
    enabled: bool = True
    checked: bool | None = None
    children: tuple = ()


class LinuxTray:
    def __init__(self, session):
        self.session = session
        self.registered = Event()
        self.stopped = Event()
        self.thread = None
        self.context = Event()
        self.dock = None
        self.try_dock = False

    def items(self):
        s = self.session
        p = s.preferences()
        devices = s.devices
        enabled = s.settings_window is None
        rows = [Item(1, s.status, False)]
        if devices:
            names = ["Ripple" if n == "ripple" else n.capitalize()
                     for n in ("bt", "mf", "tk", "kb", "ripple") if n in devices]
            rows.append(Item(2, "Connected · " + " · ".join(names), False))
        rows.extend((Item(3), Item(4, "Settings…")))
        if devices != {"ripple"}:
            rows.append(Item(5, "Screensaver", enabled, p.screensaver))
        if "ripple" not in devices or "mf" in devices:
            modes = SETTING_CHOICES["mf_cursor"]
            rows.extend((
                Item(6, f"Mf cursor ({modes[p.mf_cursor]})", enabled, children=tuple(
                    Item(i, modes[m], enabled, m == p.mf_cursor) for i, m in CURSORS.items())),
                Item(7, "Mf RGB Offset", enabled, p.mf_color_offset),
                Item(8, f"Offset speed ({p.offset_speed:g}×)", enabled, children=tuple(
                    Item(i, f"{speed:g}×", enabled, speed == p.offset_speed) for i, speed in SPEEDS.items())),
            ))
        rows.extend((Item(9), Item(30, "Exit Nudge")))
        return tuple(rows)

    def choose(self, key):
        s = self.session
        if key == 4:
            s.open_settings.set()
        elif key == 30:
            s.exiting.set()
        elif any(item.id == key and item.enabled for row in self.items() for item in (row, *row.children)):
            if key in (5, 7):
                name = "screensaver" if key == 5 else "mf_color_offset"
                s.commands.put((name, not getattr(s.preferences(), name)))
            elif key in SPEEDS:
                s.commands.put(("offset_speed", SPEEDS[key]))
            elif key in CURSORS:
                s.commands.put(("mf_cursor", CURSORS[key]))

    def start(self):
        self.try_dock = os.environ.get("XDG_SESSION_TYPE") == "x11"
        self.wait_until = time.monotonic() + 1
        def run():
            import asyncio
            try:
                from element_linux_notifier import serve
                asyncio.run(serve(self))
            except Exception as error:
                print(f"Nudge tray unavailable: {error}", flush=True)
            finally:
                self.registered.clear()
        self.thread = Thread(target=run, daemon=True, name="Nudge tray")
        self.thread.start()

    def close(self):
        self.stopped.set()
        if self.dock:
            self.dock.close()
            self.dock = None
        if self.thread:
            self.thread.join(timeout=1.5)

    def present(self, root=None):
        if self.registered.is_set():
            if self.dock:
                self.dock.close()
                self.dock = None
            return True
        if not self.try_dock or time.monotonic() < self.wait_until:
            return False
        try:
            if not self.dock:
                from element_linux_xtray import Dock
                self.dock = Dock()
            return self.dock.poll(self, root)
        except Exception as error:
            print(f"Nudge X11 tray unavailable: {error}", flush=True)
            self.try_dock = False
            if self.dock:
                self.dock.close()
                self.dock = None
            return False

    def build(self, menu):
        import tkinter as tk
        def build(menu, items):
            for item in items:
                if not item.label:
                    menu.add_separator()
                elif item.children:
                    sub = tk.Menu(menu, tearoff=False)
                    build(sub, item.children)
                    menu.add_cascade(label=item.label, menu=sub)
                else:
                    label = ("✓  " if item.checked else "") + item.label
                    menu.add_command(label=label, state="normal" if item.enabled else "disabled",
                                     command=lambda k=item.id: self.choose(k))
        build(menu, self.items())

    def popup(self, parent=None):
        import tkinter as tk
        self.context.clear()
        root = parent or tk.Tk()
        if not parent:
            root.withdraw()
        menu = tk.Menu(root, tearoff=False)
        self.build(menu)
        def dismiss(event):
            if event.widget == menu:
                menu.after_idle(menu.destroy)
        menu.bind("<Unmap>", dismiss)
        job = None
        def check():
            nonlocal job
            if self.session.exiting.is_set() or self.session.open_settings.is_set():
                menu.unpost()
            else:
                job = root.after(100, check)
        try:
            menu.tk_popup(*root.winfo_pointerxy())
            if not parent:
                check()
                root.wait_window(menu)
        finally:
            if not parent:
                if job:
                    root.after_cancel(job)
                root.destroy()

    def fallback(self, requested):
        """Keep desktop launches reachable when there is no notification area."""
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk(className="Nudge")
        root.title("Nudge")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.session.exiting.set)
        logo = tk.PhotoImage(master=root, file=str(Path(__file__).parent / "docs/nudge-logo.png"))
        root.iconphoto(True, logo)
        icon = logo.subsample(max(1, logo.width() // 40))
        box = ttk.Frame(root, padding=14)
        box.pack()
        ttk.Label(box, image=icon).grid(row=0, column=0, rowspan=2, padx=(0, 12))
        ttk.Label(box, text=f"Nudge  {APP_VERSION}").grid(row=0, column=1, columnspan=2, sticky="w")
        status = ttk.Label(box)
        status.grid(row=1, column=1, columnspan=2, sticky="w")
        ttk.Button(box, text="Settings…", command=lambda: self.choose(4)).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        button = ttk.Menubutton(box, text="Menu")
        button.grid(row=2, column=2, padx=(6, 0), pady=(14, 0))
        menu = tk.Menu(button, tearoff=False)
        def rebuild():
            for child in menu.winfo_children():
                child.destroy()
            menu.delete(0, "end")
            self.build(menu)
        menu.configure(postcommand=rebuild)
        button.configure(menu=menu)
        def poll():
            if requested():
                self.session.open_settings.set()
            if self.session.exiting.is_set() or self.present(root) or self.session.open_settings.is_set():
                root.destroy()
                return
            status.configure(text=self.session.status)
            root.after(100, poll)
        poll()
        root.mainloop()

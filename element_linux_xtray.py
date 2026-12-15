"""Classic X11 tray docking. Called only on the Linux UI thread."""
from pathlib import Path
import time

from Xlib import X, display
from Xlib.protocol import event


class Dock:
    def __init__(self):
        self.d = display.Display()
        self.screen = self.d.screen()
        self.selection = self.d.intern_atom(f"_NET_SYSTEM_TRAY_S{self.d.get_default_screen()}")
        self.window = None
        self.owner = None
        self.last_check = 0
        self.docked = False
        self.pixels = {}

    def close(self):
        self.d.close()

    def create(self, owner):
        self.window = w = self.screen.root.create_window(
            0, 0, 24, 24, 0, self.screen.root_depth, X.InputOutput, X.CopyFromParent,
            background_pixel=0x0b0d10, event_mask=X.ExposureMask | X.StructureNotifyMask | X.ButtonReleaseMask)
        w.set_wm_name("Nudge")
        w.set_wm_class("nudge-element", "Nudge")
        embed = self.d.intern_atom("_XEMBED_INFO")
        w.change_property(embed, embed, 32, [0, 1])
        owner.send_event(event.ClientMessage(window=owner, client_type=self.d.intern_atom("_NET_SYSTEM_TRAY_OPCODE"),
                                             data=(32, [X.CurrentTime, 0, w.id, 0, 0])))
        self.d.flush()

    def paint(self, root):
        import tkinter as tk
        g = self.window.get_geometry()
        size = min(g.width, g.height, 96)
        if not size:
            return
        if size not in self.pixels:
            temp = root is None
            if temp:
                root = tk.Tk()
                root.withdraw()
            try:
                logo = tk.PhotoImage(master=root, file=str(Path(__file__).parent / "docs/nudge-logo.png"))
                samples = [min(logo.width()-1, int((i+.5)*logo.width()/size)) for i in range(size)]
                pixels = bytearray()
                for y in samples:
                    for x in samples:
                        r, g1, b = logo.get(x, y)
                        pixels.extend((b, g1, r, 0))
                if len(self.pixels) >= 4:
                    self.pixels.clear()
                self.pixels[size] = bytes(pixels)
            finally:
                if temp:
                    root.destroy()
        gc = self.window.create_gc()
        try:
            self.window.put_image(gc, (g.width-size)//2, (g.height-size)//2, size, size,
                                  X.ZPixmap, self.screen.root_depth, 0, self.pixels[size])
            self.d.flush()
        finally:
            gc.free()

    def poll(self, tray, root):
        now = time.monotonic()
        if now - self.last_check > 1:
            self.last_check = now
            owner = self.d.get_selection_owner(self.selection)
            if owner != self.owner:
                if self.window:
                    self.window.destroy()
                self.window = None
                self.docked = False
                self.owner = owner
                if owner:
                    self.create(owner)
        redraw = False
        while self.d.pending_events():
            ev = self.d.next_event()
            if not self.window or ev.window != self.window:
                continue
            if ev.type == X.DestroyNotify:
                self.window = self.owner = None
                self.docked = False
            elif ev.type == X.ReparentNotify:
                self.docked = ev.parent != self.screen.root
                redraw = True
            elif ev.type in (X.Expose, X.ConfigureNotify):
                redraw = True
            elif ev.type == X.ButtonRelease and self.docked:
                if ev.detail == 1:
                    tray.choose(4)
                elif ev.detail == 3:
                    tray.context.set()
        if redraw and self.window and self.docked:
            self.paint(root)
        return self.docked

"""Send stock Resolve transport shortcuts to a verified X11 or XWayland window."""

from element_linux_focus import resolve_executable, verified_project


KEYS = {ord("J"): "j", ord("K"): "k", ord("L"): "l"}


class X11Transport:
    def __init__(self):
        from Xlib import X, XK, Xatom, display, error
        from Xlib.protocol import event

        self.X, self.XK, self.atom, self.event = X, XK, Xatom, event
        self.errors = (error.XError, error.DisplayError, error.ConnectionClosedError, OSError, UnicodeError)
        try:
            self.display = display.Display()
        except self.errors as exc:
            raise OSError("Resolve transport could not open the X11 display") from exc
        self.root = self.display.screen().root
        self.executable = resolve_executable()
        self.atoms = {name: self.display.intern_atom(name) for name in
                      ("_NET_WM_PID", "_NET_WM_NAME", "UTF8_STRING")}

    def close(self):
        self.display.close()

    def property(self, window, name, kind):
        data = window.get_full_property(self.atoms[name], kind)
        return () if data is None else data.value

    def target(self, project):
        return self.belongs(self.display.get_input_focus().focus, project)

    def belongs(self, focus, project):
        window = focus
        for _ in range(32):
            if not hasattr(window, "id") or window == self.root or window.get_wm_transient_for():
                return None
            owners = self.property(window, "_NET_WM_PID", self.atom.CARDINAL)
            if owners:
                # The nearest X11 owner must be this project. A Wayland project
                # has a compositor UUID instead of an X11 window number.
                title = self.property(window, "_NET_WM_NAME", self.atoms["UTF8_STRING"])
                if (list(owners) != [project.process_id] or not isinstance(title, bytes)
                        or title.decode("utf-8") != project.title
                        or (isinstance(project.handle, int) and window.id != project.handle)):
                    return None
                if verified_project(window.id, project.process_id, project.title, self.executable):
                    return focus
                return None
            window = window.query_tree().parent
        return None

    def playback_key(self, project, key, current_project):
        if project is None or key not in KEYS or current_project() != project:
            return False
        try:
            target = self.target(project)
            detail = self.display.keysym_to_keycode(self.XK.string_to_keysym(KEYS[key]))
            pointer = self.root.query_pointer()
            modifiers = self.X.ShiftMask | self.X.ControlMask | self.X.Mod1Mask | self.X.Mod4Mask
            if target is None or not detail or pointer.mask & modifiers or current_project() != project:
                return False
            if self.display.get_input_focus().focus != target:
                return False
            fields = dict(window=target, root=self.root, child=self.X.NONE, time=self.X.CurrentTime,
                          root_x=0, root_y=0, event_x=0, event_y=0, state=0, same_screen=1, detail=detail)
            target.send_event(self.event.KeyPress(**fields), event_mask=self.X.KeyPressMask)
            target.send_event(self.event.KeyRelease(**fields), event_mask=self.X.KeyReleaseMask)
            self.display.flush()
            return True
        except self.errors:
            return False

    def owns_focus(self, project):
        try:
            return self.target(project) is not None
        except self.errors:
            return False

    def adjust_at(self, project, bounds, pixels, valid):
        """Adjust a field whose live AT-SPI bounds were verified by the caller."""
        return self.pointer_action(project, bounds, pixels, 2 if pixels is None else 1, valid)

    def click_at(self, project, bounds, valid):
        return self.pointer_action(project, bounds, None, 1, valid)

    def pointer_action(self, project, bounds, pixels, clicks, valid):
        from Xlib.ext import xtest

        try:
            target = self.target(project)
            if target is None or not self.display.has_extension("XTEST"):
                return False
            surface = target
            for _ in range(32):
                parent = surface.query_tree().parent
                if parent == self.root:
                    break
                surface = parent
            else:
                return False
            x, y, width, height = bounds
            if width <= 0 or height <= 0 or any(not isinstance(n, int) for n in bounds):
                return False
            start = x + width // 2, y + height // 2
            end = start[0] + (pixels or 0), start[1]
            if any(self.root.translate_coords(self.root, *point).child != surface for point in (start, end)):
                return False
            pointer = self.root.query_pointer()
            held = (self.X.ShiftMask | self.X.ControlMask | self.X.Mod1Mask | self.X.Mod4Mask
                    | self.X.Button1Mask | self.X.Button2Mask | self.X.Button3Mask
                    | self.X.Button4Mask | self.X.Button5Mask)
            if pointer.mask & held or not valid() or self.display.get_input_focus().focus != target:
                return False

            def move(point):
                xtest.fake_input(self.display, self.X.MotionNotify, root=self.root, x=point[0], y=point[1])

            try:
                move(start)
                for _ in range(clicks):
                    xtest.fake_input(self.display, self.X.ButtonPress, detail=1)
                    if pixels:
                        move(end)
                    xtest.fake_input(self.display, self.X.ButtonRelease, detail=1)
            finally:
                move((pointer.root_x, pointer.root_y))
                self.display.flush()
            return True
        except self.errors:
            return False

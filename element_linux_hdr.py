"""Black Offset through the visible Resolve HDR field on the Linux accessibility bus."""

from collections import deque
from decimal import Decimal, InvalidOperation
import time


ROOT = "/org/a11y/atspi/accessible/root"
REGISTRY = ("org.a11y.atspi.Registry", ROOT)
ACCESSIBLE = "org.a11y.atspi.Accessible"
VALUE = "org.a11y.atspi.Value"
COMPONENT = "org.a11y.atspi.Component"
LABELS = frozenset({"blk/offset", "b/ofs", "black offset"})
SHOWING_VISIBLE = (1 << 25) | (1 << 30)


class AccessibilityUnavailable(OSError):
    pass


def number(text):
    try:
        value = Decimal(str(text).strip())
        return value if value.is_finite() else None
    except InvalidOperation:
        return None


class LinuxBlackOffset:
    def __init__(self):
        self.bus = None
        self.cached_project = self.cached_field = None
        self.pointer = None

    def connect(self):
        from jeepney import DBusAddress, MessageType, new_method_call
        from jeepney.io.blocking import open_dbus_connection

        self.address, self.method, self.success = DBusAddress, new_method_call, MessageType.method_return
        with open_dbus_connection(bus="SESSION") as session:
            service = DBusAddress("/org/a11y/bus", bus_name="org.a11y.Bus", interface="org.a11y.Bus")
            reply = session.send_and_get_reply(new_method_call(service, "GetAddress"), timeout=0.15)
            if reply.header.message_type != self.success or not reply.body:
                raise AccessibilityUnavailable
            self.bus = open_dbus_connection(bus=reply.body[0])

    def close(self):
        if self.bus is not None:
            self.bus.close()
            self.bus = None
        if self.pointer is not None:
            self.pointer.close()
            self.pointer = None
        self.cached_project = self.cached_field = None

    def call(self, ref, interface, method, signature="", body=(), *, timeout=0.08):
        address = self.address(ref[1], bus_name=ref[0], interface=interface)
        reply = self.bus.send_and_get_reply(self.method(address, method, signature, body), timeout=timeout)
        if reply.header.message_type != self.success:
            return ()
        return reply.body

    def children(self, ref):
        body = self.call(ref, ACCESSIBLE, "GetChildren")
        return tuple(tuple(child) for child in body[0] if child[0] == ref[0] or ref == REGISTRY) if body else ()

    def property(self, ref, interface, name):
        body = self.call(ref, "org.freedesktop.DBus.Properties", "Get", "ss", (interface, name))
        return body[0][1] if body else None

    def visible(self, ref):
        body = self.call(ref, ACCESSIBLE, "GetState")
        return bool(body and body[0] and body[0][0] & SHOWING_VISIBLE == SHOWING_VISIBLE)

    def find_field(self, project, deadline, valid):
        dbus = ("org.freedesktop.DBus", "/org/freedesktop/DBus")
        windows = []
        for app in self.children(REGISTRY):
            pid = self.call(dbus, "org.freedesktop.DBus", "GetConnectionUnixProcessID", "s", (app[0],))
            if pid and pid[0] == project.process_id:
                windows.extend(child for child in self.children(app)
                               if self.property(child, ACCESSIBLE, "Name") == project.title and self.visible(child))
        if len(windows) != 1:
            return None

        pending = deque((item, windows[0]) for item in self.children(windows[0]))
        visited = set()
        while pending and len(visited) < 1200 and time.monotonic() < deadline and valid():
            item, parent = pending.popleft()
            if item in visited or not self.visible(item):
                continue
            visited.add(item)
            label = self.property(item, ACCESSIBLE, "Name")
            if isinstance(label, str) and label.casefold().strip() in LABELS:
                candidates = []
                for child in self.children(parent):
                    if child == item or not self.visible(child):
                        continue
                    if number(self.property(child, VALUE, "CurrentValue")) is not None:
                        candidates.append((child, True))
                        continue
                    for entry in (child, *self.children(child)):
                        if self.visible(entry) and number(self.property(entry, ACCESSIBLE, "Name")) is not None:
                            candidates.append((entry, False))
                if len(candidates) == 1:
                    return item, *candidates[0]
            pending.extend((child, item) for child in self.children(item))
        return None

    def sample(self, field, writable):
        return number(self.property(field, VALUE, "CurrentValue") if writable
                      else self.property(field, ACCESSIBLE, "Name"))

    def adjust(self, adjustment, valid):
        project = adjustment.project
        deadline = adjustment.deadline
        try:
            if not valid() or time.monotonic() >= deadline:
                return None, "Turn again"
            if self.bus is None:
                self.connect()
            if project != self.cached_project:
                self.cached_project, self.cached_field = project, None
            if self.cached_field is None:
                # Discovery is read-only and can give the next gesture a cached
                # field. The initiating gesture still has the normal write expiry.
                self.cached_field = self.find_field(project, time.monotonic() + 0.8, valid)
            if self.cached_field is None:
                return None, "Open HDR"
            label, field, writable = self.cached_field
            if (not self.visible(label) or not self.visible(field)
                    or (self.property(label, ACCESSIBLE, "Name") or "").casefold().strip() not in LABELS):
                self.cached_field = None
                return None, "Open HDR"
            before = self.sample(field, writable)
            if before is None:
                return None, "Read only"
            if adjustment.movement is None and before == 0:
                return before, ""
            if not valid() or not self.visible(field) or time.monotonic() >= deadline:
                return None, "Turn again"
            if self.pointer is None:
                from element_linux_transport import X11Transport
                self.pointer = X11Transport()
            if self.pointer.target(project) is None:
                return None, "Unavailable"
            if writable:
                low = number(self.property(field, VALUE, "MinimumValue"))
                high = number(self.property(field, VALUE, "MaximumValue"))
                if low is None or high is None or not low <= before <= high:
                    return None, "Read only"
                if adjustment.movement is None and not low <= 0 <= high:
                    return None, "Read only"
                target = Decimal(0) if adjustment.movement is None else max(
                    low, min(high, before + Decimal(str(adjustment.movement)) / 1000))
                if target == before:
                    return before, ""
                if not valid() or time.monotonic() >= deadline or self.pointer.target(project) is None:
                    return None, "Turn again"
                self.call(field, "org.freedesktop.DBus.Properties", "Set", "ssv",
                          (VALUE, "CurrentValue", ("d", float(target))))
            else:
                target = label if adjustment.movement is None else field
                extents = self.call(target, COMPONENT, "GetExtents", "u", (0,))
                pixels = None if adjustment.movement is None else max(-96, min(96, round(adjustment.movement)))
                if (not extents or len(extents[0]) != 4 or pixels == 0
                        or not self.pointer.adjust_at(project, extents[0], pixels,
                                                      lambda: valid() and time.monotonic() < deadline)):
                    return None, "Read only"
            for _ in range(5):
                if not valid() or not self.visible(field):
                    break
                after = self.sample(field, writable)
                if after is not None and (after == 0 if adjustment.movement is None else after != before):
                    return after, ""
                time.sleep(0.012)
            return None, "No change"
        except (ImportError, OSError, EOFError, TimeoutError, ValueError, TypeError, KeyError):
            self.close()
            return None, "Unavailable"

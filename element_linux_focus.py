"""Identify the active Resolve project using the desktop's own window manager."""

import os
from pathlib import Path
import socket

from element_focus import ProjectWindow, is_project_caption


def desktop_backend(env):
    kind = env.get("XDG_SESSION_TYPE", "").lower()
    if kind == "wayland" or env.get("WAYLAND_DISPLAY"):
        if "KDE" in env.get("XDG_CURRENT_DESKTOP", "").upper().split(":"):
            return "kwin"
        return None
    if kind == "x11" and env.get("DISPLAY"):
        return "x11"
    return None


def resolve_executable():
    path = Path(os.environ.get("NUDGE_RESOLVE_BIN", "/opt/resolve/bin/resolve"))
    if not path.is_absolute() or path.name != "resolve":
        raise ValueError("NUDGE_RESOLVE_BIN must be the full path to the Resolve executable named resolve")
    return path.resolve()


def _protected_owner(executable, pid=None, *, inode=None, single=False):
    """Optional read-only proof for non-dumpable Studio processes on Linux."""
    import json
    import struct
    try:
        uid = os.getuid()
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
            client.settimeout(.12)
            client.connect("\0nudge-verify-" + str(uid))
            if struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != 0:
                return None
            owner, user, path, start, alone, sockets = json.loads(client.recv(8192))
        if (type(owner) is not int or owner < 2 or user != uid or path != str(executable)
                or (pid is not None and owner != pid) or (single and alone is not True)
                or (inode is not None and (not isinstance(sockets, list) or inode not in sockets))):
            return None
        stat = (Path("/proc") / str(owner) / "stat").read_text()
        if stat.rsplit(")", 1)[1].split()[19] == start:
            return owner
    except (OSError, ValueError, TypeError, IndexError, AttributeError, struct.error):
        pass
    return None


def resolve_peer(connection, proc=Path("/proc")):
    """Match the client's end of this IPv4 loopback connection to the Resolve process."""
    client_addr, client_port = connection.getpeername()
    server_addr, server_port = connection.getsockname()
    if client_addr != "127.0.0.1" or server_addr != client_addr:
        return None
    ipv4 = socket.inet_aton(client_addr)[::-1].hex().upper()
    # Qt may use an IPv4-mapped IPv6 socket to connect to the IPv4 listener.
    tables = (("tcp", ipv4), ("tcp6", "0000000000000000FFFF0000" + ipv4))
    try:
        inodes = []
        for table, address in tables:
            endpoints = [f"{address}:{port:04X}" for port in (client_port, server_port)]
            try:
                lines = (proc / "net" / table).read_text().splitlines()[1:]
            except FileNotFoundError:
                continue
            for line in lines:
                row = line.split()
                if (len(row) >= 10 and row[1:3] == endpoints and row[3] == "01"
                        and row[7] == str(os.getuid())):
                    inodes.append(row[9])
        if len(inodes) != 1 or inodes[0] == "0":
            return None
        target = f"socket:[{inodes[0]}]"
        expected = resolve_executable()
        with os.scandir(proc) as entries:
            for entry in entries:
                if not entry.name.isdecimal():
                    continue
                try:
                    if os.readlink(entry.path + "/exe") != str(expected):
                        continue
                    with os.scandir(entry.path + "/fd") as descriptors:
                        for fd in descriptors:
                            try:
                                if os.readlink(fd.path) == target:
                                    return int(entry.name)
                            except FileNotFoundError:
                                continue
                except OSError:
                    continue
        if proc == Path("/proc") and server_port == 20323:
            return _protected_owner(expected, inode=inodes[0])
    except OSError:
        pass
    return None


def verified_project(handle, pid, title, executable, proc=Path("/proc")):
    if not handle or type(pid) is not int or pid <= 0 or not isinstance(title, str) or not is_project_caption(title):
        return None
    try:
        if (proc / str(pid) / "exe").readlink() != executable:
            return None
    except PermissionError:
        if proc != Path("/proc") or _protected_owner(executable, pid) != pid:
            return None
    except OSError:
        return None
    return ProjectWindow(handle, pid, title)


def windows_for_peer(connection, windows):
    from functools import partial
    pid = resolve_peer(connection)
    if pid is None:
        return None

    def current(probe):
        project = probe()
        return project if project is not None and project.process_id == pid else None

    return tuple(partial(current, probe) for probe in windows)


def only_resolve_process(project, proc=Path("/proc")):
    """Local scripting cannot select a PID. Refuse ambiguous Resolve sessions."""
    expected = str(resolve_executable())
    target = str(project.process_id)
    try:
        try:
            if os.readlink(proc / target / "exe") != expected:
                return False
        except PermissionError:
            return (proc == Path("/proc") and
                    _protected_owner(expected, project.process_id, single=True) == project.process_id)
        with os.scandir(proc) as entries:
            for process in entries:
                if process.name == target or not process.name.isdecimal():
                    continue
                try:
                    executable = os.readlink(process.path + "/exe")
                except OSError:
                    executable = None
                if executable is not None and executable.rsplit("/", 1)[-1] not in ("resolve", "resolve (deleted)"):
                    continue
                try:
                    with open(process.path + "/comm") as name:
                        command = name.read().strip()
                    if executable == expected and command == "resolve monitor":
                        # Resolve forks its monitor from the same binary. A monitor
                        # for another process still makes the scripting target ambiguous.
                        with open(process.path + "/status") as status:
                            if any(line.startswith("PPid:") and line.split()[1:] == [target] for line in status):
                                continue
                    if executable is not None or command in ("resolve", "resolve monitor"):
                        return False
                except FileNotFoundError:
                    continue
    except OSError:
        return False
    return True


class ScreenLock:
    """Query the desktop locker even when an X11 keyboard grab leaves window focus unchanged."""
    def __init__(self):
        try:
            from jeepney import DBusAddress, new_method_call, MessageType
            from jeepney.io.blocking import open_dbus_connection
        except ImportError as error:
            raise OSError("X11 requires jeepney to verify the desktop lock") from error
        try:
            self.bus = open_dbus_connection(bus="SESSION")
        except (KeyError, ValueError, OSError) as error:
            raise OSError("Cannot reach the X11 desktop's session bus") from error
        self.reply_type = MessageType.method_return
        self.queries = []
        for service, path in (("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver"),
                              ("org.freedesktop.ScreenSaver", "/ScreenSaver")):
            self.queries.append(new_method_call(DBusAddress(path, bus_name=service, interface=service),
                                                "GetActive"))
        self.query = None

    def unlocked(self):
        try:
            for query in ([self.query] if self.query else self.queries):
                reply = self.bus.send_and_get_reply(query, timeout=0.1)
                if reply.header.message_type == self.reply_type and len(reply.body) == 1:
                    self.query = query
                    return reply.body[0] is False
        except (EOFError, OSError, TimeoutError):
            pass
        self.query = None
        return False

    def close(self):
        self.bus.close()


def project_type(atoms, kind, transient):
    # Qt can prefix the normal type with the KDE decoration override on
    # Studio's main window. Never admit dialogs that also advertise NORMAL.
    normal = atoms["_NET_WM_WINDOW_TYPE_NORMAL"]
    override = atoms["_KDE_NET_WM_WINDOW_TYPE_OVERRIDE"]
    return not transient and tuple(kind) in ((normal,), (override, normal))


class X11Project:
    def __init__(self):
        try:
            from Xlib import Xatom, display, error
            from Xlib.protocol import request
        except ImportError as exc:
            raise OSError("X11 requires python-xlib for the Python running Nudge") from exc
        self.errors = (error.XError, error.ConnectionClosedError, OSError, UnicodeError, ValueError)
        try:
            self.display = display.Display()
        except (error.DisplayError, OSError) as exc:
            raise OSError(f"Cannot open the X11 desktop: {exc}") from exc
        self.root = self.display.screen().root
        self.atom = Xatom
        self.request = request
        self.atoms = {key: self.display.intern_atom(key) for key in
                      ("_NET_ACTIVE_WINDOW", "_NET_WM_PID", "_NET_WM_NAME", "UTF8_STRING",
                       "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_NORMAL", "_NET_SHOWING_DESKTOP",
                       "_KDE_NET_WM_WINDOW_TYPE_OVERRIDE", "WM_TRANSIENT_FOR")}
        self.executable = resolve_executable()
        try:
            self.locker = ScreenLock()
        except BaseException:
            self.display.close()
            raise

    def property(self, window, name, kind):
        data = window.get_full_property(self.atoms[name], kind)
        return () if data is None else data.value

    def request_property(self, window, name, kind):
        return self.request.GetProperty(window.display, defer=True, window=window.id, delete=False,
                                        property=self.atoms[name], type=kind, long_offset=0, long_length=64)

    def property_value(self, window, name, kind, query):
        query.reply()
        if query.property_type != kind:
            return ()
        return self.property(window, name, kind) if query.bytes_after else query.value[1]

    def active_id(self):
        value = self.property(self.root, "_NET_ACTIVE_WINDOW", self.atom.WINDOW)
        return value[0] if len(value) == 1 else 0

    def __call__(self):
        try:
            active = self.request_property(self.root, "_NET_ACTIVE_WINDOW", self.atom.WINDOW)
            hiding = self.request_property(self.root, "_NET_SHOWING_DESKTOP", self.atom.CARDINAL)
            active_ids = self.property_value(self.root, "_NET_ACTIVE_WINDOW", self.atom.WINDOW, active)
            shown = self.property_value(self.root, "_NET_SHOWING_DESKTOP", self.atom.CARDINAL, hiding)
            if len(active_ids) != 1 or not active_ids[0] or any(shown):
                return None
            handle = active_ids[0]
            window = self.display.create_resource_object("window", handle)
            fields = (("_NET_WM_WINDOW_TYPE", self.atom.ATOM), ("WM_TRANSIENT_FOR", self.atom.WINDOW),
                      ("_NET_WM_PID", self.atom.CARDINAL), ("_NET_WM_NAME", self.atoms["UTF8_STRING"]))
            pending = [self.request_property(window, name, kind) for name, kind in fields]
            focus_query = self.request.GetInputFocus(window.display, defer=True)
            kind, transient, pid, title = (self.property_value(window, name, kind, query)
                                          for (name, kind), query in zip(fields, pending))
            focus_query.reply()
            if not project_type(self.atoms, kind, transient):
                return None
            focus = focus_query.focus
            # A dialog or locker can have input while the WM still names the project active.
            for _ in range(32):
                if not hasattr(focus, "id") or focus == self.root:
                    return None
                if focus.id == handle:
                    break
                focus = focus.query_tree().parent
            else:
                return None
            if len(pid) == 1 and isinstance(title, bytes):
                project = verified_project(handle, int(pid[0]), title.decode("utf-8"), self.executable)
                if project and self.locker.unlocked() and self.active_id() == handle:
                    return project
        except self.errors:
            pass
        return None

    def close(self):
        self.locker.close()
        self.display.close()


def project_window():
    backend = desktop_backend(os.environ)
    if backend == "kwin":
        from element_linux_kwin import KWinProject
        return KWinProject()
    if backend == "x11":
        return X11Project()
    raise OSError("Live control needs an X11 session or KDE Plasma 6 on Wayland")

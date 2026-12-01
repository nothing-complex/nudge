"""Managed Capture One and unmanaged Resolve clients on one local Tangent endpoint."""

import ctypes as ct
from ctypes import wintypes as wt
import math
import select
import socket
import struct

from element_hid import bind
from tangent_native import MAX_FRAME, PANELS, WORD, Command, TangentConnection, announcement, frame, words


RESOLVE_APP = b"DaVinci Resolve"
CAPTURE_ONE_APP = b"Capture One"
SOCKET_TIMEOUT = 0.04
HANDSHAKE_TIMEOUT = 2.0
MAX_PENDING = 4
MAX_CAPTURE_ONE_CLIENTS = 4
TCP_ROW = struct.Struct("=6I")
LOOPBACK, = struct.unpack("=I", socket.inet_aton("127.0.0.1"))
PARAMETER_VALUE = struct.Struct(">IfI")
FLOAT = struct.Struct(">f")


class WindowsLoopbackClients:
    def __init__(self):
        self.read_table = bind(ct.WinDLL("iphlpapi"), "GetExtendedTcpTable", wt.DWORD, ct.c_void_p,
                               ct.POINTER(wt.DWORD), wt.BOOL, wt.ULONG, ct.c_int, wt.ULONG)

    def __call__(self, connection):
        server = connection.getsockname()
        client = connection.getpeername()
        if client[0] != "127.0.0.1" or server[0] != "127.0.0.1":
            return None
        size = wt.DWORD()
        # TCP_TABLE_OWNER_PID_CONNECTIONS, excluding listening rows.
        if self.read_table(None, ct.byref(size), False, socket.AF_INET, 4, 0) != 122:
            return None
        for _ in range(2):
            if not 4 <= size.value <= 4 * 1024 * 1024:
                return None
            data = ct.create_string_buffer(size.value)
            status = self.read_table(data, ct.byref(size), False, socket.AF_INET, 4, 0)
            if status != 122:
                break
        if status != 0 or size.value < 4:
            return None
        count, = struct.unpack_from("=I", data)
        if count > (size.value - 4) // TCP_ROW.size:
            return None
        for index in range(count):
            state, local, local_port, remote, remote_port, pid = TCP_ROW.unpack_from(data, 4 + index * TCP_ROW.size)
            if (state == 5 and local == remote == LOOPBACK and socket.ntohs(local_port & 0xFFFF) == client[1]
                    and socket.ntohs(remote_port & 0xFFFF) == server[1]):
                return pid
        return None


class ManagedCaptureOne(TangentConnection):
    def __init__(self, connection, pid):
        super().__init__(connection, announce=False, timeout=SOCKET_TIMEOUT)
        self.pid = pid
        self.connected = frozenset()
        self.generation = 0
        self.sequence = 0
        self.values = {}
        self.requested = set()

    def forget_values(self):
        self.values.clear()
        self.requested.clear()

    def invalidate(self):
        self.generation += 1
        self.forget_values()

    def set_connected(self, modules):
        connected = frozenset(modules)
        if connected != self.connected:
            self.connected = connected
            self.send_panel_states()

    def send_panel_states(self):
        if self.ready:
            self.send(*(words(0x35, panel.panel_id, int(name in self.connected)) for name, panel in PANELS.items()))

    def handle(self, body):
        command = Command(body)
        while command.offset < len(body):
            operation = command.integer()
            if operation == 0x81:
                registration = tuple(command.string() for _ in range(3))
                if registration[0] != CAPTURE_ONE_APP:
                    raise ValueError("Unexpected managed Tangent app")
                self.registration = registration
                self.invalidate()
                self.send_panel_states()
            elif operation == 0x82:
                parameter, value, at_default = PARAMETER_VALUE.unpack(command.take(PARAMETER_VALUE.size))
                # The Boolean marks the default value. It is not an availability flag.
                if self.ready and parameter in self.requested and at_default in (0, 1):
                    self.sequence += 1
                    self.values[parameter] = (value if math.isfinite(value) else None, self.sequence)
            elif operation == 0x83:
                command.integer()
                command.string()
                command.integer()
            elif operation == 0x84:
                self.invalidate()
            elif operation == 0x85:
                command.integer()
                self.invalidate()
            elif operation == 0x86:
                count = command.integer()
                for _ in range(count):
                    command.integer()
                    command.string()
            elif operation == 0xA2:
                command.integer()
                command.string()
            elif operation in (0xA3, 0xA4):
                command.take(8)
            elif operation == 0xA5:
                self.send_panel_states()
            else:
                # Unknown commands have no standalone length. The next frame remains usable.
                return

    def read_values(self, parameters):
        parameters = tuple(parameters)
        self.requested.update(parameters)
        self.send(*(words(0x04, parameter) for parameter in parameters))

    def apply(self, commands):
        bodies = []
        for kind, identifier, delta in commands:
            if kind == "change":
                bodies.append(words(0x02, identifier) + FLOAT.pack(delta))
            elif kind == "reset":
                bodies.append(words(0x03, identifier))
            elif kind == "action":
                bodies.extend((words(0x08, identifier), words(0x0B, identifier)))
        self.send(*bodies)


class CaptureOneHub:
    """Classify local clients before giving either route access to panel activity."""

    def __init__(self, listener, *, owner=None, log=None):
        self.listener = listener
        self.listener.setblocking(False)
        self.owner = owner if owner is not None else WindowsLoopbackClients()
        self.log = log
        self.pending = {}
        self.capture_one_clients = {}
        self.resolve = None
        self.resolve_active = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for connection in self.pending:
            connection.close()
        if self.resolve is not None:
            self.resolve.close()
        for pid in tuple(self.capture_one_clients):
            self.drop_capture_one(pid)

    def take_resolve(self):
        connection, self.resolve = self.resolve, None
        return connection

    def drop_capture_one(self, pid):
        peer = self.capture_one_clients.pop(pid, None)
        if peer is not None:
            peer.connection.close()

    def poll(self, now, modules):
        for pid, peer in tuple(self.capture_one_clients.items()):
            try:
                if not peer.poll():
                    self.drop_capture_one(pid)
                else:
                    peer.set_connected(modules)
            except (OSError, ValueError) as error:
                self.drop_capture_one(pid)
                if self.log:
                    self.log(f"Capture One Tangent session ended: {error}")
        for _ in range(MAX_PENDING):
            try:
                connection, _ = self.listener.accept()
            except BlockingIOError:
                break
            if len(self.pending) >= MAX_PENDING:
                connection.close()
                break
            try:
                connection.settimeout(SOCKET_TIMEOUT)
                connection.sendall(frame(announcement()))
            except OSError:
                connection.close()
                continue
            self.pending[connection] = now + HANDSHAKE_TIMEOUT
        for connection, deadline in tuple(self.pending.items()):
            try:
                if now < deadline:
                    if self.classify(connection, modules):
                        del self.pending[connection]
                    continue
            except (OSError, ValueError):
                pass
            del self.pending[connection]
            connection.close()

    def classify(self, connection, modules):
        if not select.select([connection], [], [], 0)[0]:
            return False
        packet = connection.recv(MAX_FRAME + WORD.size, socket.MSG_PEEK)
        if not packet:
            raise ValueError("Client disconnected before registration")
        if len(packet) < WORD.size:
            return False
        length, = WORD.unpack_from(packet)
        if not WORD.size <= length <= MAX_FRAME:
            raise ValueError("Invalid Tangent registration frame")
        if len(packet) < WORD.size + length:
            return False
        command = Command(packet[WORD.size:WORD.size + length])
        if command.integer() != 0x81:
            raise ValueError("Expected Tangent registration")
        name = command.string()
        if name == RESOLVE_APP and self.resolve is None and not self.resolve_active:
            self.resolve = connection
            return True
        if name == CAPTURE_ONE_APP and len(self.capture_one_clients) < MAX_CAPTURE_ONE_CLIENTS:
            pid = self.owner(connection)
            if pid and pid not in self.capture_one_clients:
                peer = ManagedCaptureOne(connection, pid)
                peer.set_connected(modules)
                if peer.poll() and peer.ready:
                    self.capture_one_clients[pid] = peer
                    if self.log:
                        self.log(f"Stock Capture One registered its Tangent connection (PID {pid}).")
                    return True
        raise ValueError("No unused route for this Tangent registration")

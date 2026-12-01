"""Loopback Tangent Hub endpoint for Resolve's native unmanaged Element profile."""

from dataclasses import dataclass
import math
import select
import socket
import struct


PORT = 64246
PROTOCOL_REVISION = 14
MAX_FRAME = 65536
WORD = struct.Struct(">I")


@dataclass(frozen=True)
class Panel:
    name: str
    kind: int
    buttons: int
    encoders: int
    displays: int
    rows: int = 5
    columns: int = 32

    @property
    def panel_id(self):
        # Resolve selects its native panel table with the type in bits 16–23.
        return (self.kind << 16) | 1


PANELS = {
    panel.name: panel for panel in (
        Panel("tk", 0x0C, 8, 9, 1),
        Panel("mf", 0x0D, 21, 3, 2),
        Panel("kb", 0x0E, 14, 12, 1),
        Panel("bt", 0x0F, 14, 0, 1),
    )
}
PANEL_IDS = {panel.panel_id: panel for panel in PANELS.values()}


def words(*values):
    return struct.pack(f">{len(values)}I", *values)


def frame(body):
    return WORD.pack(len(body)) + body


def announcement():
    panel_words = [value for panel in PANELS.values() for value in (panel.kind, panel.panel_id)]
    return words(0x01, PROTOCOL_REVISION, len(PANELS), *panel_words)


class Frames:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data):
        self.buffer.extend(data)
        while len(self.buffer) >= WORD.size:
            size, = WORD.unpack_from(self.buffer)
            if not WORD.size <= size <= MAX_FRAME:
                raise ValueError(f"Invalid Tangent frame length {size}")
            end = WORD.size + size
            if end > len(self.buffer):
                break
            body = bytes(self.buffer[WORD.size:end])
            del self.buffer[:end]
            yield body


class Command:
    def __init__(self, body):
        self.body = body
        self.offset = 0

    def take(self, count):
        end = self.offset + count
        if end > len(self.body):
            raise ValueError("Truncated Tangent command")
        value = self.body[self.offset:end]
        self.offset = end
        return value

    def integer(self):
        return WORD.unpack(self.take(WORD.size))[0]

    def string(self):
        return self.take(self.integer())


def open_listener():
    """Own the default Hub port exclusively, failing if the real Hub has it."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            # Allow restart after TIME_WAIT. SO_REUSEPORT remains disabled.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", PORT))
        listener.listen(4)
        listener.settimeout(0.25)
        return listener
    except BaseException:
        listener.close()
        raise


class TangentConnection:
    """Framing shared by the managed and unmanaged Tangent connections."""

    def __init__(self, connection, *, announce=True, timeout=0.5):
        self.connection = connection
        self.frames = Frames()
        self.registration = None
        self.alive = True
        self.connection.settimeout(timeout)
        if announce:
            self.send(announcement())

    @property
    def ready(self):
        return self.alive and self.registration is not None

    def send(self, *bodies):
        if bodies:
            self.connection.sendall(b"".join(map(frame, bodies)))

    def poll(self):
        """Consume available app traffic. Return false when the peer disconnects."""
        for _ in range(16):
            if not self.alive or not select.select([self.connection], [], [], 0)[0]:
                break
            data = self.connection.recv(4096)
            if not data:
                self.alive = False
                self.registration = None
                break
            for body in self.frames.feed(data):
                self.handle(body)
        return self.alive


class NativeTangent(TangentConnection):
    """The unmanaged Resolve connection. Keep socket and HID routing on one thread."""

    def __init__(self, connection, connected=None, on_display=None, log=None, *, announce=True):
        self.connected = set(PANELS if connected is None else connected)
        if not self.connected <= PANELS.keys():
            raise ValueError("Unknown Element module in the connected list")
        self.on_display = on_display
        self.log = log
        self.rows = {}
        super().__init__(connection, announce=announce)

    def poll(self):
        if super().poll():
            return True
        self.rows.clear()
        return False

    def handle(self, body):
        command = Command(body)
        while command.offset < len(body):
            operation = command.integer()
            if operation == 0x81:
                name, system_map, user_map = (command.string() for _ in range(3))
                if name != b"DaVinci Resolve":
                    raise ValueError("Expected native DaVinci Resolve app registration")
                self.registration = (name, system_map, user_map)
                self.rows.clear()
                if self.log:
                    self.log("Resolve registered its native Tangent application")
                self.send(*(self.connection_state(panel) for panel in PANELS.values()))
                self.send(*(words(0x34, panel.panel_id) for panel in PANELS.values()
                            if panel.name in self.connected))
            elif operation == 0xA0:
                panel = PANEL_IDS.get(command.integer())
                if self.ready and panel is not None:
                    self.send(words(0x30, panel.panel_id, panel.buttons, panel.encoders,
                                    panel.displays, panel.rows, panel.columns))
            elif operation == 0xA1:
                panel = PANEL_IDS.get(command.integer())
                display, row, column = (command.integer() for _ in range(3))
                data = command.string()
                if self.ready and panel is not None:
                    self.write_display(panel, display, row, column, data)
            elif operation == 0xA5:
                if self.ready:
                    self.send(*(self.connection_state(panel) for panel in PANELS.values()))
            else:
                if self.log:
                    self.log(f"Ignoring unsupported Resolve Tangent command 0x{operation:02X}")
                # An unknown command's body length is unknown. Skip the rest of this frame.
                return

    def connection_state(self, panel):
        return words(0x35, panel.panel_id, int(panel.name in self.connected))

    def set_connected(self, panel_name, connected):
        panel = PANELS[panel_name]
        if connected == (panel_name in self.connected):
            return
        if connected:
            self.connected.add(panel_name)
        else:
            self.connected.remove(panel_name)
            for key in [key for key in self.rows if key[0] == panel_name]:
                del self.rows[key]
        if self.ready:
            self.send(self.connection_state(panel))
            if connected:
                self.send(words(0x34, panel.panel_id))

    def display_line(self, panel_name, display, row):
        panel = PANELS[panel_name]
        if not (0 <= display < panel.displays and 0 <= row < panel.rows):
            raise ValueError("Invalid Element display or row")
        return self.rows.get((panel_name, display, row), b" " * panel.columns)

    def write_display(self, panel, display, row, column, data):
        if not (panel.name in self.connected and 0 <= display < panel.displays and 0 <= row < panel.rows
                and 0 <= column < panel.columns):
            return
        key = (panel.name, display, row)
        previous = self.display_line(*key)
        data = data[:panel.columns - column]
        updated = previous[:column] + data + previous[column + len(data):]
        if updated == previous and key in self.rows:
            return
        self.rows[key] = updated
        if self.on_display:
            self.on_display(*key, updated)

    def move_encoder(self, panel_name, hardware_index, delta):
        panel = PANELS[panel_name]
        if not 0 <= hardware_index < panel.encoders or not math.isfinite(delta) or abs(delta) > 128:
            raise ValueError("Invalid unmanaged Element encoder event")
        if not self.ready or panel_name not in self.connected or not delta:
            return False
        self.send(words(0x33, panel.panel_id, hardware_index) + struct.pack(">f", delta))
        return True

    def button(self, panel_name, hardware_index, pressed):
        panel = PANELS[panel_name]
        if not 0 <= hardware_index < panel.buttons or type(pressed) is not bool:
            raise ValueError("Invalid unmanaged Element button event")
        if not self.ready or panel_name not in self.connected:
            return False
        self.send(words(0x31 if pressed else 0x32, panel.panel_id, hardware_index))
        return True

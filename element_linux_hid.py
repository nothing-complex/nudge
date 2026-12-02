"""Linux hidraw transport for Element panels and the input-only Ripple."""

import errno
import fcntl
import os
from pathlib import Path
import select
import stat
import struct
import time

from element_display import ElementPanel
from element_hid import ELEMENT_GEOMETRY, INPUT_BYTES, OUTPUT_BYTES, PANELS, VENDOR_ID, decode_element

SYS_HIDRAW = Path("/sys/class/hidraw")
# Linux x86_64 <linux/hidraw.h>: _IOR('H', 3, struct hidraw_devinfo).
HIDIOCGRAWINFO = 0x80084803
HIDIOCGRDESCSIZE = 0x80044801
HIDIOCGRDESC = 0x90044802
RIPPLE_PID = 0xFA0F
RIPPLE_REPORT = struct.Struct("<B9bx")
USB_PANELS = {**PANELS, RIPPLE_PID: "ripple"}


def interfaces(root=SYS_HIDRAW, dev=Path("/dev")):
    found = []
    for entry in sorted(root.glob("hidraw[0-9]*")):
        try:
            attrs = dict(line.split("=", 1) for line in
                         (entry / "device/uevent").read_text().splitlines() if "=" in line)
            bus, vendor, product = (int(value, 16) for value in attrs["HID_ID"].split(":"))
        except (OSError, KeyError, ValueError):
            continue
        if bus == 3 and vendor == VENDOR_ID and product in USB_PANELS:
            found.append((USB_PANELS[product], dev / entry.name))
    return found


def report_lengths(descriptor):
    """Count main-item bits, respecting global push/pop. Accept only unnumbered reports."""
    bits = {0x80: 0, 0x90: 0}
    size = count = 0
    stack = []
    pos = 0
    while pos < len(descriptor):
        prefix = descriptor[pos]
        pos += 1
        length = (0, 1, 2, 4)[prefix & 3]
        end = pos + length
        if prefix == 0xfe or end > len(descriptor):
            raise ValueError("Unsupported or incomplete HID descriptor")
        tag = prefix & 0xfc
        value = int.from_bytes(descriptor[pos:end], "little")
        pos = end
        if tag == 0x74:
            size = value
        elif tag == 0x94:
            count = value
        elif tag == 0x84:
            raise ValueError("Numbered HID reports are unsupported")
        elif tag == 0xa4:
            stack.append((size, count))
        elif tag == 0xb4:
            if not stack:
                raise ValueError("Unbalanced HID descriptor")
            size, count = stack.pop()
        elif tag in bits:
            bits[tag] += size * count
    if stack:
        raise ValueError("Unbalanced HID descriptor")
    return tuple((n + 7) // 8 for n in bits.values())


def open_panel(name, *, writable):
    ripple = name == "ripple"
    label = "Tangent Ripple" if ripple else f"Element-{name}"
    pid = RIPPLE_PID if ripple else ELEMENT_GEOMETRY[name].pid
    expected_input = RIPPLE_REPORT.size if ripple else INPUT_BYTES - 1
    devices = [path for panel, path in interfaces() if name == panel]
    if len(devices) != 1:
        raise OSError(f"Expected one {label} interface, found {len(devices)}")
    path = devices[0]
    mode = os.O_RDWR if writable and not ripple else os.O_RDONLY
    fd = os.open(path, mode | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        # Validate the opened node, even if a hotplug reused its /dev name.
        info = os.fstat(fd)
        bus, vendor, product = struct.unpack("=IHH", fcntl.ioctl(fd, HIDIOCGRAWINFO, bytes(8)))
        if not stat.S_ISCHR(info.st_mode) or (bus, vendor, product) != (3, VENDOR_ID, pid):
            raise OSError(f"{label} interface changed while opening")
        length, = struct.unpack("=I", fcntl.ioctl(fd, HIDIOCGRDESCSIZE, bytes(4)))
        if not 0 < length <= 4096:
            raise ValueError(f"Invalid {label} descriptor length")
        descriptor = bytearray(4100)
        struct.pack_into("=I", descriptor, 0, length)
        fcntl.ioctl(fd, HIDIOCGRDESC, descriptor, True)
        sizes = report_lengths(descriptor[4:4 + length])
        if sizes != (expected_input, OUTPUT_BYTES - 1):
            raise ValueError(f"Unknown {label} report sizes {sizes}")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BaseException as error:
        os.close(fd)
        if isinstance(error, ValueError):
            raise OSError(str(error)) from error
        raise


class LinuxHid:
    close = staticmethod(os.close)

    @staticmethod
    def read_report(fd, size, deadline):
        if not select.select([fd], [], [], max(0, deadline - time.monotonic()))[0]:
            return None
        try:
            data = os.read(fd, size)
        except BlockingIOError:
            return None
        if len(data) != size - 1:
            raise OSError(errno.EIO, f"Expected {size - 1} unnumbered HID bytes, received {len(data)}")
        return b"\0" + data

    @staticmethod
    def write_report(fd, report, deadline):
        if not select.select([], [fd], [], max(0, deadline - time.monotonic()))[1]:
            raise TimeoutError("OLED is busy")
        # Linux expects a zero report-ID byte on writes even for an unnumbered device.
        if os.write(fd, report) != len(report):
            raise OSError("Incomplete OLED report")


def read_panel_input(fd, name, deadline):
    ripple = name == "ripple"
    size = RIPPLE_REPORT.size + 1 if ripple else INPUT_BYTES
    report = LinuxHid.read_report(fd, size, deadline)
    if report is None:
        return None
    if not ripple:
        return decode_element(name, report)
    buttons, *deltas = RIPPLE_REPORT.unpack_from(report, 1)
    # Ripple puts the hollow-dot reset first in each pair. The Tk uses the
    # filled-dot reset first. A/B and all nine axis indices already agree.
    buttons = (buttons & 0x81) | ((buttons & 0x2a) << 1) | ((buttons & 0x54) >> 1)
    return {"deltas": tuple(deltas), "buttons": buttons}


class LinuxPanel(ElementPanel):
    def __init__(self, name, *, ripple=False):
        super().__init__(name, hid=LinuxHid())
        self.device = "ripple" if ripple and name == "tk" else name

    def __enter__(self):
        if self.handle is not None:
            raise OSError("Element panel is already open")
        self.handle = open_panel(self.device, writable=self.device != "ripple")
        self.last_rows.clear()
        self.next_write = 0.0
        return self

    def close(self):
        if self.handle is not None:
            self.hid.close(self.handle)
            self.handle = None

    def read_input(self, timeout=0.1):
        if self.device != "ripple":
            return super().read_input(timeout)
        if self.handle is None:
            raise OSError("Open Tangent Ripple before reading input")
        if not 0 < timeout <= 1:
            raise ValueError("Ripple read timeout must be greater than zero and at most one second")
        return read_panel_input(self.handle, self.device, time.monotonic() + timeout)

    def _write_report(self, display, row, report):
        if self.device == "ripple":
            return False
        return super()._write_report(display, row, report)

    def check_display_owner(self):
        # Reconfirm our advisory lock on the same open device. The bridge separately
        # holds the Hub port for the entire session, including during USB reconnects.
        fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)

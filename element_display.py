"""Open Tangent Element panels and write OLED rows over Windows USB HID."""

import argparse
from collections.abc import Mapping
from contextlib import ExitStack
import ctypes as ct
from ctypes import wintypes as wt
import sys
import time

from element_patterns import is_grid_row
from element_hid import (
    ELEMENT_GEOMETRY, INPUT_BYTES, INVALID_HANDLE, OUTPUT_BYTES, PANELS, RIPPLE_INPUT_BYTES, USB_PANELS,
    WindowsHid, bind, decode_element, decode_ripple, trackball_device,
)


MF_PID = ELEMENT_GEOMETRY["mf"].pid
DISPLAY_COUNT = ELEMENT_GEOMETRY["mf"].displays
ROWS_PER_DISPLAY = ELEMENT_GEOMETRY["mf"].rows
COLUMNS_PER_ROW = ELEMENT_GEOMETRY["mf"].columns
WRITE_TIMEOUT = 0.3
# 0 lets the panel set the pace. Its 16 ms interrupt OUT endpoint accepts one row per slot and
# each write completes when the panel takes it, as Tangent Hub's own writer relies on.
# A fixed pause of 16 ms or more misses the next slot. 75, 50 and 25 remain for comparison.
DISPLAY_INTERVALS_MS = (0, 75, 50, 25)
# Taking a process snapshot on every 16 ms row would eat into the next slot.
HUB_CHECK_INTERVAL = 0.5
ERROR_NO_MORE_FILES = 18
ERROR_ALREADY_EXISTS = 183


def claim_panel_display(name):
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = bind(kernel, "CreateMutexW", wt.HANDLE, ct.c_void_p, wt.BOOL, wt.LPCWSTR)
    close = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    panel_name = name.capitalize()
    mutex = create(None, False, f"Local\\TangentElement{panel_name}Display")
    error = ct.get_last_error()
    if not mutex:
        raise ct.WinError(error)
    if error == ERROR_ALREADY_EXISTS:
        close(mutex)
        raise OSError(f"Another standalone process owns the Element-{panel_name} OLED")
    return lambda: close(mutex)


def claim_mf_display():
    return claim_panel_display("mf")


class ProcessEntry(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("usage", wt.DWORD), ("pid", wt.DWORD), ("heap_id", ct.c_size_t),
        ("module_id", wt.DWORD), ("thread_count", wt.DWORD), ("parent_pid", wt.DWORD),
        ("priority", wt.LONG), ("flags", wt.DWORD), ("image", wt.WCHAR * 260),
    ]


def tangent_hub_running():
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    process_pointer = ct.POINTER(ProcessEntry)
    snapshot = bind(kernel, "CreateToolhelp32Snapshot", wt.HANDLE, wt.DWORD, wt.DWORD)
    first = bind(kernel, "Process32FirstW", wt.BOOL, wt.HANDLE, process_pointer)
    next_entry = bind(kernel, "Process32NextW", wt.BOOL, wt.HANDLE, process_pointer)
    close = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)

    # TH32CS_SNAPPROCESS
    processes = snapshot(2, 0)
    if processes == INVALID_HANDLE:
        raise ct.WinError(ct.get_last_error())
    try:
        entry = ProcessEntry(size=ct.sizeof(ProcessEntry))
        found = first(processes, ct.byref(entry))
        while found:
            if entry.image.casefold() == "tangenthub.exe":
                return True
            found = next_entry(processes, ct.byref(entry))
        error = ct.get_last_error()
        if error != ERROR_NO_MORE_FILES:
            raise ct.WinError(error)
        return False
    finally:
        close(processes)


def element_cells_report(panel, display, row, column, payload):
    """Encode a contiguous run of characters with its native glyph bytes."""
    geometry = ELEMENT_GEOMETRY[panel]
    if not (0 <= display < geometry.displays and 0 <= row < geometry.rows):
        raise ValueError(f"Element-{panel.capitalize()} display or row is out of range")
    if not isinstance(payload, bytes) or not payload or not (0 <= column <= geometry.columns - len(payload)):
        raise ValueError(f"Element-{panel.capitalize()} character run is out of range")
    # Hub 0x140029410 builds this command. The USB path at 0x140035D1D prefixes report ID zero.
    return (bytes((0, 0x01, display, row, column, len(payload))) + payload).ljust(OUTPUT_BYTES, b"\0")


def element_glyph_report(panel, display, slot, rows):
    """Encode one custom 5x8 character for a display's slot.

    Tangent Hub sends [0x04, display, slot, eight rows] to Wave-style panels, top row first with
    the leftmost dot in bit 4. Hub never sends it to Element panels.
    """
    geometry = ELEMENT_GEOMETRY[panel]
    if not 0 <= display < geometry.displays or not 0 <= slot < 8:
        raise ValueError(f"Element-{panel.capitalize()} display or custom character slot is out of range")
    if len(rows) != 8 or any(not 0 <= row <= 0x1F for row in rows):
        raise ValueError("A custom character needs eight rows of five dots")
    return bytes((0, 0x04, display, slot, *rows)).ljust(OUTPUT_BYTES, b"\0")


# Cell mode limits. A long 0x0A write of 0x80+ bytes once switched an Mf's cell graphics off until
# it was unplugged, so cell text stays short and printable.
CELL_COUNT = 9
CELL_TEXT_LIMIT = 9
METER_SCALE = 100


def cell_text(text):
    if not isinstance(text, bytes) or len(text) > CELL_TEXT_LIMIT or any(not 32 <= b <= 126 for b in text):
        raise ValueError(f"Element cell text must be at most {CELL_TEXT_LIMIT} printable ASCII characters")
    return text


def element_cell_report(panel, cell, payload):
    """Encode one cell of the firmware's 3x3 grid (cells 0-8, across then down).

    payload is ("text", attr, text) for 0x0A or ("meter", attr, a, b) for 0x0B. The meter fills
    from the lower to the higher value out of 100 with an end tick at b. Attribute bit 0x02 gives
    a grey background or fill and 0x04 a corner marker. Any cell write puts the whole panel in
    grid mode; the next 0x01 text write takes it out again.
    """
    if panel not in ELEMENT_GEOMETRY or not 0 <= cell < CELL_COUNT:
        raise ValueError("Element cell is out of range")
    kind, attr, *rest = payload
    attr &= 0x06
    if kind == "text":
        text = cell_text(rest[0])
        return (bytes((0, 0x0A, cell, attr, len(text))) + text).ljust(OUTPUT_BYTES, b"\0")
    if kind == "meter":
        low, high = (max(0, min(METER_SCALE, int(round(value)))) for value in rest)
        if low == high:
            # Equal ends draw nothing, except 0,0 which fills the whole bar.
            return bytes((0, 0x0B, cell, attr, 1, 1)).ljust(OUTPUT_BYTES, b"\0")
        return bytes((0, 0x0B, cell, attr, low, high)).ljust(OUTPUT_BYTES, b"\0")
    raise ValueError(f"Unknown Element cell payload {kind!r}")


def mf_ruler_report(line, text, *, wide=0):
    """Encode one of the three text lines above the ruler on the right Mf screen (0x0C, grid mode)."""
    if not 0 <= line <= 2 or not 0 <= wide <= 3:
        raise ValueError("Element-Mf ruler line is out of range")
    if not isinstance(text, bytes) or len(text) > 32 or any(not 32 <= b <= 126 for b in text):
        raise ValueError("Element-Mf ruler text must be at most 32 printable ASCII characters")
    return (bytes((0, 0x0C, line, wide, len(text))) + text).ljust(OUTPUT_BYTES, b"\0")


def element_row_report(panel, display, row, payload):
    """Encode a complete OLED row."""
    columns = ELEMENT_GEOMETRY[panel].columns
    if not isinstance(payload, bytes) or len(payload) != columns:
        raise ValueError(f"Element-{panel.capitalize()} row must contain exactly {columns} bytes")
    return element_cells_report(panel, display, row, 0, payload)


def element_line_report(panel, display, row, text):
    """Build the USB output report for a complete, space-padded ASCII line."""
    columns = ELEMENT_GEOMETRY[panel].columns
    if len(text) > columns or any(not 32 <= ord(character) <= 126 for character in text):
        raise ValueError(f"Element-{panel.capitalize()} text must contain at most {columns} printable ASCII characters")
    return element_row_report(panel, display, row, text.ljust(columns).encode("ascii"))


def mf_line_report(display, row, text):
    return element_line_report("mf", display, row, text)


def element_paths(hid, names, devices=None):
    matches = {name: [] for name in names}
    for pid, path, _ in hid.devices() if devices is None else devices:
        name = USB_PANELS.get(pid)
        if name in matches:
            matches[name].append(path)
    for name, paths in matches.items():
        if len(paths) != 1:
            label = "Tangent Ripple" if name == "ripple" else f"Element-{name.capitalize()}"
            raise OSError(f"Expected one {label} HID interface; found {len(paths)}")
    return {name: paths[0] for name, paths in matches.items()}


class ElementPanel:
    """One panel session with independent overlapped reads and writes.

    The caller manages one reader and one writer per panel and stops both before closing.
    """

    def __init__(self, name, hid=None, path=None, *, auto_ripple=False, display_claimed=False,
                 write_interval_ms=DISPLAY_INTERVALS_MS[0], partial_rows=False):
        if write_interval_ms not in DISPLAY_INTERVALS_MS:
            raise ValueError("Choose a display pause of 0, 75, 50 or 25 ms")
        self.name = name
        self.geometry = ELEMENT_GEOMETRY[name]
        self.hid = hid
        self.path = path
        self.shared_kb_claim = display_claimed and name == "kb" and path is not None
        self.handle = None
        self.release_display = None
        self.last_rows = {}
        self.grid_mode = False
        self.next_write = 0.0
        self.write_interval = write_interval_ms / 1000
        self.partial_rows = partial_rows
        self.auto_ripple = auto_ripple and name == "tk"
        self.device = name
        self.next_device_check = 0.0
        self.next_owner_check = 0.0

    def __enter__(self):
        name = f"Element-{self.name.capitalize()}"
        if self.handle is not None:
            raise OSError(f"The {name} OLED session is already open")
        if sys.platform != "win32":
            raise OSError(f"The {name} OLED adapter requires Windows HID")
        if tangent_hub_running():
            raise OSError(f"Close Tangent Hub before opening the {name} OLED writer")
        release_display = ((lambda: None) if self.shared_kb_claim else
                           claim_mf_display() if self.name == "mf" else claim_panel_display(self.name))
        handle = None
        try:
            if self.hid is None:
                self.hid = WindowsHid()
            devices = self.hid.devices() if self.auto_ripple else None
            if devices is not None:
                self.device = trackball_device(USB_PANELS[pid] for pid, _, _ in devices)
            path = self.path if self.path is not None else element_paths(self.hid, (self.device,), devices)[self.device]
            ripple = self.device == "ripple"
            handle = self.hid.open(path, capture=True) if ripple else self.hid.open_display(path)
            caps = self.hid.capabilities(handle)
            size = RIPPLE_INPUT_BYTES if ripple else INPUT_BYTES
            if (caps.input_bytes, caps.output_bytes) != (size, OUTPUT_BYTES):
                label = "Tangent Ripple" if ripple else name
                raise OSError(f"Unexpected {label} HID report size")
            if tangent_hub_running():
                raise OSError(f"Tangent Hub started while the {name} writer was opening")
        except BaseException:
            if handle is not None:
                self.hid.close(handle)
            release_display()
            raise
        self.handle = handle
        self.release_display = release_display
        self.last_rows.clear()
        self.next_write = 0.0
        self.next_device_check = 0.0
        self.next_owner_check = time.monotonic() + HUB_CHECK_INTERVAL
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self.handle is not None:
            handle, self.handle = self.handle, None
            release_display, self.release_display = self.release_display, None
            try:
                self.hid.close(handle)
            finally:
                release_display()

    def write_line(self, display, row, text):
        return self._write_report(display, row, element_line_report(self.name, display, row, text))

    def write_row(self, display, row, payload, *, partial=False):
        return self._write_report(display, row, element_row_report(self.name, display, row, payload), partial=partial)

    def define_glyph(self, display, slot, rows):
        """Store a custom character in one of the display's eight slots, shown by row bytes 0x00 to 0x07."""
        report = element_glyph_report(self.name, display, slot, tuple(rows))
        return self._write_report(display, ("glyph", slot), report)

    def write_cell(self, cell, payload):
        """Draw one firmware grid cell. The panel leaves text mode until the next text row."""
        return self._write_report(0, ("cell", cell), element_cell_report(self.name, cell, payload))

    def write_ruler(self, line, text, *, wide=0):
        if self.name != "mf":
            raise ValueError("Only Element-Mf has the ruler text area")
        return self._write_report(1, ("ruler", line), mf_ruler_report(line, text, wide=wide))

    def track_mode(self, row):
        """Forget what the other mode showed: a grid write blanks the text and a text write clears the grid."""
        grid = is_grid_row(row)
        if (isinstance(row, tuple) and not grid) or grid == self.grid_mode:
            return
        self.grid_mode = grid
        for key in [key for key in self.last_rows if not (isinstance(key[1], tuple) and key[1][0] == "glyph")]:
            del self.last_rows[key]

    def _write_report(self, display, row, report, *, partial=False):
        if self.device == "ripple":
            return False
        if self.handle is not None:
            self.track_mode(row)
        if self.handle is None:
            raise OSError(f"Open Element-{self.name.capitalize()} before writing a line")
        key = (display, row)
        previous = self.last_rows.get(key)
        if previous == report:
            return False
        outgoing = report
        if (self.partial_rows or partial) and previous is not None:
            end = 6 + self.geometry.columns
            desired, current = report[6:end], previous[6:end]
            changed = [i for i, (a, b) in enumerate(zip(current, desired)) if a != b]
            first, last = changed[0], changed[-1]
            outgoing = element_cells_report(self.name, display, row, first, desired[first:last + 1])
        if self.write_interval:
            delay = self.next_write - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        now = time.monotonic()
        if now >= self.next_owner_check:
            self.next_owner_check = now + HUB_CHECK_INTERVAL
            self.check_display_owner()
        self.hid.write_report(self.handle, outgoing, time.monotonic() + WRITE_TIMEOUT)
        self.last_rows[key] = report
        self.next_write = time.monotonic() + self.write_interval
        return True

    def check_display_owner(self):
        if tangent_hub_running():
            raise OSError(f"Tangent Hub is running. End the Element-{self.name.capitalize()} OLED session")

    def read_input(self, timeout=0.1):
        if self.handle is None:
            raise OSError(f"Open Element-{self.name.capitalize()} before reading input")
        if not 0 < timeout <= 1:
            raise ValueError("Element read timeout must be greater than zero and at most one second")
        if self.device == "ripple":
            self.check_trackball_device()
        size = RIPPLE_INPUT_BYTES if self.device == "ripple" else INPUT_BYTES
        report = self.hid.read_report(self.handle, size, time.monotonic() + timeout)
        if report is None:
            return None
        return decode_ripple(report) if self.device == "ripple" else decode_element(self.name, report)

    def available_trackball(self):
        if tangent_hub_running():
            raise OSError("Close Tangent Hub before using the Ripple")
        return trackball_device(USB_PANELS[pid] for pid, _, _ in self.hid.devices())

    def check_trackball_device(self):
        now = time.monotonic()
        if self.auto_ripple and now >= self.next_device_check:
            self.next_device_check = now + 1.0
            if self.available_trackball() != "ripple":
                raise OSError("Switching the Ripple connection to Element-Tk")


class MfDisplay(ElementPanel):
    def __init__(self):
        super().__init__("mf")


class ElementDevices(Mapping):
    """Open exactly one of each requested Element panel or close the whole attempt."""

    def __init__(self, panel_names=tuple(ELEMENT_GEOMETRY)):
        self.panel_names = tuple(panel_names)
        if (not self.panel_names or len(set(self.panel_names)) != len(self.panel_names)
                or any(name not in ELEMENT_GEOMETRY for name in self.panel_names)):
            raise ValueError("Choose distinct Element panel names from tk, mf, kb, and bt")
        self.panels = {}
        self.sessions = None

    def __getitem__(self, name):
        return self.panels[name]

    def __iter__(self):
        return iter(self.panels)

    def __len__(self):
        return len(self.panels)

    def __enter__(self):
        if self.sessions is not None:
            raise OSError("The Element panel sessions are already open")
        if sys.platform != "win32":
            raise OSError("The Element panels require Windows HID")
        if tangent_hub_running():
            raise OSError("Close Tangent Hub before opening the Element panels")
        hid = WindowsHid()
        paths = element_paths(hid, self.panel_names)
        with ExitStack() as sessions:
            self.panels = {name: sessions.enter_context(ElementPanel(name, hid, path)) for name, path in paths.items()}
            self.sessions = sessions.pop_all()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self.sessions is not None:
            sessions, self.sessions = self.sessions, None
            self.panels.clear()
            sessions.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", help="Printable ASCII text, at most 32 characters")
    parser.add_argument("--panel", choices=ELEMENT_GEOMETRY, default="mf")
    parser.add_argument("--display", type=int, choices=range(DISPLAY_COUNT), default=0)
    parser.add_argument("--row", type=int, choices=range(ROWS_PER_DISPLAY), default=0)
    parser.add_argument("--write", action="store_true", help="Send the report to the selected panel")
    args = parser.parse_args(argv)
    try:
        report = element_line_report(args.panel, args.display, args.row, args.text)
        if args.write:
            with ElementPanel(args.panel) as display:
                display.write_line(args.display, args.row, args.text)
        else:
            print(report.hex(" "))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())

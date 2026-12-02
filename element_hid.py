"""Inventory and capture Tangent Element USB HID input reports on Windows."""

import argparse
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
import json
import math
import re
import struct
import sys
import time


VENDOR_ID = 0x04D8
HID_PATH = re.compile(r"^\\\\\?\\hid#vid_04d8&pid_([0-9a-f]{4})(?:&|#)", re.IGNORECASE)
INPUT_BYTES = 16
OUTPUT_BYTES = 65
INVALID_HANDLE = ct.c_void_p(-1).value
SHARE_READ_WRITE = 0x00000003
OPEN_EXISTING = 3
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
SHARE_READ = 0x00000001
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_NO_MORE_ITEMS = 259
ERROR_OPERATION_ABORTED = 995
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258


@dataclass(frozen=True)
class ElementGeometry:
    pid: int
    axes: int
    buttons: int
    displays: int
    rows: int = 5
    columns: int = 32


# Tangent Hub's Element model table at 0x14004A180, indexed by types 12–15.
ELEMENT_GEOMETRY = {
    "tk": ElementGeometry(0xFA1C, 9, 8, 1),
    "mf": ElementGeometry(0xFA1A, 3, 21, 2),
    "kb": ElementGeometry(0xFA1E, 12, 14, 1),
    "bt": ElementGeometry(0xFA1F, 0, 14, 1),
}
PANELS = {geometry.pid: name for name, geometry in ELEMENT_GEOMETRY.items()}
RIPPLE_PID = 0xFA0F
RIPPLE_REPORT = struct.Struct("<B9bx")
RIPPLE_INPUT_BYTES = RIPPLE_REPORT.size + 1
USB_PANELS = {**PANELS, RIPPLE_PID: "ripple"}


def trackball_device(devices):
    """Prefer a physical Tk when both can use the same host control slot."""
    devices = set(devices)
    return "ripple" if "ripple" in devices and "tk" not in devices else "tk"


def decode_ripple(report):
    if len(report) != RIPPLE_INPUT_BYTES or report[0] != 0:
        raise ValueError("Expected a 12-byte Ripple report with report ID zero")
    buttons, *deltas = RIPPLE_REPORT.unpack_from(report, 1)
    # Ripple puts the hollow-dot reset first in each pair. The Tk uses the
    # filled-dot reset first. A/B and all nine axis indices already agree.
    buttons = (buttons & 0x81) | ((buttons & 0x2a) << 1) | ((buttons & 0x54) >> 1)
    return {"deltas": tuple(deltas), "buttons": buttons}


class Guid(ct.Structure):
    _fields_ = [("a", wt.DWORD), ("b", wt.WORD), ("c", wt.WORD), ("d", ct.c_ubyte * 8)]


class DeviceInterface(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("guid", Guid), ("flags", wt.DWORD), ("reserved", ct.c_size_t)]


class DeviceInfo(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("guid", Guid), ("instance", wt.DWORD), ("reserved", ct.c_size_t)]


class HidCaps(ct.Structure):
    _fields_ = [
        ("usage", wt.WORD), ("page", wt.WORD), ("input_bytes", wt.WORD),
        ("output_bytes", wt.WORD), ("feature_bytes", wt.WORD), ("reserved_and_counts", wt.WORD * 27),
    ]


class Overlapped(ct.Structure):
    _fields_ = [
        ("internal", ct.c_size_t), ("internal_high", ct.c_size_t),
        ("offset", wt.DWORD), ("offset_high", wt.DWORD), ("event", wt.HANDLE),
    ]


def bind(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


class WindowsHid:
    def __init__(self):
        setup = ct.WinDLL("setupapi", use_last_error=True)
        hid = ct.WinDLL("hid", use_last_error=True)
        kernel = ct.WinDLL("kernel32", use_last_error=True)
        pointer = ct.c_void_p
        guid_pointer = ct.POINTER(Guid)
        interface_pointer = ct.POINTER(DeviceInterface)
        info_pointer = ct.POINTER(DeviceInfo)
        number_pointer = ct.POINTER(wt.DWORD)
        overlapped_pointer = ct.POINTER(Overlapped)

        self.get_guid = bind(hid, "HidD_GetHidGuid", None, guid_pointer)
        self.get_interfaces = bind(setup, "SetupDiGetClassDevsW", wt.HANDLE,
                                   guid_pointer, wt.LPCWSTR, wt.HWND, wt.DWORD)
        self.next_interface = bind(setup, "SetupDiEnumDeviceInterfaces", wt.BOOL,
                                   wt.HANDLE, pointer, guid_pointer, wt.DWORD, interface_pointer)
        self.get_detail = bind(setup, "SetupDiGetDeviceInterfaceDetailW", wt.BOOL,
                               wt.HANDLE, interface_pointer, pointer, wt.DWORD, number_pointer, info_pointer)
        self.get_property = bind(setup, "SetupDiGetDeviceRegistryPropertyW", wt.BOOL, wt.HANDLE,
                                 info_pointer, wt.DWORD, number_pointer, pointer, wt.DWORD, number_pointer)
        self.destroy = bind(setup, "SetupDiDestroyDeviceInfoList", wt.BOOL, wt.HANDLE)
        self.open_file = bind(kernel, "CreateFileW", wt.HANDLE, wt.LPCWSTR, wt.DWORD,
                              wt.DWORD, pointer, wt.DWORD, wt.DWORD, wt.HANDLE)
        self.close = bind(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
        self.get_preparsed = bind(hid, "HidD_GetPreparsedData", ct.c_ubyte,
                                  wt.HANDLE, ct.POINTER(pointer))
        self.get_caps = bind(hid, "HidP_GetCaps", wt.LONG, pointer, ct.POINTER(HidCaps))
        self.free_preparsed = bind(hid, "HidD_FreePreparsedData", ct.c_ubyte, pointer)
        self.create_event = bind(kernel, "CreateEventW", wt.HANDLE, pointer, wt.BOOL, wt.BOOL, wt.LPCWSTR)
        self.read = bind(kernel, "ReadFile", wt.BOOL, wt.HANDLE, pointer, wt.DWORD,
                         number_pointer, overlapped_pointer)
        self.write = bind(kernel, "WriteFile", wt.BOOL, wt.HANDLE, pointer, wt.DWORD,
                          number_pointer, overlapped_pointer)
        self.wait = bind(kernel, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
        self.result = bind(kernel, "GetOverlappedResult", wt.BOOL, wt.HANDLE,
                           overlapped_pointer, number_pointer, wt.BOOL)
        self.cancel = bind(kernel, "CancelIoEx", wt.BOOL, wt.HANDLE, overlapped_pointer)

    def devices(self):
        guid = Guid()
        self.get_guid(ct.byref(guid))
        # DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
        interfaces = self.get_interfaces(ct.byref(guid), None, None, 0x12)
        if interfaces == INVALID_HANDLE:
            raise ct.WinError(ct.get_last_error())
        devices = []
        try:
            index = 0
            while True:
                interface = DeviceInterface(size=ct.sizeof(DeviceInterface))
                if not self.next_interface(interfaces, None, ct.byref(guid), index, ct.byref(interface)):
                    error = ct.get_last_error()
                    if error != ERROR_NO_MORE_ITEMS:
                        raise ct.WinError(error)
                    return devices
                index += 1
                size = wt.DWORD()
                self.get_detail(interfaces, ct.byref(interface), None, 0, ct.byref(size), None)
                if not size.value:
                    raise ct.WinError(ct.get_last_error())
                detail = ct.create_string_buffer(size.value)
                # SP_DEVICE_INTERFACE_DETAIL_DATA_W includes architecture-specific padding.
                wt.DWORD.from_buffer(detail).value = 8 if ct.sizeof(ct.c_void_p) == 8 else 6
                info = DeviceInfo(size=ct.sizeof(DeviceInfo))
                if not self.get_detail(interfaces, ct.byref(interface), detail, size.value, None, ct.byref(info)):
                    raise ct.WinError(ct.get_last_error())
                path = ct.wstring_at(ct.addressof(detail) + ct.sizeof(wt.DWORD))
                match = HID_PATH.match(path)
                if match:
                    product_id = int(match[1], 16)
                    if product_id in USB_PANELS:
                        devices.append((product_id, path, self.hardware_ids(interfaces, info)))
        finally:
            self.destroy(interfaces)

    def hardware_ids(self, interfaces, info):
        size = wt.DWORD()
        # SPDRP_HARDWAREID returns a UTF-16 multi-string from the device node.
        self.get_property(interfaces, ct.byref(info), 1, None, None, 0, ct.byref(size))
        if not size.value:
            return ""
        buffer = ct.create_string_buffer(size.value)
        if not self.get_property(interfaces, ct.byref(info), 1, None, buffer, size.value, None):
            return ""
        return buffer.raw.decode("utf-16-le")

    def open(self, path, capture=False):
        access = GENERIC_READ if capture else 0
        flags = FILE_FLAG_OVERLAPPED if capture else 0
        handle = self.open_file(path, access, SHARE_READ_WRITE, None, OPEN_EXISTING, flags, None)
        if handle == INVALID_HANDLE:
            raise ct.WinError(ct.get_last_error())
        return handle

    def open_display(self, path):
        # Windows needs both share flags on this HID collection even with Tangent Hub closed.
        handle = self.open_file(path, GENERIC_READ | GENERIC_WRITE, SHARE_READ_WRITE, None,
                                OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
        if handle == INVALID_HANDLE:
            raise ct.WinError(ct.get_last_error())
        return handle

    def capabilities(self, handle):
        preparsed = ct.c_void_p()
        if not self.get_preparsed(handle, ct.byref(preparsed)):
            raise ct.WinError(ct.get_last_error())
        try:
            caps = HidCaps()
            status = self.get_caps(preparsed, ct.byref(caps))
            if status != 0x00110000:
                raise OSError(f"HidP_GetCaps failed with status 0x{status & 0xffffffff:08x}")
            return caps
        finally:
            self.free_preparsed(preparsed)

    def read_report(self, handle, size, deadline):
        data = ct.create_string_buffer(size)
        received = self.transfer(self.read, handle, data, size, deadline)
        return None if received is None else data.raw[:received]

    def write_report(self, handle, report, deadline):
        data = ct.create_string_buffer(report, len(report))
        written = self.transfer(self.write, handle, data, len(report), deadline)
        if written is None:
            raise TimeoutError("The Element HID report write timed out")
        if written != len(report):
            raise OSError(f"The Element HID report write returned {written} bytes")

    def transfer(self, operation, handle, data, size, deadline):
        event = self.create_event(None, True, False, None)
        if not event:
            raise ct.WinError(ct.get_last_error())
        request = Overlapped(event=event)
        received = wt.DWORD()
        pending = False
        try:
            if not operation(handle, data, size, None, ct.byref(request)):
                error = ct.get_last_error()
                if error != ERROR_IO_PENDING:
                    raise ct.WinError(error)
                pending = True
                while (remaining := deadline - time.monotonic()) > 0:
                    state = self.wait(event, min(100, math.ceil(remaining * 1000)))
                    if state == WAIT_OBJECT_0:
                        pending = False
                        break
                    if state != WAIT_TIMEOUT:
                        raise ct.WinError(ct.get_last_error())
                if pending:
                    self.cancel(handle, ct.byref(request))
                    completed = self.result(handle, ct.byref(request), ct.byref(received), True)
                    pending = False
                    # Input or output can complete while cancellation is in flight.
                    if completed:
                        return received.value
                    error = ct.get_last_error()
                    if error == ERROR_OPERATION_ABORTED:
                        return None
                    raise ct.WinError(error)
            if not self.result(handle, ct.byref(request), ct.byref(received), False):
                raise ct.WinError(ct.get_last_error())
            return received.value
        finally:
            if pending:
                self.cancel(handle, ct.byref(request))
                # Windows owns the buffer and OVERLAPPED until completion, including after cancellation.
                self.result(handle, ct.byref(request), ct.byref(received), True)
            self.close(event)


def inventory(hid, devices):
    for product_id, path, hardware_ids in sorted(devices):
        device = {"panel": USB_PANELS[product_id], "vid": f"{VENDOR_ID:04x}", "pid": f"{product_id:04x}"}
        revision = re.search(r"&REV_([0-9A-F]{4})", hardware_ids)
        if revision:
            device["usb_revision"] = revision[1].lower()
        usage = re.search(r"HID_DEVICE_UP:([0-9A-F]{4})_U:([0-9A-F]{4})", hardware_ids)
        if usage:
            device.update(usage_page=usage[1].lower(), usage=usage[2].lower())
        try:
            handle = hid.open(path)
            try:
                caps = hid.capabilities(handle)
                device.update(usage_page=f"{caps.page:04x}", usage=f"{caps.usage:04x}",
                              input_bytes=caps.input_bytes, output_bytes=caps.output_bytes,
                              feature_bytes=caps.feature_bytes)
            finally:
                hid.close(handle)
        except OSError as error:
            device["metadata_error"] = error.winerror if hasattr(error, "winerror") else str(error)
        print(json.dumps(device))
    if not devices:
        print("No present Tangent Element HID interfaces found.", file=sys.stderr)


def decode_element(panel, report):
    """Decode signed relative axes and the current pressed-button mask in native order."""
    geometry = ELEMENT_GEOMETRY[panel]
    if len(report) != INPUT_BYTES or report[0] != 0:
        raise ValueError(f"Expected a 16-byte Element-{panel.capitalize()} report with report ID zero")
    # Hub 0x14002C936 reads signed axes after the first three payload bytes.
    mask = (1 << geometry.buttons) - 1
    return {"deltas": struct.unpack_from(f"{geometry.axes}b", report, 4),
            "buttons": int.from_bytes(report[1:4], "little") & mask}


def decode_kb(report):
    """Decode the Element-Kb relative axes and current button mask."""
    return decode_element("kb", report)


def decode_mf(report):
    """Decode Element-Mf trackerball X/Y and ring deltas, followed by the current button mask."""
    return decode_element("mf", report)


def capture(hid, devices, panel, seconds, max_reports, decode=False):
    matches = [path for pid, path, _ in devices if USB_PANELS[pid] == panel]
    if len(matches) != 1:
        raise OSError(f"Expected one Element-{panel} interface; found {len(matches)}")
    handle = hid.open(matches[0], capture=True)
    try:
        size = hid.capabilities(handle).input_bytes
        if not size:
            raise OSError("The HID interface declares no input reports")
        print(f"Reading Element-{panel} ({size}-byte input reports) for up to {seconds:g} s.",
              file=sys.stderr, flush=True)
        start = time.monotonic()
        deadline = start + seconds
        count = 0
        while count < max_reports and time.monotonic() < deadline:
            report = hid.read_report(handle, size, deadline)
            if report is None:
                break
            count += 1
            record = {"panel": panel, "elapsed_ms": round((time.monotonic() - start) * 1000, 3),
                      "bytes": len(report), "hex": report.hex()}
            if decode:
                try:
                    record.update(decode_ripple(report) if panel == "ripple" else decode_element(panel, report))
                except ValueError as error:
                    record["decode_error"] = str(error)
            print(json.dumps(record), flush=True)
        print(f"Captured {count} input reports from Element-{panel}.", file=sys.stderr)
    finally:
        hid.close(handle)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inventory", help="List present Element interfaces and HID report sizes")
    reader = commands.add_parser("capture", help="Read input reports and print JSON lines to stdout")
    reader.add_argument("--panel", choices=sorted(USB_PANELS.values()), required=True)
    reader.add_argument("--seconds", type=float, default=10)
    reader.add_argument("--max-reports", type=int, default=256)
    reader.add_argument("--decode", action="store_true", help="Include signed axes and button mask for the selected panel")
    reader.add_argument("--decode-kb", action="store_true", help="Include signed Kb deltas and button mask")
    reader.add_argument("--decode-mf", action="store_true", help="Include signed Mf X/Y/ring deltas and button mask")
    args = parser.parse_args(argv)
    if args.command == "capture" and not (0 < args.seconds <= 300 and 1 <= args.max_reports <= 4096):
        parser.error("Capture requires 0 < --seconds <= 300 and 1 <= --max-reports <= 4096")
    if args.command == "capture" and args.decode_kb and args.panel != "kb":
        parser.error("--decode-kb requires --panel kb")
    if args.command == "capture" and args.decode_mf and args.panel != "mf":
        parser.error("--decode-mf requires --panel mf")
    if sys.platform != "win32":
        parser.exit(1, "This tool requires the Windows HID stack.\n")
    try:
        hid = WindowsHid()
        devices = hid.devices()
        if args.command == "inventory":
            inventory(hid, devices)
        else:
            capture(hid, devices, args.panel, args.seconds, args.max_reports,
                    args.decode or args.decode_kb or args.decode_mf)
    except OSError as error:
        parser.exit(1, f"{error}\n")
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())

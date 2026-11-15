"""Drive Resolve Master Offset from an Element-Mf and show Resolve's Offset RGB values."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import select
import socket
import subprocess
import time

from eclipse_probe import Decoder, OffsetSession, encode
from element_display import MfDisplay


def log(message):
    print(message, flush=True)


def read_offset(reader, title):
    try:
        result = subprocess.run(
            [reader, "--window-title", title], capture_output=True, text=True,
            timeout=1.25, creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )
        if result.returncode:
            return None
        payload = json.loads(result.stdout)
        values = tuple(payload[name] for name in ("r", "g", "b"))
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
            return None
        return values
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, OverflowError):
        return None


def foreground_title():
    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = ctypes.c_void_p
    user.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    buffer = ctypes.create_unicode_buffer(512)
    user.GetWindowTextW(user.GetForegroundWindow(), buffer, len(buffer))
    return buffer.value


def offset_steps(delta):
    while delta:
        step = min(63, max(-64, delta))
        yield step
        delta -= step


def scale_turn(delta, speed, remainder):
    movement = delta * speed + remainder
    whole = int(movement)
    return whole, movement - whole


def parse_speed(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("expected a decimal speed") from None
    if not value.is_finite() or not Decimal("0.01") <= value <= Decimal(4):
        raise argparse.ArgumentTypeError("speed must be between 0.01 and 4")
    return value


def feedback_line(values):
    if values is None:
        return "Value unavailable"
    return " ".join(f"{label} {value:.2f}" for label, value in zip("RGB", values))


def show_feedback(display, values):
    line = feedback_line(values)
    if len(line) <= 32:
        display.write_line(0, 1, line)
        display.write_line(0, 2, "")
        display.write_line(0, 3, "")
    else:
        for row, (label, value) in enumerate(zip("RGB", values), 1):
            display.write_line(0, row, f"{label} {value:.7g}")


def read_panel_messages(connection, protocol, session):
    if not select.select([connection], [], [], 0)[0]:
        return True
    incoming = connection.recv(4096)
    if not incoming:
        return False
    for payload in protocol.feed(incoming):
        for reply in session.receive(payload):
            connection.sendall(encode(reply))
    return True


def ring_test(connection, deadline, title, reader, stop_file, speed=Decimal(1)):
    session = OffsetSession()
    protocol = Decoder()
    connection.settimeout(0.5)
    with ThreadPoolExecutor(max_workers=1) as reads:
        with MfDisplay() as display:
            display.write_line(0, 0, "MASTER OFFSET")
            display.write_line(0, 1, "Waiting for Resolve")
            display.write_line(0, 2, "")
            display.write_line(0, 3, "")
            display.write_line(0, 4, "")
            next_sample = 0
            sample = None
            last_values = None
            last_value_time = 0
            armed = False
            remainder = Decimal(0)
            while time.monotonic() < deadline and not stop_file.exists():
                if not read_panel_messages(connection, protocol, session):
                    break

                now = time.monotonic()
                if sample and sample.done():
                    values = sample.result()
                    if values != last_values:
                        show_feedback(display, values)
                        log(f"READBACK {feedback_line(values)}")
                        last_values = values
                    if values is not None:
                        last_value_time = now
                    sample = None
                if sample is None and now >= next_sample:
                    sample = reads.submit(read_offset, reader, title)
                    next_sample = now + 0.22
                ready = (session.ready and last_values is not None and now - last_value_time < 0.8
                         and foreground_title() == title)
                if ready != armed:
                    display.write_line(0, 4, "Turn Mf ring" if ready else "Resolve unavailable")
                    if ready:
                        log("READY: turn the Mf ring")
                    armed = ready
                if not ready:
                    remainder = Decimal(0)
                if not ready and last_values is not None and now - last_value_time >= 0.8:
                    show_feedback(display, None)
                    last_values = None

                try:
                    report = display.read_input(timeout=0.025)
                except ValueError:
                    continue
                if report is None or not ready or foreground_title() != title:
                    continue
                delta = report["deltas"][2]
                if not delta:
                    continue
                if not read_panel_messages(connection, protocol, session):
                    break
                if not session.ready:
                    remainder = Decimal(0)
                    continue
                movement, remainder = scale_turn(delta, speed, remainder)
                for step in offset_steps(movement):
                    connection.sendall(encode(session.relative_payload(step)))
                if movement:
                    log(f"MF RING {delta:+d}, OFFSET {movement:+d}")
            show_feedback(display, None)
            display.write_line(0, 4, "Offset control stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--window-title", required=True)
    parser.add_argument("--reader", type=Path, required=True, help="Path to OffsetFeedback.exe")
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--speed", type=parse_speed, default=Decimal("0.1"),
                        help="Offset movement per raw ring count (default 0.1)")
    args = parser.parse_args()
    if not (1 <= args.port <= 65535 and 0 < args.seconds <= 900):
        parser.error("Choose a loopback port and a duration of up to 900 seconds.")
    if not args.reader.is_file() or args.stop_file.exists():
        parser.error("The readback executable must exist and the stop file must be absent.")
    deadline = time.monotonic() + args.seconds
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", args.port))
        listener.listen(1)
        listener.settimeout(0.25)
        log(f"LISTEN 127.0.0.1:{args.port}")
        while time.monotonic() < deadline and not args.stop_file.exists():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            with connection:
                ring_test(connection, deadline, args.window_title, str(args.reader.resolve()), args.stop_file, args.speed)
            break


if __name__ == "__main__":
    main()

"""Local protocol probe for Resolve's JLCooper Eclipse CX panel helper."""

import argparse
import socket
import time


LOOPBACK = "127.0.0.1"
PREFIX = b"\xF0\x15\x25"
TERMINATOR = 0xF7
MAX_FRAME = 1024

# Observed in the installed helper's startup path. The response is a synthetic
# six-field device descriptor: firmware 1.0, Ethernet, no second board or
# expanders, and the MCS-3000 model bits. It carries no credentials.
ID_REQUEST = b"\x03"
ID_RESPONSE = b"\x03\x01\x00\x18\x00\x00\x02"
SET_MODE = b"\x02\x02\x02\x00\x00"
STARTUP_LED = b"\x55\x03\x00\x01"
STARTUP_STATUS_PREFIX = b"\x43\x40\x28"
OFFSET_PAGE_DOWN = b"\x55\x02\x00"
OFFSET_PAGE_UP = b"\x55\x02\x01"
OFFSET_PAGE_LED = b"\x55\x03\x02\x00"
OFFSET_PAGE_LED_OFF = b"\x55\x03\x02\x01"


def encode(payload):
    if not 1 <= len(payload) <= MAX_FRAME - len(PREFIX) - 1:
        raise ValueError("Invalid frame payload length")
    if any(byte > 0x7F for byte in payload):
        raise ValueError("Frame payload must contain seven-bit bytes")
    return PREFIX + payload + bytes((TERMINATOR,))


def encoder_step(direction):
    if direction not in (-1, 1):
        raise ValueError("The test encoder accepts exactly one step")
    return bytes((0x55, 0x20, direction & 0x7F))


class OffsetSession:
    """Translate one daemon connection into a verified Master Offset input route."""

    def __init__(self):
        self.mode_seen = False
        self.id_answered = False
        self.page_requested = False
        self.ready = False

    def receive(self, payload):
        """Consume a decoded payload and return zero or more reply payloads."""
        if payload == SET_MODE:
            self.mode_seen = True
            self.id_answered = False
            self.page_requested = False
            self.ready = False
        elif self.mode_seen and not self.id_answered and payload == ID_REQUEST:
            self.id_answered = True
            return (ID_RESPONSE,)
        elif self.id_answered and not self.page_requested and payload.startswith(STARTUP_STATUS_PREFIX):
            self.page_requested = True
            return (OFFSET_PAGE_DOWN, OFFSET_PAGE_UP)
        elif self.page_requested and payload == OFFSET_PAGE_LED:
            self.ready = True
        elif payload == OFFSET_PAGE_LED_OFF:
            self.ready = False
        return ()

    def relative_payload(self, delta):
        if not self.ready:
            raise RuntimeError("Master Offset page has not been confirmed")
        if type(delta) is not int or not -64 <= delta <= 63 or delta == 0:
            raise ValueError("Master Offset requires a nonzero signed seven-bit integer delta")
        return bytes((0x55, 0x23, delta & 0x7F))


class Decoder:
    """Recognize frames across TCP receive boundaries and recover after noise."""

    def __init__(self):
        self.pending = bytearray()

    def feed(self, data):
        for byte in data:
            if byte == PREFIX[0]:
                self.pending[:] = (byte,)
            elif not self.pending:
                continue
            elif byte == TERMINATOR:
                payload = bytes(self.pending[len(PREFIX):])
                self.pending.clear()
                if payload:
                    yield payload
            elif not self.accepts(byte):
                self.pending.clear()
            else:
                self.pending.append(byte)

    def accepts(self, byte):
        length = len(self.pending)
        if length < len(PREFIX):
            return byte == PREFIX[length]
        return length < MAX_FRAME - 1


def serve_connection(connection, deadline, answer_id, step, control="sizing"):
    decoder = Decoder()
    offset = OffsetSession() if control == "offset" and step is not None else None
    mode_seen = False
    id_answered = False
    step_sent = False
    while time.monotonic() < deadline:
        connection.settimeout(max(0.001, deadline - time.monotonic()))
        try:
            data = connection.recv(4096)
        except TimeoutError:
            break
        if not data:
            break
        print("RX", data.hex(" ").upper(), flush=True)
        for payload in decoder.feed(data):
            responses = ()
            if offset is not None:
                responses = offset.receive(payload)
                if offset.ready and not step_sent:
                    responses += (offset.relative_payload(step),)
                    step_sent = True
            elif payload == SET_MODE:
                mode_seen = True
            elif answer_id and mode_seen and not id_answered and payload == ID_REQUEST:
                responses = (ID_RESPONSE,)
                id_answered = True
            elif step is not None and id_answered and not step_sent and payload == STARTUP_LED:
                responses = (encoder_step(step),)
                step_sent = True
            for response in responses:
                packet = encode(response)
                connection.sendall(packet)
                print("TX", packet.hex(" ").upper(), flush=True)

    if step is not None and not step_sent:
        print("Expected startup or page confirmation did not arrive. No encoder step sent.")
        return 2
    if answer_id and offset is None and not id_answered:
        print("Expected mode and ID request did not arrive.")
        return 2
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="TCP port (default: ephemeral)")
    parser.add_argument("--timeout", type=int, default=15, help="total seconds to listen (1–60)")
    parser.add_argument("--answer-id", action="store_true", help="send the synthetic device descriptor")
    parser.add_argument("--step", type=int, choices=(-1, 1), help="send one encoder step after setup")
    parser.add_argument("--control", choices=("sizing", "offset"), default="sizing")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    if not 1 <= args.timeout <= 60:
        parser.error("--timeout must be between 1 and 60")
    if args.step is not None and not args.answer_id:
        parser.error("--step requires --answer-id")

    deadline = time.monotonic() + args.timeout
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((LOOPBACK, args.port))
        listener.listen(1)
        listener.settimeout(args.timeout)
        print(f"LISTEN {LOOPBACK}:{listener.getsockname()[1]}", flush=True)
        try:
            connection, _ = listener.accept()
        except TimeoutError:
            print("No TCP connection received.")
            return 2
        with connection:
            return serve_connection(connection, deadline, args.answer_id, args.step, args.control)


if __name__ == "__main__":
    raise SystemExit(main())

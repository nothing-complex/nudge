"""Optional, manual Linux process check. Run the installed file with python3.12 -ISB.

No Nudge imports, requests, subprocesses or files to maintain. One pinned Studio
process, a local socket and a fresh snapshot for the same desktop UID only.
"""
import json
import os
from pathlib import Path
import socket
import struct
import sys


def identity(target):
    uid = next(line.split()[1:] for line in (target / "status").read_text().splitlines()
               if line.startswith("Uid:"))
    exe = (target / "exe").readlink()
    if len(uid) != 4 or len(set(uid)) != 1 or int(uid[0]) <= 0 or exe.name != "resolve" or not exe.is_absolute():
        raise ValueError("Select the running desktop user's Resolve PID")
    start = (target / "stat").read_text().rsplit(")", 1)[1].split()[19]
    return int(uid[0]), str(exe), start


def single(target, executable):
    for other in target.parent.iterdir():
        if not other.name.isdecimal() or other == target:
            continue
        try:
            path = (other / "exe").readlink()
            if path.name not in ("resolve", "resolve (deleted)"):
                continue
            if (str(path) == executable and (other / "comm").read_text().strip() == "resolve monitor"
                    and any(line.split() == ["PPid:", target.name]
                            for line in (other / "status").read_text().splitlines())):
                continue
            return False
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError:
            return False
    return True


def panel_inodes(target, uid):
    owned = set()
    for fd in (target / "fd").iterdir():
        try:
            value = os.readlink(fd)
        except FileNotFoundError:
            continue
        if value.startswith("socket:["):
            owned.add(value[8:-1])
    matches = []
    for table, addr in (("tcp", "0100007F"), ("tcp6", "0000000000000000FFFF00000100007F")):
        try:
            rows = (target / "net" / table).read_text().splitlines()[1:]
        except FileNotFoundError:
            continue
        for line in rows:
            row = line.split()
            if (len(row) >= 10 and row[3] == "01" and row[7] == str(uid) and row[9] in owned
                    and row[1].startswith(addr + ":") and row[2] == addr + ":4F63"):
                matches.append(row[9])
    return matches


def serve(pid):
    if os.geteuid() != 0 or pid < 2 or not (sys.flags.isolated and sys.flags.no_site):
        raise SystemExit("Use sudo python3.12 -ISB with the installed verifier and one Resolve PID")
    target = Path("/proc") / str(pid)
    pinned = identity(target)
    uid, exe, start = pinned
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
        server.bind("\0nudge-verify-" + str(uid))
        server.listen(4)
        server.settimeout(1)
        print(f"Checking Resolve PID {pid} for UID {uid}. Ctrl+C stops verification.", flush=True)
        while identity(target) == pinned:
            try:
                client, _ = server.accept()
            except TimeoutError:
                continue
            with client:
                if struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != uid:
                    continue
                client.settimeout(.05)
                result = [pid, uid, exe, start, single(target, exe), panel_inodes(target, uid)]
                if identity(target) != pinned:
                    return
                try:
                    client.send(json.dumps(result).encode())
                except OSError:
                    continue


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdecimal():
        raise SystemExit("Supply the PID shown for the main Resolve process")
    try:
        serve(int(sys.argv[1]))
    except (KeyboardInterrupt, FileNotFoundError, ProcessLookupError):
        pass

"""On-demand foreground queries to Plasma 6's compositor on its session bus."""

import asyncio
from concurrent.futures import TimeoutError as FutureTimeout
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from uuid import UUID, uuid4

from element_linux_focus import resolve_executable, verified_project

PATH = "/org/nudge/Focus"
INTERFACE = "org.nudge.Focus"

# KWin initiates each exchange. Nudge returns the next ticket when it needs a reading.
# The compositor then samples its active window and sends the result for that ticket.
SCRIPT = """
function sample(ticket) {
    if (typeof ticket !== "string") return;
    const w = workspace.activeWindow;
    const project = w && w.normalWindow && !w.transient && !w.modal &&
        !w.lockScreen && !workspace.showingDesktop &&
        /^DaVinci Resolve( Studio)? - /.test(w.caption);
    const value = project ? [String(w.internalId), w.pid, w.caption] : null;
    callDBus(SERVICE, "/org/nudge/Focus", "org.nudge.Focus", "Exchange",
             String(ticket), JSON.stringify(value), sample);
}
sample("");
"""


class KWinProject:
    def __init__(self):
        try:
            from dbus_next import Message, MessageType
            from dbus_next.aio import MessageBus
        except ImportError as error:
            raise OSError("KDE Wayland requires dbus-next for the Python running Nudge") from error
        self.Message, self.Type, self.Bus = Message, MessageType, MessageBus
        self.executable = resolve_executable()
        self.plugin = "nudge-focus-" + uuid4().hex
        self.loop = asyncio.new_event_loop()
        self.ready = Event()
        self.thread = Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        self.bus = self.scripting = self.waiting = None
        self.pending = {}
        self.files = TemporaryDirectory(prefix="nudge-kwin-")
        try:
            self.submit(self.start()).result(timeout=5)
            if not self.ready.wait(2):
                raise OSError("KWin did not answer the Nudge focus check")
        except Exception as error:
            self.close()
            raise OSError(f"Cannot verify the KDE Plasma 6 desktop: {error}") from error

    def submit(self, coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop)

    async def call(self, destination, path, interface, member, signature="", body=None):
        message = self.Message(destination=destination, path=path, interface=interface,
                               member=member, signature=signature, body=body or [])
        reply = await asyncio.wait_for(self.bus.call(message), 1.5)
        if reply.message_type != self.Type.METHOD_RETURN:
            raise OSError(reply.error_name or "D-Bus call failed")
        return reply.body

    async def start(self):
        self.bus = await self.Bus().connect()
        self.owner, = await self.call("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                      "org.freedesktop.DBus", "GetNameOwner", "s", ["org.kde.KWin"])
        self.bus.add_message_handler(self.exchange)
        script = Path(self.files.name) / "focus.js"
        script.write_text(SCRIPT.replace("SERVICE", json.dumps(self.bus.unique_name)), encoding="utf-8")
        script_id, = await self.call(self.owner, "/Scripting", "org.kde.kwin.Scripting",
                                     "loadScript", "ss", [str(script), self.plugin])
        if script_id < 0:
            raise OSError("KWin could not load its temporary Nudge focus script")
        self.scripting = script_id
        await self.call(self.owner, f"/Scripting/Script{script_id}", "org.kde.kwin.Script", "run")

    def exchange(self, message):
        if (message.message_type != self.Type.METHOD_CALL or message.sender != self.owner
                or message.path != PATH or message.interface != INTERFACE
                or message.member != "Exchange" or message.signature != "ss"):
            return False
        ticket, snapshot = message.body
        request = self.pending.pop(ticket, None)
        if request is not None and not request.done():
            request.set_result(snapshot)
        self.waiting = message
        self.ready.set()
        self.dispatch()
        # Renew an idle exchange before the compositor's D-Bus timeout.
        if self.waiting is message:
            self.loop.call_later(5, self.renew, message)
        return True

    def renew(self, message):
        if self.waiting is message:
            self.answer("")

    def answer(self, ticket):
        message, self.waiting = self.waiting, None
        self.bus.send(self.Message.new_method_return(message, "s", [ticket]))

    def dispatch(self):
        if self.waiting and self.pending:
            self.answer(next(iter(self.pending)))

    async def snapshot(self):
        ticket = uuid4().hex
        future = self.loop.create_future()
        self.pending[ticket] = future
        self.dispatch()
        try:
            raw = await asyncio.wait_for(future, 0.15)
            data = json.loads(raw)
            if isinstance(data, list) and len(data) == 3:
                # The project may remain the active surface behind the session locker.
                locked = await self.call("org.freedesktop.ScreenSaver", "/ScreenSaver",
                                         "org.freedesktop.ScreenSaver", "GetActive")
                if locked == [False]:
                    return verified_project(UUID(data[0]).int, data[1], data[2], self.executable)
        finally:
            self.pending.pop(ticket, None)

    def __call__(self):
        request = self.submit(self.snapshot())
        try:
            return request.result(timeout=0.2)
        except (FutureTimeout, OSError, TypeError, ValueError, AttributeError, EOFError):
            request.cancel()
            return None

    async def stop(self):
        try:
            if self.scripting is not None:
                await self.call(self.owner, "/Scripting", "org.kde.kwin.Scripting",
                                "unloadScript", "s", [self.plugin])
        finally:
            if self.bus is not None:
                self.bus.disconnect()

    def close(self):
        try:
            self.submit(self.stop()).result(timeout=2)
        except Exception:
            pass
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join()
            self.loop.close()
            self.files.cleanup()

"""Exercise the quick menu and an isolated session bus without using a panel."""
import asyncio
import os
import shutil
import subprocess
import sys
import unittest
from importlib.util import find_spec
from unittest.mock import Mock, patch

from element_linux_session import LinuxSession
from element_linux_tray import LinuxTray
from element_settings import Preferences


class TrayTest(unittest.TestCase):
    def setUp(self):
        self.session = LinuxSession()
        self.session.preferences = lambda: Preferences(mf_color_offset=False, mf_cursor="off")
        self.tray = LinuxTray(self.session)

    def test_quick_actions_use_bridge_queue(self):
        for key, command in ((7, ("mf_color_offset", True)), (23, ("mf_cursor", "scroll")),
                             (10, ("offset_speed", .1)), (5, ("screensaver", False))):
            self.tray.choose(key)
            self.assertEqual(self.session.commands.get_nowait(), command)
        self.tray.choose(4)
        self.assertTrue(self.session.requested())
        self.tray.choose(30)
        self.assertTrue(self.session.exiting.is_set())

    def test_no_hidden_or_stale_actions(self):
        self.session.devices = {"ripple"}
        self.assertEqual([i.id for i in self.tray.items()], [1, 2, 3, 4, 9, 30])
        self.tray.choose(5)
        self.tray.choose(7)
        self.session.devices = {"mf", "ripple"}
        self.session.settings_window = Mock()
        self.tray.choose(23)
        self.tray.choose(999)
        self.assertTrue(self.session.commands.empty())
        self.assertFalse(next(i for i in self.tray.items() if i.id == 6).enabled)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("dbus-run-session")
                         and find_spec("dbus_next"), "needs a private session bus")
    def test_desktop_protocol(self):
        subprocess.run(["dbus-run-session", "--", sys.executable, "-B", "-c",
                        "import asyncio, test_linux_tray as t; asyncio.run(t.exercise())"],
                       timeout=15, check=True)

    @unittest.skipUnless(os.environ.get("NUDGE_TEST_VIRTUAL_X11") == "1", "needs private X display")
    def test_xembed_icon(self):
        from Xlib import display, X
        from Xlib.protocol import event
        from element_linux_xtray import Dock

        host = display.Display()
        self.addCleanup(host.close)
        root = host.screen().root
        owner = root.create_window(0, 0, 48, 48, 0, X.CopyFromParent)
        owner.set_selection_owner(host.intern_atom("_NET_SYSTEM_TRAY_S0"), X.CurrentTime)
        owner.map()
        host.sync()
        dock = Dock()
        self.addCleanup(dock.close)
        self.assertFalse(dock.poll(self.tray, None))
        dock.d.sync()
        host.sync()
        self.assertTrue(host.pending_events())
        msg = host.next_event()
        self.assertEqual(msg.type, X.ClientMessage)
        icon = host.create_resource_object("window", msg.data[1][2])
        self.assertEqual(icon.get_wm_name(), "Nudge")
        icon.reparent(owner, 0, 0)
        icon.map()
        host.sync()
        dock.d.sync()
        self.assertTrue(dock.poll(self.tray, None))
        dock.d.sync()
        self.assertGreater(len(set(icon.get_image(0,0,24,24,X.ZPixmap,0xffffffff).data)), 8)
        for key, event_flag in [(3,self.tray.context),(1,self.session.open_settings)]:
            icon.send_event(event.ButtonRelease(window=icon, root=root, child=X.NONE, time=X.CurrentTime,
                root_x=5,root_y=5,event_x=5,event_y=5,state=0,detail=key,same_screen=1))
            host.sync()
            dock.d.sync()
            self.assertTrue(dock.poll(self.tray, None))
            self.assertTrue(event_flag.is_set())

    @unittest.skipUnless(os.environ.get("NUDGE_TEST_VIRTUAL_X11") == "1", "needs private X display")
    def test_no_host_window(self):
        import tkinter as tk
        original = tk.Tk
        invoked = []
        def create(**kwargs):
            root = original(**kwargs)
            def click():
                box, = root.winfo_children()
                button = next(w for w in box.winfo_children() if w.winfo_class() == "TButton")
                button.invoke()
                invoked.append(True)
            root.after(100, click)
            root.after(1200, self.session.exiting.set)
            return root
        with patch.object(tk, "Tk", create):
            self.tray.fallback(lambda: False)
        self.assertTrue(invoked)
        self.assertTrue(self.session.open_settings.is_set())


async def exercise():
    from dbus_next import MessageType, Variant
    from dbus_next.aio import MessageBus
    from dbus_next.service import ServiceInterface, dbus_property
    from dbus_next.constants import PropertyAccess
    from element_linux_notifier import WATCHER, MENU, ITEM, serve

    class Watcher(ServiceInterface):
        @dbus_property(access=PropertyAccess.READ)
        def IsStatusNotifierHostRegistered(self) -> 'b':
            return True

    bus = await MessageBus().connect()
    bus.export("/StatusNotifierWatcher", Watcher(WATCHER))
    calls = asyncio.Queue()
    def register(message):
        if (message.message_type == MessageType.METHOD_CALL and message.interface == WATCHER
                and message.member == "RegisterStatusNotifierItem"):
            from dbus_next import Message
            calls.put_nowait((message.sender, message.body))
            return Message.new_method_return(message)
    bus.add_message_handler(register)
    await bus.request_name(WATCHER)
    tray = LinuxTray(LinuxSession())
    tray.session.preferences = lambda: Preferences()
    task = asyncio.create_task(serve(tray))
    try:
        name, args = await asyncio.wait_for(calls.get(), 3)
        assert args == ["/StatusNotifierItem"]
        async def interface(path, label):
            obj = bus.get_proxy_object(name, path, await bus.introspect(name, path))
            return obj.get_interface(label)
        item = await interface(args[0], ITEM)
        assert await item.get_icon_name() == "nudge-element"
        await item.call_activate(0, 0)
        assert tray.session.open_settings.is_set()
        menu = await interface(await item.get_menu(), MENU)
        rev, tree = await menu.call_get_layout(0, -1, [])
        labels = [v.value[1]["label"].value for v in tree[2] if "label" in v.value[1]]
        assert "Settings…" in labels and "Exit Nudge" in labels
        await menu.call_event(23, "clicked", Variant("i", 0), 0)
        assert tray.session.commands.get_nowait() == ("mf_cursor", "scroll")
        tray.session.devices = {"ripple"}
        await menu.call_about_to_show(0)
        revision, tree = await menu.call_get_layout(0, 1, [])
        assert revision > rev and 6 not in [v.value[0] for v in tree[2]] and tray.registered.is_set()
        await menu.call_event(30, "clicked", Variant("i", 0), 0)
        assert tray.session.exiting.is_set()
    finally:
        tray.stopped.set()
        await task
        bus.disconnect()

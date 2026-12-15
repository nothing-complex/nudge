"""StatusNotifierItem and DBusMenu on the current desktop's session bus."""
import asyncio

from dbus_next import DBusError, Message, MessageType, Variant
from dbus_next.aio import MessageBus
from dbus_next.constants import PropertyAccess
from dbus_next.service import ServiceInterface, dbus_property, method, signal

from element_linux_tray import Item
from element_settings import APP_VERSION

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
MENU = "com.canonical.dbusmenu"
read = dbus_property(access=PropertyAccess.READ)


class Notifier(ServiceInterface):
    def __init__(self, tray):
        super().__init__(ITEM)
        self.tray = tray

    @read
    def Id(self) -> 's':
        return "nudge-element"

    @read
    def Title(self) -> 's':
        return "Nudge"

    @read
    def Category(self) -> 's':
        return "Hardware"

    @read
    def Status(self) -> 's':
        return "Active"

    @read
    def WindowId(self) -> 'i':
        return 0

    @read
    def IconName(self) -> 's':
        return "nudge-element"

    @read
    def ToolTip(self) -> '(sa(iiay)ss)':
        return ["nudge-element", [], "Nudge " + APP_VERSION, self.tray.session.status]

    @read
    def Menu(self) -> 'o':
        return "/Menu"

    @read
    def ItemIsMenu(self) -> 'b':
        return False

    @signal()
    def NewToolTip(self):
        pass

    @method()
    def Activate(self, x: 'i', y: 'i'):
        self.tray.choose(4)

    @method()
    def SecondaryActivate(self, x: 'i', y: 'i'):
        self.tray.choose(4)

    @method()
    def ContextMenu(self, x: 'i', y: 'i'):
        self.tray.context.set()

    @method()
    def Scroll(self, delta: 'i', orientation: 's'):
        pass


def properties(item, names):
    props = {"enabled": Variant("b", item.enabled), "visible": Variant("b", True)}
    if item.label:
        props["label"] = Variant("s", item.label)
    elif item.id:
        props["type"] = Variant("s", "separator")
    if item.children:
        props["children-display"] = Variant("s", "submenu")
    if item.checked is not None:
        props["toggle-type"] = Variant("s", "radio" if item.id >= 10 else "checkmark")
        props["toggle-state"] = Variant("i", int(item.checked))
    return {k: v for k, v in props.items() if not names or k in names}


def layout(item, depth, names):
    return [item.id, properties(item, names), [
        Variant("(ia{sv}av)", layout(child, depth-1, names)) for child in item.children if depth
    ]]


class Menu(ServiceInterface):
    def __init__(self, tray):
        super().__init__(MENU)
        self.tray = tray
        self.revision = 1
        self.update()

    def update(self):
        root = Item(0, children=self.tray.items())
        if root == getattr(self, "root", None):
            return False
        self.root = root
        self.entries = {i.id: i for row in root.children for i in (row, *row.children)}
        self.entries[0] = root
        self.revision += 1
        self.LayoutUpdated(self.revision, 0)
        return True

    @read
    def Version(self) -> 'u':
        return 4

    @read
    def TextDirection(self) -> 's':
        return "ltr"

    @read
    def Status(self) -> 's':
        return "normal"

    @read
    def IconThemePath(self) -> 'as':
        return []

    @method()
    def GetLayout(self, parent: 'i', depth: 'i', names: 'as') -> 'u(ia{sv}av)':
        if parent not in self.entries:
            raise DBusError(MENU + ".InvalidMenuItem", "No such item")
        return [self.revision, layout(self.entries[parent], depth, names)]

    @method()
    def GetGroupProperties(self, ids: 'ai', names: 'as') -> 'a(ia{sv})':
        return [[key, properties(self.entries[key], names)] for key in ids or self.entries if key in self.entries]

    @method()
    def GetProperty(self, key: 'i', name: 's') -> 'v':
        if key in self.entries and (value := properties(self.entries[key], [name]).get(name)):
            return value
        raise DBusError(MENU + ".InvalidProperty", "No such property")

    def click(self, key, event):
        if key in self.entries and event == "clicked" and self.entries[key].enabled:
            self.tray.choose(key)

    @method()
    def Event(self, key: 'i', event: 's', data: 'v', timestamp: 'u'):
        self.click(key, event)

    @method()
    def EventGroup(self, events: 'a(isvu)') -> 'ai':
        for key, event, _, _ in events:
            self.click(key, event)
        return [e[0] for e in events if e[0] not in self.entries]

    @method()
    def AboutToShow(self, key: 'i') -> 'b':
        return self.update()

    @method()
    def AboutToShowGroup(self, ids: 'ai') -> 'aiai':
        return [[i for i in ids if i in self.entries] if self.update() else [],
                [i for i in ids if i not in self.entries]]

    @signal()
    def LayoutUpdated(self, revision, parent) -> 'ui':
        return [revision, parent]


async def serve(tray):
    bus = await asyncio.wait_for(MessageBus().connect(), 2)
    try:
        item, menu = Notifier(tray), Menu(tray)
        bus.export("/StatusNotifierItem", item)
        bus.export("/Menu", menu)
        owner = None
        next_check = 0
        # A shell restart replaces the watcher. Register once per owner, and
        # only hide the fallback when the watcher has a real display host.
        while not tray.stopped.is_set() and bus.connected:
            now = asyncio.get_running_loop().time()
            if now >= next_check:
                try:
                    reply = await asyncio.wait_for(bus.call(Message(
                        destination=WATCHER, path="/StatusNotifierWatcher",
                        interface="org.freedesktop.DBus.Properties", member="Get",
                        signature="ss", body=[WATCHER, "IsStatusNotifierHostRegistered"])), .55)
                    if reply.message_type != MessageType.METHOD_RETURN or not reply.body[0].value:
                        owner = None
                    elif reply.sender != owner:
                        result = await asyncio.wait_for(bus.call(Message(
                            destination=reply.sender, path="/StatusNotifierWatcher", interface=WATCHER,
                            member="RegisterStatusNotifierItem", signature="s", body=["/StatusNotifierItem"])), .55)
                        owner = reply.sender if result.message_type == MessageType.METHOD_RETURN else None
                except asyncio.TimeoutError:
                    owner = None
                if owner:
                    tray.registered.set()
                else:
                    tray.registered.clear()
                next_check = now + 2
            if menu.update():
                item.NewToolTip()
            await asyncio.sleep(.2)
    finally:
        bus.disconnect()

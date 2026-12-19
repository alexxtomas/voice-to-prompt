"""OS-level shortcut edges and paste. Register only the chosen chord."""
import sys

from PySide6.QtCore import QSocketNotifier, QTimer, Qt
from PySide6.QtWidgets import QApplication


DEFAULT = "Ctrl+Shift+Space" if sys.platform == "darwin" else "Ctrl+Alt+Space"
KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


MODIFIER_KEYS = {
    Qt.Key_Control: Qt.ControlModifier, Qt.Key_Meta: Qt.MetaModifier,
    Qt.Key_Alt: Qt.AltModifier, Qt.Key_Shift: Qt.ShiftModifier,
}
MODIFIERS = [("Meta", Qt.MetaModifier), ("Ctrl", Qt.ControlModifier),
             ("Alt", Qt.AltModifier), ("Shift", Qt.ShiftModifier)]
MAC_LABELS = {"Ctrl": "⌘", "Shift": "⇧", "Alt": "⌥", "Meta": "⌃", "Option": "⌥  Option"}
SPECIAL = {
    Qt.Key_Space: "Space", Qt.Key_Return: "Return", Qt.Key_Backspace: "BackSpace",
    Qt.Key_Left: "Left", Qt.Key_Right: "Right", Qt.Key_Up: "Up", Qt.Key_Down: "Down",
    **{Qt.Key_F1 + i: f"F{i+1}" for i in range(19)},
}


def modifier_label(mods):
    names = [name for name, mask in MODIFIERS if mods & mask]
    return display_chord("+".join(names))


def chord(event):
    key, mods = event.key(), event.modifiers()
    if not (mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)
            or Qt.Key_F1 <= key <= Qt.Key_F19):
        return None
    name = SPECIAL.get(key)
    if 0 < key <= 127 and chr(key) in KEYS:
        name = chr(key)
    if sys.platform == "darwin" and event.nativeModifiers() and not name:
        # Option can turn a letter into a symbol or a dead key on macOS.
        name = next((k for k, code in Mac.codes.items() if code == event.nativeVirtualKey()), None)
    if name:
        return "+".join([part for part, mask in MODIFIERS if mods & mask] + [name])
    return None


def display_chord(value):
    parts = value.split("+")
    if sys.platform == "darwin":
        return "  ".join(MAC_LABELS.get(p, p) for p in parts)
    return " + ".join(parts)


def integration(callback):
    if sys.platform == "darwin":
        return Mac(callback)
    if QApplication.platformName() == "xcb":
        return X11(callback)
    raise RuntimeError("Global shortcuts require macOS or X11. Use the record button here.")


def check_focus():
    """Run the Mac focus checks without opening windows, recording, or pasting."""
    from concurrent.futures import ThreadPoolExecutor
    import time
    import ApplicationServices as ax

    if not ax.AXIsProcessTrusted():
        print("Accessibility permission missing")
        return 1
    pid = Mac.front_pid()
    if not pid:
        print("No foreground app")
        return 1
    with ThreadPoolExecutor(max_workers=1) as reader:
        start = time.monotonic()
        initial = reader.submit(Mac.initial_field, pid, Mac.activity()).result()
        print("Initial query (ms):", round(1000 * (time.monotonic() - start)))
    time.sleep(0.5)
    current = Mac.read_field(Mac.front_pid())
    matched = bool(initial and current == initial and Mac.front_pid() == pid)
    print("Initial field:", bool(initial), "Final field:", bool(current), "Match:", matched)
    if Mac.front_pid() == pid:
        app = ax.AXUIElementCreateApplication(pid)
        status, field = ax.AXUIElementCopyAttributeValue(app, ax.kAXFocusedUIElementAttribute, None)
        if not status and field is not None:
            _, role = ax.AXUIElementCopyAttributeValue(field, ax.kAXRoleAttribute, None)
            print("Focused role:", role)
    return 0 if matched else 1


class X11:
    def __init__(self, callback):
        from Xlib import display

        self.display = display.Display()
        self.root = self.display.screen().root
        self.notifier = QSocketNotifier(self.display.fileno(), QSocketNotifier.Read)
        self.notifier.activated.connect(self.events)
        self.callback = callback
        self.release = QTimer(singleShot=True, interval=40)
        self.release.timeout.connect(self.released)
        self.down = False
        self.binding = None

    def released(self):
        if self.down:
            self.down = False
            self.callback("up")

    def events(self, *_):
        from Xlib import X

        while self.display.pending_events():
            event = self.display.next_event()
            if not self.binding or getattr(event, "detail", None) != self.binding[0]:
                continue
            if event.type == X.KeyPress:
                # A queued double tap may arrive in the same event-loop turn.
                # X11 auto-repeat pairs have matching server timestamps.
                if self.release.isActive() and (event.time - self.release_time) % 2**32 > 2:
                    self.released()
                self.release.stop()
                if not self.down:
                    self.down = True
                    self.callback("down")
            elif event.type == X.KeyRelease:
                self.release_time = event.time
                self.release.start()

    def bind(self, shortcut):
        from Xlib import X, XK, error

        parts = shortcut.split("+")
        name = parts[-1]
        symbol = name.lower() if len(name) == 1 or name == "Space" else name
        key = self.display.keysym_to_keycode(XK.string_to_keysym(symbol))
        masks = {"Ctrl": X.ControlMask, "Alt": X.Mod1Mask, "Shift": X.ShiftMask, "Meta": X.Mod4Mask}
        mods = sum(masks[p] for p in parts[:-1])
        if not key:
            return False
        if self.binding == (key, mods):
            return True
        errors = error.CatchError()
        for lock in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
            self.root.grab_key(key, mods | lock, False, X.GrabModeAsync, X.GrabModeAsync, onerror=errors)
        self.display.sync()
        if errors.get_error():
            self.unbind(key, mods)
            return False
        if self.binding:
            self.unbind(*self.binding)
        self.binding = (key, mods)
        self.release.stop()
        self.down = False
        return True

    def unbind(self, key, mods):
        from Xlib import X

        for lock in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
            self.root.ungrab_key(key, mods | lock)
        self.display.flush()

    def target(self):
        window = self.display.get_input_focus().focus
        return getattr(window, "id", None)

    def paste(self):
        from Xlib import X, XK
        from Xlib.ext.xtest import fake_input

        for key, event in [("Control_L", X.KeyPress), ("v", X.KeyPress),
                           ("v", X.KeyRelease), ("Control_L", X.KeyRelease)]:
            fake_input(self.display, event, self.display.keysym_to_keycode(XK.string_to_keysym(key)))
        self.display.flush()

    def close(self):
        self.release.stop()
        self.notifier.setEnabled(False)
        self.display.close()


class Mac:
    # Carbon RegisterEventHotKey works without a global keyboard listener.
    # Physical ANSI keys, indexed by macOS virtual key code.
    codes = {key: i for i, key in enumerate("ASDFHGZXCV BQWERYT123465=97-80]OU[IP LJ K    NM")
             if key in KEYS}
    codes.update(Space=49, Return=36, BackSpace=51, Left=123, Right=124, Down=125, Up=126)
    codes.update({f"F{i}": code for i, code in enumerate(
        (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111, 105, 107, 113, 106, 64, 79, 80), 1
    )})

    def __init__(self, callback):
        import ctypes as c

        class Pair(c.Structure):
            _fields_ = [("first", c.c_uint32), ("second", c.c_uint32)]

        self.Pair = Pair
        self.carbon = lib = c.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        pointer = c.c_void_p
        lib.GetApplicationEventTarget.restype = pointer
        self.app = lib.GetApplicationEventTarget()
        handler = c.CFUNCTYPE(c.c_int32, pointer, pointer, pointer)
        lib.InstallEventHandler.argtypes = [pointer, handler, c.c_uint32, c.POINTER(Pair), pointer, c.POINTER(pointer)]
        lib.RegisterEventHotKey.argtypes = [c.c_uint32, c.c_uint32, Pair, pointer, c.c_uint32, c.POINTER(pointer)]
        lib.UnregisterEventHotKey.argtypes = lib.RemoveEventHandler.argtypes = [pointer]
        lib.GetEventParameter.argtypes = [pointer, c.c_uint32, c.c_uint32, pointer,
                                         c.c_uint32, pointer, c.POINTER(Pair)]
        self.handler = pointer()
        self.escape = None
        self.binding = None
        self.shortcut = None
        self.serial = 0
        self.callback = callback
        self.capturing = False
        self.pending = None
        self.held_key = None
        self.chord_down = False
        self.monitors = []
        self.trusted = False
        from concurrent.futures import ThreadPoolExecutor
        self.focus_reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Focus")

        lib.GetEventKind.argtypes = [pointer]
        lib.GetEventKind.restype = c.c_uint32

        @handler
        def pressed(_, event, context):
            down = lib.GetEventKind(event) == 5
            identifier = Pair()
            if lib.GetEventParameter(event, int.from_bytes(b"----"), int.from_bytes(b"hkid"),
                                     None, c.sizeof(identifier), None, c.byref(identifier)):
                return -9874  # eventNotHandledErr
            if identifier.first != int.from_bytes(b"VtPr"):
                return -9874
            if identifier.second == 0:
                if down and self.escape:
                    QTimer.singleShot(0, lambda: callback("discard"))
                return 0
            if self.binding and down != self.chord_down:
                self.chord_down = down
                edge = "down" if down else "up"
                QTimer.singleShot(0, lambda: callback(edge))
            return 0

        self.pressed = pressed
        # kEventHotKeyPressed and kEventHotKeyReleased
        keyboard = int.from_bytes(b"keyb")
        events = (Pair * 2)(Pair(keyboard, 5), Pair(keyboard, 6))
        if lib.InstallEventHandler(self.app, pressed, 2, events, None, c.byref(self.handler)):
            raise RuntimeError("Could not install the macOS shortcut handler.")

    def listen_for_cancel(self, enabled):
        # Capture Escape only during an external recording. No general key listener.
        import ctypes as c

        if QApplication.platformName() != "cocoa":
            return
        if enabled and not self.escape:
            binding = c.c_void_p()
            identifier = self.Pair(int.from_bytes(b"VtPr"), 0)
            if not self.carbon.RegisterEventHotKey(53, 0, identifier, self.app, 0, c.byref(binding)):
                self.escape = binding
        elif not enabled and self.escape:
            self.carbon.UnregisterEventHotKey(self.escape)
            self.escape = None

    def access_granted(self):
        import ApplicationServices as ax

        granted = ax.AXIsProcessTrusted()
        if granted != self.trusted and self.monitors:
            self.stop_watching()
            self.watch_modifiers()
        self.trusted = granted
        return granted

    def request_access(self):
        import ApplicationServices as ax
        from AppKit import NSWorkspace, NSURL

        ax.AXIsProcessTrustedWithOptions({ax.kAXTrustedCheckOptionPrompt: True})
        uri = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
        NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(uri))

    def watch_modifiers(self):
        # Carbon cannot register a modifier on its own. AppKit reports the
        # physical Fn and left/right Option keys as flagsChanged instead.
        import AppKit as ns

        if self.monitors:
            return

        def handle(event, external):
            kind = event.type()
            if kind == ns.NSEventTypeFlagsChanged:
                self.modifier_event(event, external)
            elif kind != ns.NSEventTypeSystemDefined or event.subtype() == 8:
                # A click, a key or a media key turns a tap into a combination.
                self.interrupt_modifier()

        def local(event):
            handle(event, False)
            return event

        def outside(event):
            if not self.capturing and QApplication.platformName() != "offscreen":
                handle(event, True)

        flags = ns.NSEventMaskFlagsChanged | ns.NSEventMaskSystemDefined
        local_mask = (flags | ns.NSEventMaskKeyDown | ns.NSEventMaskLeftMouseDown |
                      ns.NSEventMaskRightMouseDown | ns.NSEventMaskOtherMouseDown | ns.NSEventMaskScrollWheel)
        self.monitors = [
            ns.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(local_mask, local),
            ns.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(flags, outside),
        ]

    @staticmethod
    def activity():
        # Check event counts without collecting any text from other apps.
        import Quartz as cg

        return tuple(cg.CGEventSourceCounterForEventType(cg.kCGEventSourceStateCombinedSessionState, kind)
                     for kind in (cg.kCGEventKeyDown, cg.kCGEventLeftMouseDown,
                                  cg.kCGEventRightMouseDown, cg.kCGEventOtherMouseDown,
                                  cg.kCGEventScrollWheel))

    def interrupt_modifier(self):
        if self.pending:
            self.pending = None
            if not self.capturing:
                self.callback("cancel")

    def modifier_event(self, event, external):
        import Quartz as cg

        code = event.keyCode()
        tap = {63: "Fn", 58: "Option", 61: "Option"}.get(code)
        flags = event.modifierFlags() & (cg.kCGEventFlagMaskAlternate | cg.kCGEventFlagMaskSecondaryFn |
                                         cg.kCGEventFlagMaskCommand | cg.kCGEventFlagMaskControl |
                                         cg.kCGEventFlagMaskShift)
        # Once the hold has been recognized, scrolling or clicking to
        # change focus must not discard an entire dictation.
        if self.held_key is not None:
            if code == self.held_key:
                self.held_key = None
                self.callback("up")
            return
        if self.pending:
            key, counter = self.pending
            if key != code or flags or (counter is not None and counter != self.activity()):
                self.interrupt_modifier()
            else:
                self.pending = None
                if self.capturing:
                    self.callback("capture", tap)
                else:
                    self.callback("up")
            return
        if not tap or not (self.capturing or self.shortcut == tap):
            return
        mask = cg.kCGEventFlagMaskSecondaryFn if tap == "Fn" else cg.kCGEventFlagMaskAlternate
        if flags == mask:
            self.pending = (code, self.activity() if external else None)
            if not self.capturing:
                self.callback("down")

    def accept_hold(self):
        if self.shortcut not in ("Option", "Fn"):
            return True
        if not self.pending or (self.pending[1] is not None and self.pending[1] != self.activity()):
            return False
        self.held_key, self.pending = self.pending[0], None
        return True

    def capture(self, active):
        self.capturing = active
        self.held_key = None
        self.pending = None
        if active:
            self.watch_modifiers()
        elif self.shortcut not in ("Option", "Fn"):
            self.stop_watching()

    def stop_watching(self):
        from AppKit import NSEvent

        for monitor in self.monitors:
            if monitor is not None:
                NSEvent.removeMonitor_(monitor)
        self.monitors.clear()
        if self.pending or self.held_key is not None:
            self.callback("cancel")
        self.held_key = None
        self.pending = None

    def bind(self, shortcut):
        import ctypes as c

        if shortcut == self.shortcut:
            return True
        self.chord_down = False
        if shortcut in ("Fn", "Option"):
            self.watch_modifiers()
            if self.binding:
                self.carbon.UnregisterEventHotKey(self.binding)
                self.binding = None
            self.shortcut = shortcut
            return True
        parts = shortcut.split("+")
        # Qt portable text maps Ctrl to Command and Meta to Control on macOS.
        masks = {"Ctrl": 256, "Shift": 512, "Alt": 2048, "Meta": 4096}
        mods = sum(masks[p] for p in parts[:-1])
        self.serial += 1
        identifier = self.Pair(int.from_bytes(b"VtPr"), self.serial)
        binding = c.c_void_p()
        status = self.carbon.RegisterEventHotKey(
            self.codes[parts[-1]], mods, identifier, self.app, 0, c.byref(binding),
        )
        if status:
            return False
        if self.binding:
            self.carbon.UnregisterEventHotKey(self.binding)
        self.binding, self.shortcut = binding, shortcut
        return True

    @staticmethod
    def front_pid():
        from AppKit import NSWorkspace

        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        return front.processIdentifier() if front else None

    def begin_target(self):
        # Query the original app without blocking the recording animation or key-up.
        return self.focus_reader.submit(self.initial_field, self.front_pid(), self.activity())

    @staticmethod
    def initial_field(pid, activity):
        import time
        import objc
        import ApplicationServices as ax
        from AppKit import NSRunningApplication
        from pathlib import Path

        target = Mac.read_field(pid)
        if target or not pid or not ax.AXIsProcessTrusted():
            return target
        with objc.autorelease_pool():
            running = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            url = running.bundleURL() if running else None
            if not url or not (Path(url.path()) / "Contents/Frameworks/Electron Framework.framework").is_dir():
                return None
            # Electron can initially expose only the window containing the editor.
            if activity != Mac.activity() or Mac.front_pid() != pid:
                return None
            app = ax.AXUIElementCreateApplication(pid)
            ax.AXUIElementSetMessagingTimeout(app, 0.12)
            ax.AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
            time.sleep(0.08)
            target = Mac.accessible_field(ax, pid)
            if activity == Mac.activity() and Mac.front_pid() == pid:
                return target
            return None

    def target(self):
        return self.read_field(self.front_pid())

    @staticmethod
    def read_field(pid):
        import objc
        import ApplicationServices as ax

        if not pid or not ax.AXIsProcessTrusted():
            return None
        with objc.autorelease_pool():
            return Mac.accessible_field(ax, pid)

    @staticmethod
    def accessible_field(ax, pid):
        app = ax.AXUIElementCreateApplication(pid)
        ax.AXUIElementSetMessagingTimeout(app, 0.12)

        def attribute(element, name):
            status, value = ax.AXUIElementCopyAttributeValue(element, name, None)
            return value if status == ax.kAXErrorSuccess else None

        field = attribute(app, ax.kAXFocusedUIElementAttribute)
        if field is None:
            # Some embedded editors publish focus only through the system element.
            system = ax.AXUIElementCreateSystemWide()
            ax.AXUIElementSetMessagingTimeout(system, 0.12)
            field = attribute(system, ax.kAXFocusedUIElementAttribute)
            if field is None or ax.AXUIElementGetPid(field, None) != (0, pid):
                return None
        ax.AXUIElementSetMessagingTimeout(field, 0.12)
        if attribute(field, ax.kAXSubroleAttribute) == "AXSecureTextField":
            return None
        role = attribute(field, ax.kAXRoleAttribute)
        if role not in ("AXTextField", "AXTextArea", "AXComboBox", "AXSearchField"):
            # Chromium can report a selection range even on checkboxes.
            if role not in ("AXGroup", "AXWebArea", "AXUnknown", "AXScrollArea"):
                return None
            if not attribute(field, "AXEditable") and not (
                ax.AXUIElementIsAttributeSettable(field, ax.kAXValueAttribute, None) == (0, True)
                and attribute(field, ax.kAXSelectedTextRangeAttribute) is not None
            ):
                return None
        return pid, field

    def paste(self):
        import Quartz as cg

        for down in (True, False):
            event = cg.CGEventCreateKeyboardEvent(None, 9, down)
            cg.CGEventSetFlags(event, cg.kCGEventFlagMaskCommand)
            cg.CGEventPost(cg.kCGHIDEventTap, event)

    def close(self):
        if self.binding:
            self.carbon.UnregisterEventHotKey(self.binding)
        self.focus_reader.shutdown(wait=False, cancel_futures=True)
        self.listen_for_cancel(False)
        self.carbon.RemoveEventHandler(self.handler)
        self.stop_watching()

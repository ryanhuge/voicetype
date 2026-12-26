"""Run a selective Quartz event tap on the Cocoa main run loop."""
import os
import subprocess

from core.session import Target
from .base import Desktop


class MacOS(Desktop):
    name = "macOS"
    keys = {"RightAlt": 61, "RightCtrl": 62, "F9": 101}

    def __init__(self, settings):
        super().__init__(settings)
        self.tap = None
        self.pressed = False

    def start(self, press, release):
        import Quartz as q
        import CoreFoundation as cf
        from ApplicationServices import AXIsProcessTrusted
        if not AXIsProcessTrusted():
            raise PermissionError("請在系統設定的「隱私權與安全性 → 輔助使用」允許 VoiceType")
        key = self.keys.get(self.settings.get_config()["hotkey"], 61)

        def intercept(proxy, kind, event, refcon):
            if kind in (q.kCGEventTapDisabledByTimeout, q.kCGEventTapDisabledByUserInput):
                q.CGEventTapEnable(self.tap, True)
                if self.pressed:
                    self.pressed = False
                    release()
                return event
            if q.CGEventGetIntegerValueField(event, q.kCGKeyboardEventKeycode) != key:
                return event
            if kind == q.kCGEventFlagsChanged:
                down = q.CGEventSourceKeyState(q.kCGEventSourceStateHIDSystemState, key)
            else:
                down = kind == q.kCGEventKeyDown
            if down != self.pressed:
                self.pressed = down
                (press if down else release)()
            return None

        mask = sum(1 << kind for kind in (q.kCGEventKeyDown, q.kCGEventKeyUp, q.kCGEventFlagsChanged))
        self._intercept = intercept
        self.tap = q.CGEventTapCreate(q.kCGSessionEventTap, q.kCGHeadInsertEventTap,
                                      q.kCGEventTapOptionDefault, mask, intercept, None)
        if not self.tap:
            raise PermissionError("請允許 VoiceType 使用「輸入監控」並重新啟動")
        self.source = cf.CFMachPortCreateRunLoopSource(None, self.tap, 0)
        cf.CFRunLoopAddSource(cf.CFRunLoopGetMain(), self.source, cf.kCFRunLoopCommonModes)
        q.CGEventTapEnable(self.tap, True)

    def stop(self):
        if self.tap:
            import Quartz as q
            import CoreFoundation as cf
            q.CGEventTapEnable(self.tap, False)
            cf.CFRunLoopRemoveSource(cf.CFRunLoopGetMain(), self.source, cf.kCFRunLoopCommonModes)
            cf.CFMachPortInvalidate(self.tap)
            self.tap = None
        self.pressed = False

    def capture(self):
        import ApplicationServices as ax
        from AppKit import NSWorkspace
        from objc import autorelease_pool
        with autorelease_pool():
            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            if not app:
                return None
            pid = app.processIdentifier()
            root = ax.AXUIElementCreateApplication(pid)
            err, element = ax.AXUIElementCopyAttributeValue(root, ax.kAXFocusedUIElementAttribute, None)
            if err or element is None:
                return None
            return Target((pid, element), str(app.localizedName()))

    def copy(self, text):
        subprocess.run(["/usr/bin/pbcopy"], input=text.encode("utf-8"), check=True, timeout=5,
                       env={**os.environ, "LC_ALL": "en_US.UTF-8"})

    def paste(self, target):
        import Quartz as q
        for down in (True, False):
            event = q.CGEventCreateKeyboardEvent(None, 9, down)  # ANSI V
            q.CGEventSetFlags(event, q.kCGEventFlagMaskCommand)
            q.CGEventPost(q.kCGHIDEventTap, event)

    def schedule(self, callback):
        from PyObjCTools.AppHelper import callAfter
        callAfter(callback)

    def run_tray(self, tray):
        # pystray runs setup on a worker. Cocoa UI belongs on the main loop.
        def show(icon):
            self.schedule(lambda: setattr(icon, "visible", True))
        tray.run(setup=show)

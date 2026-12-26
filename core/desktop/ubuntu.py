"""X11 passive key grab, or desktop-provided shortcuts on Wayland."""
import os
import subprocess

from core.session import Target
from .base import Desktop


class Ubuntu(Desktop):
    keys = {"F9": "F9", "RightAlt": "Alt_R", "RightCtrl": "Control_R",
            "CapsLock": "Caps_Lock", "ScrollLock": "Scroll_Lock"}

    def __init__(self, settings):
        super().__init__(settings)
        self.wayland = bool(os.getenv("WAYLAND_DISPLAY") or os.getenv("XDG_SESSION_TYPE") == "wayland")
        self.name = "Ubuntu / Wayland" if self.wayland else "Ubuntu / X11"
        self.display = None
        self._release_id = None
        self._pressed = False

    def start(self, press, release):
        if self.wayland:
            return
        from Xlib import X, XK, display
        from gi.repository import GLib
        self.display = display.Display()
        key = self.keys.get(self.settings.get_config()["hotkey"], "F9")
        code = self.display.keysym_to_keycode(XK.string_to_keysym(key))
        if not code:
            self.display.close()
            self.display = None
            raise RuntimeError("目前的鍵盤配置找不到快捷鍵，請改用 F9")
        errors = []
        self.display.screen().root.grab_key(
            code, X.AnyModifier, False, X.GrabModeAsync, X.GrabModeAsync,
            onerror=lambda error, request: errors.append(error) or True,
        )
        self.display.sync()
        if errors:
            self.display.close()
            self.display = None
            raise RuntimeError("快捷鍵已被占用，請更換快捷鍵")

        def finish_release():
            self._release_id = None
            self._pressed = False
            release()
            return False

        def on_event(fd, condition):
            while self.display.pending_events():
                event = self.display.next_event()
                if event.type not in (X.KeyPress, X.KeyRelease) or event.detail != code:
                    continue
                # Auto-repeat can produce an adjacent release/press pair.
                if self._release_id:
                    GLib.source_remove(self._release_id)
                    self._release_id = None
                if event.type == X.KeyPress:
                    if not self._pressed:
                        self._pressed = True
                        press()
                else:
                    self._release_id = GLib.timeout_add(25, finish_release)
            return True

        self._watch = GLib.io_add_watch(self.display.fileno(), GLib.PRIORITY_DEFAULT,
                                        GLib.IO_IN, on_event)

    def stop(self):
        if self.display:
            from gi.repository import GLib
            if self._release_id:
                GLib.source_remove(self._release_id)
                self._release_id = None
            GLib.source_remove(self._watch)
            self.display.close()
            self.display = None
        self._pressed = False

    def capture(self):
        if self.wayland:
            return None
        try:
            wid = subprocess.check_output(
                ["xdotool", "getwindowfocus", "-f"], text=True, timeout=2
            ).strip()
            if not wid.isdecimal() or int(wid) <= 1:
                return None
            from Xlib import display, error
            connection = display.Display()
            try:
                window = connection.create_resource_object("window", int(wid))
                while window.id != connection.screen().root.id:
                    names = window.get_wm_class()
                    if names:
                        return Target(int(wid), " ".join(names))
                    window = window.query_tree().parent
                return Target(int(wid))
            except error.XError:
                return None
            finally:
                connection.close()
        except (OSError, subprocess.SubprocessError):
            return None

    def copy(self, text):
        command = ["wl-copy"] if self.wayland else ["xsel", "--clipboard", "--input"]
        subprocess.run(command, input=text.encode("utf-8"), timeout=5, check=True)

    def paste(self, target):
        terminal = any(name in target.app.lower() for name in
                       ("terminal", "konsole", "kitty", "alacritty", "tilix", "wezterm"))
        chord = "ctrl+shift+v" if terminal else "ctrl+v"
        subprocess.run(["xdotool", "key", chord], check=True, timeout=3)

    def schedule(self, callback):
        from gi.repository import GLib
        GLib.idle_add(callback)

    def run_tray(self, tray):
        from gi.repository import Gio, GLib
        try:
            # Keep menu and icon updates on GTK's main thread.
            tray.run(setup=lambda icon: self.schedule(lambda: setattr(icon, "visible", True)))
        except GLib.Error as exc:
            # GTK pystray closes notification 0 on exit, even on desktops
            # without a notification daemon. Do not swallow other bus errors.
            if not (exc.matches(Gio.dbus_error_quark(), Gio.DBusError.SERVICE_UNKNOWN)
                    and "org.freedesktop.Notifications" in exc.message):
                raise

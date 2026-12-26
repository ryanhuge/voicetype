"""Run inside a private Xvfb display with dbus-run-session."""
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gi.repository import GLib
from Xlib import X, XK, display
from Xlib.ext import xtest
from core.desktop.ubuntu import Ubuntu

connection = display.Display()
root = connection.screen().root
window = root.create_window(0, 0, 200, 100, 0, X.CopyFromParent,
                            event_mask=X.KeyPressMask | X.KeyReleaseMask)
window.set_wm_name("VoiceType test editor")
window.set_wm_class("editor", "Code")
window.map()
window.set_input_focus(X.RevertToParent, X.CurrentTime)
connection.sync()
settings = MagicMock()
settings.get_config.return_value = {"hotkey": "F9"}
desktop = Ubuntu(settings)
events = []
loop = GLib.MainLoop()
desktop.start(lambda: events.append("down"), lambda: (events.append("up"), loop.quit()))
try:
    target = desktop.capture()
    assert target and target.identity == window.id and "Code" in target.app, target
    code = connection.keysym_to_keycode(XK.string_to_keysym("F9"))
    xtest.fake_input(connection, X.KeyPress, code)
    xtest.fake_input(connection, X.KeyRelease, code)
    connection.sync()
    GLib.timeout_add(2000, loop.quit)
    loop.run()
    assert events == ["down", "up"], events
    assert desktop.deliver("語音測試", target)
    assert subprocess.check_output(["xsel", "-b", "-o"]).decode() == "語音測試"
    connection.sync()
    keys = []
    while connection.pending_events():
        event = connection.next_event()
        if event.type == X.KeyPress:
            keys.append(event)
    assert len(keys) == 2 and keys[-1].state & X.ControlMask, keys
    assert connection.keycode_to_keysym(keys[-1].detail, 0) == ord("v")
    print("X11 F9 press/release, Unicode clipboard and Ctrl+V OK")
finally:
    desktop.stop()
    connection.close()

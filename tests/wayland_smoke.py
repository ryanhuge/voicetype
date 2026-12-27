"""Check the installed .deb with its tray and two real --toggle invocations.

Inject a deterministic audio fixture and capture output without using live
audio, credentials, or the desktop clipboard. Requires a GTK display and D-Bus.
"""
import os
import subprocess
import sys
import tempfile
from unittest.mock import Mock, patch

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gi.repository import GLib
from main import Settings, VoiceType


with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
    "XDG_CONFIG_HOME": root, "XDG_SESSION_TYPE": "wayland"
}), patch("core.sounds.play_start"), patch("core.sounds.play_stop"):
    settings = Settings()
    settings.load()
    settings.update_all({"llmProvider": "none", "sttProvider": "local"})
    app = VoiceType(settings)
    assert app.desktop.wayland
    app.session.recorder = Mock()
    app.session.recorder.stop.return_value = bytes(16000)
    app.session.stt = Mock()
    app.session.stt.transcribe.return_value = "測試文字"
    app.desktop.copy = Mock()
    app.desktop.paste = Mock()
    states = []

    def tick():
        states.append(app.session.state)
        if len(states) == 1 or states[-1] == "recording" and states.count("recording") == 1:
            subprocess.run(["/usr/bin/voicetype", "--toggle"], check=True, timeout=8)
        if app.desktop.copy.called or len(states) > 30:
            app.tray.stop()
            return False
        return True

    GLib.timeout_add(150, tick)
    app.run()
    assert "recording" in states, states
    app.desktop.copy.assert_called_once_with("測試文字")
    app.desktop.paste.assert_not_called()
    assert not app.control.path.exists()
    print("Installed Ubuntu tray, --toggle start/stop and copy-only delivery OK")

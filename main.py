"""VoiceType desktop entry point. Importing this module has no OS side effects."""
import argparse
import logging
import os
import sys

from config.settings import Settings
from core import __version__
from core.desktop import create_desktop
from core.instance import single_instance
from core.session import Dictation


class VoiceType:
    def __init__(self, settings):
        from core.recorder import AudioRecorder
        from core.stt import SpeechToText
        from core.llm import LLMProcessor
        self.settings = settings
        self.desktop = create_desktop(settings)
        self.session = Dictation(AudioRecorder(), SpeechToText(settings), LLMProcessor(settings),
                                 self.desktop, self._status,
                                 timeout=180)
        self.tray = None
        self.control = None
        self.message = "就緒"

    def _status(self, message, state):
        from core.sounds import play_start, play_stop
        if state == "recording":
            play_start()
        elif state == "processing" or message == "錄音太短":
            play_stop()

        def update():
            from core.tray_icons import create_tray_icon
            self.message = message
            if self.tray:
                self.tray.title = f"VoiceType · {message}"
                self.tray.icon = create_tray_icon(state)
                self.tray.update_menu()

        self.desktop.schedule(update)

    def _settings(self):
        from config.settings_server import start_settings_server
        start_settings_server(self.settings, platform=self.desktop.name)

    def _reload(self):
        if self.session.state != "idle":
            return
        self.desktop.stop()
        self.settings.load()
        self.session.stt.router.reset()
        self.session.llm.router.reset()
        self._listen()

    def _listen(self):
        try:
            self.desktop.start(self.session.press, self.session.release)
            self._status("就緒", "idle")
        except Exception as exc:
            logging.warning("Hotkey unavailable: %s", exc)
            self._status(str(exc), "error")

    def _menu(self):
        from pystray import Menu, MenuItem
        models = ["gpt-5.4-nano", "gpt-4.1-mini", "gpt-5.4-mini", "gpt-4.1"]

        def model_item(name):
            return MenuItem(name, lambda: self.settings.update("llmModel", name),
                            checked=lambda item: self.settings.get_config()["llmModel"] == name,
                            radio=True)

        return Menu(
            MenuItem(f"VoiceType {__version__} · {self.desktop.name}", None, enabled=False),
            MenuItem(lambda item: self.message, None, enabled=False),
            MenuItem("開始 / 停止錄音", self.session.toggle),
            Menu.SEPARATOR,
            MenuItem("OpenAI 模型", Menu(*(model_item(m) for m in models)),
                     visible=lambda item: self.settings.get_config()["llmProvider"] == "openai"),
            MenuItem("開啟設定", self._settings),
            MenuItem("設定檔位置", self._open_dir),
            MenuItem("重新載入設定", self._reload),
            Menu.SEPARATOR,
            MenuItem("結束", lambda icon: icon.stop()),
        )

    def _open_dir(self):
        import webbrowser
        webbrowser.open(self.settings.config_dir.as_uri())

    def run(self):
        import pystray
        from core.tray_icons import create_tray_icon
        from config.settings_server import stop_settings_server, sync_autostart
        cfg = self.settings.get_config()
        self.tray = pystray.Icon("VoiceType", create_tray_icon(), "VoiceType", self._menu())
        try:
            if sys.platform.startswith("linux"):
                from core.control import ToggleSocket
                self.control = ToggleSocket(self.settings.config_dir)
                self.control.start(self.session.toggle)
            if os.name == "nt":
                sync_autostart(cfg["autoStart"])
            self._listen()
            if any(provider in ("groq", "openai", "anthropic") and not cfg["apiKeys"].get(provider)
                   for provider in (cfg["sttProvider"], cfg["llmProvider"])):
                self._settings()
            self.desktop.run_tray(self.tray)
        finally:
            if self.control:
                self.control.close()
            self.session.close()
            self.desktop.stop()
            stop_settings_server()


def main():
    parser = argparse.ArgumentParser(description="VoiceType")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--toggle", action="store_true", help="Ubuntu desktop recording shortcut")
    parser.add_argument("--check-local", action="store_true", help="Run offline Whisper fallback test")
    parser.add_argument("--check", action="store_true", help="Verify runtime imports and tray menu")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    if args.toggle:
        if not sys.platform.startswith("linux"):
            parser.error("--toggle is available on Ubuntu")
        from core.control import ToggleSocket
        try:
            ToggleSocket(settings.config_dir).send()
        except OSError:
            parser.error("請先啟動 VoiceType")
        return
    if os.name == "nt":
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 2)
    if args.check_local:
        import tempfile
        import numpy as np
        from core.stt import SpeechToText
        from core.routing import track_route
        with tempfile.TemporaryDirectory() as directory, track_route(lambda: True) as steps:
            settings = Settings(directory)
            settings.load()
            settings.get_config()["language"] = "en"
            SpeechToText(settings).transcribe(np.zeros(16000, dtype=np.int16))
            if steps.get("stt") != "Whisper":
                raise RuntimeError("Offline fallback unavailable")
            if sys.stdout:
                print(f"VoiceType {__version__} Whisper OK")
        return
    if args.check:
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            app = VoiceType(Settings(directory))
            try:
                from openai import OpenAI
                import requests
                if sys.platform == "darwin":
                    import CoreFoundation
                    import ApplicationServices
                    import Quartz
                    from PyObjCTools.AppHelper import callAfter
                app._menu()
                if sys.stdout:
                    print(f"VoiceType {__version__} · {app.desktop.name} OK")
            finally:
                app.session.close()
        return
    with single_instance(settings.config_dir) as acquired:
        if not acquired:
            logging.warning("VoiceType 已在執行中")
            return
        settings.load()
        VoiceType(settings).run()


if __name__ == "__main__":
    from multiprocessing import freeze_support
    freeze_support()
    main()

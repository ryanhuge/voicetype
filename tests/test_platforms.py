import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call

import requests
from config.settings import Settings
from config.settings_server import start_settings_server, stop_settings_server
from core.control import ToggleSocket
from core.desktop.macos import MacOS
from core.llm import LLMProcessor


class IntegrationTests(unittest.TestCase):
    @patch("requests.post")
    def test_claude_polish(self, post):
        settings = Mock()
        settings.get_config.return_value = {"llmProvider": "anthropic", "llmModel": "test"}
        settings.get_api_key.return_value = "example"
        post.return_value.json.return_value = {"content": [
            {"type": "thinking"}, {"type": "text", "text": "改好了。"}
        ]}
        self.assertEqual(LLMProcessor(settings).polish("修改我的文字"), "改好了。")
        self.assertEqual(post.call_args.args[0], "https://api.anthropic.com/v1/messages")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "test")
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "example")
        self.assertEqual(post.call_args.kwargs["json"]["messages"][0]["content"], "修改我的文字")
        post.return_value.raise_for_status.assert_called_once()

    @patch("webbrowser.open")
    def test_settings_page(self, browser):
        with tempfile.TemporaryDirectory() as directory, requests.Session() as client:
            client.trust_env = False
            settings = Settings(directory)
            start_settings_server(settings, port=0, platform="Ubuntu / Wayland")
            try:
                url = browser.call_args.args[0]
                self.assertIn("VoiceType", client.get(url, timeout=3).text)
                info = client.get(url + "api/health", timeout=3).json()
                self.assertEqual(info["platform"], "Ubuntu / Wayland")
                cfg = url + "api/config"
                self.assertEqual(client.get(cfg, timeout=3).json()["llmProvider"], "openai")
                self.assertEqual(client.post(cfg, json={"llmProvider": "none"},
                                             timeout=3).status_code, 200)
                self.assertEqual(Settings(directory).load()["llmProvider"], "none")
                self.assertEqual(client.get(cfg, headers={"Origin": "https://example.org"},
                                            timeout=3).status_code, 403)
                self.assertEqual(client.get(url + "config.json", timeout=3).status_code, 404)
            finally:
                stop_settings_server()

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux shortcuts")
    def test_toggle_socket(self):
        with tempfile.TemporaryDirectory() as directory:
            event = threading.Event()
            server = ToggleSocket(Path(directory))
            server.start(event.set)
            try:
                self.assertEqual(server.path.stat().st_mode & 0o777, 0o600)
                ToggleSocket(Path(directory)).send()
                self.assertTrue(event.wait(2))
            finally:
                server.close()
            self.assertFalse(server.thread.is_alive())
            self.assertFalse(server.path.exists())

    def test_mac_option_and_command_v(self):
        settings = Mock()
        settings.get_config.return_value = {"hotkey": "RightAlt"}
        mac = MacOS(settings)
        quartz = Mock(kCGEventKeyDown=10, kCGEventKeyUp=11, kCGEventFlagsChanged=12)
        cf = Mock()
        calls = Mock()
        with patch.dict(sys.modules, {"Quartz": quartz, "CoreFoundation": cf,
                                      "ApplicationServices": Mock()}):
            mac.start(calls.down, calls.up)
            intercept = quartz.CGEventTapCreate.call_args.args[4]
            event = object()
            quartz.CGEventGetIntegerValueField.return_value = 60
            self.assertIs(intercept(None, 12, event, None), event)
            quartz.CGEventGetIntegerValueField.return_value = 61
            quartz.CGEventSourceKeyState.side_effect = [True, True, False]
            for _ in range(3):
                self.assertIsNone(intercept(None, 12, event, None))
            self.assertEqual(calls.mock_calls, [call.down(), call.up()])
            mac.paste(None)
            self.assertEqual(quartz.CGEventCreateKeyboardEvent.call_args_list,
                             [call(None, 9, True), call(None, 9, False)])
            self.assertEqual(quartz.CGEventSetFlags.call_args.args[1], quartz.kCGEventFlagMaskCommand)
            mac.stop()
            cf.CFMachPortInvalidate.assert_called_once()

    @unittest.skipUnless(sys.platform == "win32", "Windows keyboard")
    @patch("core.hotkey.keyboard")
    def test_virtual_and_physical_f9(self, keyboard):
        from core.hotkey import HotkeyManager
        settings = Mock()
        settings.get_config.return_value = {"hotkey": "F9"}
        mgr = HotkeyManager(settings)
        keyboard.KEY_DOWN = "down"
        keyboard.hook_key.side_effect = ["physical", "virtual"]
        callbacks = Mock()
        mgr.register(callbacks.press, callbacks.release)
        primary, virtual = keyboard.hook_key.call_args_list
        self.assertEqual([primary.args[0], virtual.args[0]], ["f9", -0x78])
        self.assertNotEqual(primary.args[1], virtual.args[1])
        for hook in (primary, virtual):
            for edge in ("down", "up"):
                self.assertFalse(hook.args[1](Mock(event_type=edge)))
        mgr._worker.shutdown(wait=True)
        mgr.stop()
        self.assertEqual(callbacks.mock_calls, [call.press(), call.release()] * 2)
        self.assertEqual(keyboard.unhook.call_args_list, [call("virtual"), call("physical")])

    @patch("openai.OpenAI")
    def test_cloud_audio_payload(self, create):
        import numpy as np
        from core.stt import SpeechToText
        client = create.return_value
        client.audio.transcriptions.create.return_value = "測試 "
        settings = Mock()
        settings.get_api_key.return_value = "example"
        for provider in ("groq", "openai"):
            settings.get_config.return_value = {
                "sttProvider": provider, "language": "zh-TW", "dictionary": ["API", "語音"]
            }
            result = SpeechToText(settings).transcribe(np.zeros(16000, dtype=np.int16))
            self.assertEqual(result, "測試")
            self.assertEqual("base_url" in create.call_args.kwargs, provider == "groq")
            payload = client.audio.transcriptions.create.call_args.kwargs
            self.assertEqual(payload["language"], "zh")
            self.assertEqual(payload["prompt"], "API,語音")
            self.assertEqual(payload["file"].read(4), b"RIFF")

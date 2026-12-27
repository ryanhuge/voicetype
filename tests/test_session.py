import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from queue import Queue
from unittest.mock import MagicMock, patch

from config.settings import Settings
from core.desktop.base import Desktop
from core.desktop.ubuntu import Ubuntu
from core.instance import single_instance
from core.session import Dictation, Target


class TestSession(unittest.TestCase):
    def setUp(self):
        self.status = Queue()
        self.recorder, self.stt, self.llm = MagicMock(), MagicMock(), MagicMock()
        self.recorder.stop.return_value = bytes(16000)
        self.stt.transcribe.return_value = "我是測試"
        self.llm.polish.return_value = "我是測試。"
        self.desktop = Desktop(MagicMock())
        self.desktop.capture = MagicMock(return_value=Target((1, 2), "Code"))
        self.desktop.copy = MagicMock()
        self.desktop.paste = MagicMock()
        self.session = Dictation(self.recorder, self.stt, self.llm, self.desktop,
                                 lambda message, icon: self.status.put((message, icon)))
        self.addCleanup(self.session.close)

    def dictate(self):
        self.session.press()
        self.session.press()
        self.session.release()
        self.assertEqual(self.status.get(timeout=2)[1], "recording")
        self.assertEqual(self.status.get(timeout=2)[1], "processing")
        return self.status.get(timeout=2)

    def test_repeated_keydown_pastes_once(self):
        self.assertEqual(self.dictate()[0], "就緒")
        self.desktop.paste.assert_called_once_with(Target((1, 2), "Code"))
        self.desktop.copy.assert_called_once_with("我是測試。")
        self.recorder.start.assert_called_once()

    def test_changed_field_same_window(self):
        self.desktop.capture.side_effect = [Target((1, 2)), Target((1, 3))]
        self.assertIn("手動", self.dictate()[0])
        self.desktop.paste.assert_not_called()
        self.desktop.copy.assert_called_once()

    def test_no_target_and_copy_mode(self):
        self.desktop.capture.return_value = None
        self.dictate()
        self.desktop.capture.return_value = Target(11)
        self.desktop.settings.get_config.return_value = {"outputMode": "copy"}
        self.dictate()
        self.desktop.paste.assert_not_called()
        self.assertEqual(self.desktop.copy.call_count, 2)

    def test_timeout_discards_stale_result(self):
        self.session.timeout = 0.08
        resume, done = threading.Event(), threading.Event()

        def delayed(audio):
            resume.wait(2)
            done.set()
            return "late"

        self.stt.transcribe.side_effect = delayed
        self.assertIn("逾時", self.dictate()[0])
        self.stt.transcribe.side_effect = None
        self.session.timeout = 2
        self.dictate()
        resume.set()
        self.assertTrue(done.wait(2))
        self.desktop.copy.assert_called_once_with("我是測試。")

    def test_timeout_during_polish_delivers_raw_only_once(self):
        self.session.timeout = 0.1
        resume, done = threading.Event(), threading.Event()

        def late(text, app):
            resume.wait(3)
            done.set()
            return "late"

        self.llm.polish.side_effect = late
        self.assertIn("保留原文", self.dictate()[0])
        resume.set()
        self.assertTrue(done.wait(2))
        self.session.timeout = 2
        self.llm.polish.side_effect = None
        self.dictate()
        self.assertEqual([c.args[0] for c in self.desktop.copy.call_args_list],
                         ["我是測試", "我是測試。"])

    def test_recovery_from_device_and_provider_failures(self):
        self.recorder.start.side_effect = OSError()
        self.session.press()
        self.assertEqual(self.status.get(timeout=2)[1], "error")
        self.recorder.start.side_effect = None
        self.stt.transcribe.side_effect = TimeoutError()
        self.assertEqual(self.dictate()[1], "error")
        self.stt.transcribe.side_effect = None
        self.assertEqual(self.dictate()[0], "就緒")

    def test_too_short_or_empty(self):
        self.recorder.stop.return_value = bytes(20)
        self.session.toggle()
        self.session.toggle()
        self.assertEqual(self.status.get(timeout=2)[1], "recording")
        self.assertIn("太短", self.status.get(timeout=2)[0])
        self.stt.transcribe.assert_not_called()
        self.recorder.stop.return_value = bytes(16000)
        self.stt.transcribe.return_value = " "
        self.dictate()
        self.desktop.copy.assert_not_called()
        self.llm.polish.assert_not_called()


class TestDesktop(unittest.TestCase):
    def test_wayland_only_copies(self):
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}), patch("subprocess.run") as run:
            desktop = Ubuntu(MagicMock())
            desktop.start(None, None)
            self.assertFalse(desktop.deliver("測試", desktop.capture()))
            run.assert_called_once_with(["wl-copy"], input="測試".encode(), timeout=5, check=True)
            desktop.stop()

    @unittest.skipUnless(sys.platform == "win32", "Windows hook")
    def test_paste_guard(self):
        from core.desktop.windows import Windows
        for key in ("RightAlt", "RightCtrl"):
            settings = MagicMock()
            settings.get_config.return_value = {"hotkey": key}
            with patch("core.hotkey.keyboard"):
                desktop = Windows(settings)
                desktop.start(lambda: None, lambda: None)
                with self.assertRaises(OSError):
                    with desktop.paste_guard():
                        self.assertEqual(desktop.hotkey._hook is None, key == "RightCtrl")
                        raise OSError()
                self.assertIsNotNone(desktop.hotkey._hook)
                desktop.stop()

    @unittest.skipIf(os.name == "nt", "Uses POSIX file locks")
    def test_single_instance_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            with single_instance(Path(directory)) as first:
                self.assertTrue(first)
                with single_instance(Path(directory)) as second:
                    self.assertFalse(second)
            with single_instance(Path(directory)) as again:
                self.assertTrue(again)

    def test_settings_are_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            a = Settings(Path(directory) / "a")
            a.load()
            a.set_api_key("groq", "fake-test-key")
            self.assertEqual(Settings(Path(directory) / "b").load()["apiKeys"]["groq"], "")

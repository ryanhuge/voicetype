import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import requests

from config.settings import Settings
from core.stt import SpeechToText
from core.llm import LLMProcessor
from core.routing import Unavailable, track_route


def limit():
    response = requests.Response()
    response.status_code = 429
    response.headers["Retry-After"] = "7"
    return requests.HTTPError(response=response)


class TestFallback(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = Settings(folder.name)
        self.cfg = self.settings.load()
        self.cfg["apiKeys"].update(dict.fromkeys(["openai", "groq", "anthropic"], "fixture"))
        self.stt = SpeechToText(self.settings)
        self.llm = LLMProcessor(self.settings)
        self.audio = np.zeros(16000, dtype=np.int16)
        self.stt._transcribe_local = Mock(return_value="本機結果")

    @patch("openai.OpenAI")
    def test_same_wav_then_local(self, create):
        send = create.return_value.audio.transcriptions.create
        send.side_effect = [limit(), TimeoutError()]
        with track_route(lambda: True) as route:
            self.assertEqual(self.stt.transcribe(self.audio), "本機結果")
            self.assertEqual(route, {"stt": "Whisper"})
        a, b = send.call_args_list
        self.assertEqual(a.kwargs["file"].read(), b.kwargs["file"].read())
        self.assertEqual([a.kwargs["model"], b.kwargs["model"]], ["whisper-large-v3-turbo", "whisper-1"])
        self.assertIn("groq.com", create.call_args_list[0].kwargs["base_url"])
        self.assertNotIn("base_url", create.call_args_list[1].kwargs)
        self.assertEqual(self.stt._transcribe_local.call_args.args[1], "tiny")
        self.assertEqual(self.cfg["sttProvider"], "groq")

    @patch("core.routing.time.monotonic")
    def test_retry_after_and_recovery(self, clock):
        clock.return_value = 100
        self.stt._transcribe_cloud = Mock(side_effect=[limit(), "第二", "第三", "回復"])
        self.assertEqual(self.stt.transcribe(self.audio), "第二")
        clock.return_value = 106
        self.assertEqual(self.stt.transcribe(self.audio), "第三")
        clock.return_value = 107
        self.assertEqual(self.stt.transcribe(self.audio), "回復")
        self.assertEqual([c.args[0] for c in self.stt._transcribe_cloud.call_args_list],
                         ["groq", "openai", "openai", "groq"])

    def test_skip_missing_key_and_keep_original(self):
        self.cfg["apiKeys"]["anthropic"] = ""
        self.llm._polish_openai = Mock(side_effect=limit())
        self.llm._polish_groq = Mock(return_value="  ")
        self.llm._polish_anthropic = Mock()
        with track_route(lambda: True) as steps:
            self.assertEqual(self.llm.polish("原本的內容"), "原本的內容")
            self.assertEqual(steps, {"llm": "原文"})
        self.llm._polish_anthropic.assert_not_called()

    def test_claude_third_and_original_when_all_fail(self):
        seen = []
        def attempt(name, result):
            def request(text, cfg):
                seen.append((name, cfg["llmModel"], text))
                if not result:
                    raise TimeoutError()
                return result
            return request
        self.llm._polish_openai = attempt("openai", None)
        self.llm._polish_groq = attempt("groq", None)
        self.llm._polish_anthropic = attempt("anthropic", "完成")
        self.assertEqual(self.llm.polish("原本的內容"), "完成")
        self.assertEqual(seen, [(p, m, "原本的內容") for p, m in [
            ("openai", "gpt-5.4-nano"), ("groq", "openai/gpt-oss-20b"),
            ("anthropic", "claude-haiku-5-5")]])
        self.llm._polish_anthropic = attempt("anthropic", None)
        self.assertEqual(self.llm.polish("原本的內容"), "原本的內容")
        self.assertEqual(len(seen), 4)

    def test_stt_and_polish_cooldowns_are_independent(self):
        self.stt._transcribe_cloud = Mock(side_effect=[limit(), "辨識完成"])
        self.llm._polish_openai = Mock(side_effect=limit())
        self.llm._polish_groq = Mock(return_value="辨識完成。")
        with track_route(lambda: True) as steps:
            self.assertEqual(self.llm.polish(self.stt.transcribe(self.audio)), "辨識完成。")
            self.assertEqual(steps, {"stt": "OpenAI", "llm": "Groq"})

    def test_explicit_privacy_modes(self):
        self.cfg.update(sttProvider="local", sttModel="tiny", llmProvider="none")
        self.stt._transcribe_cloud = Mock()
        self.llm._polish_openai = Mock()
        self.assertEqual(self.llm.polish(self.stt.transcribe(self.audio)), "本機結果")
        self.stt._transcribe_local.side_effect = OSError()
        with self.assertRaises(Unavailable):
            self.stt.transcribe(self.audio)
        self.stt._transcribe_cloud.assert_not_called()
        self.cfg["llmProvider"] = "ollama"
        self.llm._polish_ollama = Mock(side_effect=TimeoutError())
        self.assertEqual(self.llm.polish("本地內容"), "本地內容")
        self.llm._polish_openai.assert_not_called()

    def test_switch_off_and_empty_audio(self):
        self.stt._transcribe_cloud = Mock(side_effect=["", limit()])
        self.assertEqual(self.stt.transcribe(self.audio), "")
        self.cfg["autoFallback"] = False
        with self.assertRaises(Unavailable):
            self.stt.transcribe(self.audio)
        self.assertEqual(self.stt._transcribe_cloud.call_count, 2)
        self.stt._transcribe_local.assert_not_called()

    def test_cancelled_job_never_calls_next_provider(self):
        active = [True]
        def cancelled(*args):
            active[0] = False
            raise TimeoutError()
        self.stt._transcribe_cloud = Mock(side_effect=cancelled)
        with track_route(lambda: active[0]), self.assertRaises(Unavailable):
            self.stt.transcribe(self.audio)
        self.stt._transcribe_cloud.assert_called_once()
        self.stt._transcribe_local.assert_not_called()

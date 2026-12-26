"""
VoiceType 自動化測試
涵蓋：設定載入、字典容量、STT prompt 構建、LLM prompt 構建、
      單實例鎖、快捷鍵註冊/釋放、音效模組、文字注入邏輯
"""

import sys
import os
import json
import tempfile
import shutil
import unittest
from unittest.mock import patch, MagicMock

# 加入專案根目錄到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestSettings(unittest.TestCase):
    """測試設定管理模組"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = os.path.join(self.temp_dir, "config.json")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_default_config_has_required_keys(self):
        """預設設定必須包含所有必要的 key"""
        from config.settings import DEFAULT_CONFIG
        required = [
            "sttProvider", "llmProvider", "sttModel", "llmModel",
            "apiKeys", "hotkey", "language", "outputMode",
            "removeFiller", "autoFormat", "contextAware",
            "dictionary", "systemPrompt", "autoStart",
        ]
        for key in required:
            self.assertIn(key, DEFAULT_CONFIG, f"DEFAULT_CONFIG missing key: {key}")

    def test_default_config_values(self):
        """預設值檢查"""
        from config.settings import DEFAULT_CONFIG
        self.assertEqual(DEFAULT_CONFIG["sttProvider"], "groq")
        self.assertEqual(DEFAULT_CONFIG["llmProvider"], "openai")
        self.assertEqual(DEFAULT_CONFIG["hotkey"], "RightAlt")
        self.assertIsInstance(DEFAULT_CONFIG["dictionary"], list)
        self.assertIsInstance(DEFAULT_CONFIG["autoStart"], bool)

    def test_settings_load_creates_default(self):
        """首次載入應建立預設設定檔"""
        from config.settings import Settings
        settings = Settings(config_dir=self.temp_dir)
        cfg = settings.load()
        self.assertTrue(os.path.exists(os.path.join(self.temp_dir, "config.json")))
        self.assertIn("sttProvider", cfg)

    def test_settings_preserves_user_data(self):
        """載入時不覆蓋使用者的自訂設定"""
        user_config = {
            "sttProvider": "openai",
            "llmProvider": "anthropic",
            "llmModel": "claude-haiku-4-5-20251001",
            "apiKeys": {"groq": "test-key"},
            "dictionary": ["TestWord"],
        }
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(user_config, f)

        from config.settings import Settings
        settings = Settings(config_dir=self.temp_dir)
        cfg = settings.load()
        self.assertEqual(cfg["sttProvider"], "openai")
        self.assertEqual(cfg["llmProvider"], "anthropic")
        self.assertEqual(cfg["apiKeys"]["groq"], "test-key")
        self.assertEqual(cfg["dictionary"], ["TestWord"])


class TestDictionaryByteLimit(unittest.TestCase):
    """測試字典 byte 容量限制"""

    def _build_prompt(self, dictionary):
        from core.stt import dictionary_prompt
        return dictionary_prompt(dictionary)

    def test_small_dict_no_truncation(self):
        """小字典不截斷"""
        words = ["GitHub", "Python", "API", "Claude"]
        prompt = self._build_prompt(words)
        self.assertEqual(prompt, "GitHub,Python,API,Claude")

    def test_empty_dict_returns_none(self):
        """空字典回傳 None"""
        self.assertIsNone(self._build_prompt([]))

    def test_large_dict_truncated_within_limit(self):
        """大字典截斷後不超過 890 bytes"""
        words = [f"LongWord{i:04d}" for i in range(200)]
        prompt = self._build_prompt(words)
        self.assertIsNotNone(prompt)
        self.assertLessEqual(len(prompt.encode("utf-8")), 890)

    def test_truncation_preserves_complete_words(self):
        """截斷時保持完整詞彙，不會切到一半"""
        words = [f"Word{i}" for i in range(200)]
        prompt = self._build_prompt(words)
        for word in prompt.split(","):
            self.assertTrue(word.startswith("Word"), f"Incomplete word found: {word}")

    def test_unicode_dict_truncated_correctly(self):
        """中文字典截斷後 bytes 正確"""
        words = ["Stable Diffusion", "ComfyUI", "LoRA"] + [f"測試詞彙{i}" for i in range(100)]
        prompt = self._build_prompt(words)
        self.assertLessEqual(len(prompt.encode("utf-8")), 890)

    def test_real_user_dictionary(self):
        """模擬真實使用者字典（來自 config.json）"""
        words = [
            "Ubuntu", "BNI", "LINE", "RAG", "Whisper", "Claude",
            "ComfyUI", "SDXL", "Stable Diffusion", "Illustrious", "LoRA", "FLUX",
            "Imagen", "DALL-E", "Midjourney", "Claude Code", "Anthropic", "OpenAI",
            "GPT", "Gemini", "Sonnet", "Opus", "Haiku", "euler_ancestral", "Karras",
            "CFG", "CLIP Skip", "Checkpoint", ".safetensors", "Negative Prompt",
            "Positive Prompt", "Sampler", "Scheduler", "VAE", "ReActor", "BREAK",
            "Electrum Cinnamon Anime", "NSFW", "CivitAI", "n8n", "Dify", "Node.js",
            "Express", "SQLite", "HNSW", "MCP", "VCP", "SSE", "JSON-RPC", "REST API",
            "Webhook", "cron", "Docker", "Git", "GitHub", "Supabase", "AnythingLLM",
            "ZeroTier", "Telegram", "IPv6", "IPv4", "DNS", "HTTPS", "HTTP", "SSL",
            "TLS", "Nginx", "RTX 3070 Ti", "RTX 4080", "VRAM", "i9-13900K", "CWA",
            "Emma", "VCP Lite", "Skill", "Tool Guard", "AutoMemory",
            "ContextCompressor", "MemorySearch", "MemoryWrite", "BashExecutor",
            "ZImageGenerator", "ImageGenerator", "ImageEditor", "ModelRouter",
            "WebSearch", "WebBrowser", "Bot Persona", "Knowledge Base",
            "YouTube", "Podcast", "Instagram", "Facebook", "Meta",
            "Python", "JavaScript", "TypeScript", "Bash", "YAML", "JSON", "Markdown",
            "NDJSON", "RegEx", "FTS5", "MD5", "Bearer Token", "OAuth", "JWT",
            "API Key", "Embedding",
        ]
        prompt = self._build_prompt(words)
        prompt_bytes = len(prompt.encode("utf-8"))
        self.assertLessEqual(prompt_bytes, 890,
                             f"Real dictionary prompt is {prompt_bytes} bytes, exceeds 890")
        # 確認至少包含部分詞彙
        self.assertIn("Ubuntu", prompt)
        self.assertIn("ComfyUI", prompt)


class TestLLMPromptBuilder(unittest.TestCase):
    """測試 LLM 系統提示詞構建"""

    def test_dict_appended_to_prompt(self):
        """字典詞彙應附加到系統提示詞"""
        from config.settings import Settings
        temp_dir = tempfile.mkdtemp()
        try:
            settings = Settings(config_dir=temp_dir)
            cfg = settings.load()
            cfg["dictionary"] = ["GitHub", "Python"]

            from core.llm import LLMProcessor
            llm = LLMProcessor(settings)
            # Mock get_config to return our cfg
            settings.get_config = lambda: cfg

            prompt = llm._get_system_prompt(cfg)
            self.assertIn("GitHub", prompt)
            self.assertIn("Python", prompt)
            self.assertIn("自訂字典", prompt)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_empty_dict_no_append(self):
        """空字典不附加額外文字"""
        from config.settings import Settings
        temp_dir = tempfile.mkdtemp()
        try:
            settings = Settings(config_dir=temp_dir)
            cfg = settings.load()
            cfg["dictionary"] = []

            from core.llm import LLMProcessor
            llm = LLMProcessor(settings)

            prompt = llm._get_system_prompt(cfg)
            self.assertNotIn("自訂字典", prompt)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


@unittest.skipUnless(sys.platform == "win32", "Windows keyboard backend")
class TestHotkeyManager(unittest.TestCase):
    """測試快捷鍵管理"""

    def test_hotkey_map_completeness(self):
        """所有設定中可選的快捷鍵都要有映射"""
        from core.hotkey import HOTKEY_MAP
        expected_keys = ["RightAlt", "RightCtrl", "F9", "CapsLock", "ScrollLock"]
        for key in expected_keys:
            self.assertIn(key, HOTKEY_MAP, f"HOTKEY_MAP missing: {key}")

    @patch("core.hotkey.keyboard")
    def test_register_and_unhook(self, mock_kb):
        """註冊後 unhook 應正確清理"""
        from core.hotkey import HotkeyManager
        from config.settings import Settings

        temp_dir = tempfile.mkdtemp()
        try:
            settings = Settings(config_dir=temp_dir)
            settings.load()
            mgr = HotkeyManager(settings)

            mock_press = MagicMock()
            mock_release = MagicMock()
            mgr.register(mock_press, mock_release)

            # 確認有註冊
            self.assertIsNotNone(mgr._hook)
            self.assertTrue(mgr._running)

            # unhook
            mgr.unhook()
            self.assertIsNone(mgr._hook)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @patch("core.hotkey.keyboard")
    def test_stop_cleans_everything(self, mock_kb):
        """stop() 應停止監聽並清理 hook"""
        from core.hotkey import HotkeyManager
        from config.settings import Settings

        temp_dir = tempfile.mkdtemp()
        try:
            settings = Settings(config_dir=temp_dir)
            settings.load()
            mgr = HotkeyManager(settings)
            mgr.register(lambda: None, lambda: None)
            mgr.stop()

            self.assertFalse(mgr._running)
            self.assertIsNone(mgr._hook)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @patch("core.hotkey.keyboard")
    def test_voice_hotkey_is_suppressed(self, mock_kb):
        """語音快捷鍵的按下及放開都應攔截，並依序交給背景執行。"""
        from core.hotkey import HotkeyManager

        mock_kb.KEY_DOWN = "down"
        settings = MagicMock()
        settings.get_config.return_value = {"hotkey": "RightAlt"}
        mgr = HotkeyManager(settings)
        press, release = MagicMock(), MagicMock()
        try:
            mgr.register(press, release)
            mock_kb.hook_key.assert_called_once_with(
                "right alt", mgr._handle_event, suppress=True
            )
            for kind in ("down", "down", "up"):
                self.assertFalse(mgr._handle_event(MagicMock(event_type=kind)))
            mgr._worker.shutdown(wait=True)
            press.assert_called_once_with()
            release.assert_called_once_with()
        finally:
            mgr.stop()


class TestSounds(unittest.TestCase):
    """測試音效模組"""

    def test_sounds_module_importable(self):
        """音效模組可正常匯入"""
        from core.sounds import play_start, play_stop
        self.assertTrue(callable(play_start))
        self.assertTrue(callable(play_stop))

    @patch("core.sounds.winsound")
    def test_play_start_frequency(self, mock_ws):
        """開始音效頻率 500Hz"""
        from core.sounds import _beep
        _beep(500, 120)
        mock_ws.Beep.assert_called_once_with(500, 120)

    @patch("core.sounds.winsound")
    def test_play_stop_frequency(self, mock_ws):
        """結束音效頻率 350Hz"""
        from core.sounds import _beep
        _beep(350, 120)
        mock_ws.Beep.assert_called_once_with(350, 120)

    @patch("core.sounds.winsound")
    def test_beep_error_handling(self, mock_ws):
        """Beep 失敗不應拋出例外"""
        mock_ws.Beep.side_effect = RuntimeError("No speaker")
        from core.sounds import _beep
        # 不應 raise
        _beep(500, 120)


class TestConfigIntegration(unittest.TestCase):
    """設定整合測試"""

    def test_config_roundtrip(self):
        """設定寫入後讀取應一致"""
        temp_dir = tempfile.mkdtemp()
        try:
            from config.settings import Settings
            settings = Settings(config_dir=temp_dir)

            # 首次載入（建立預設）
            cfg1 = settings.load()

            # 修改（直接改 _config，再呼叫 save()）
            cfg1["llmModel"] = "gpt-4.1-mini"
            cfg1["dictionary"] = ["TestWord", "AnotherWord"]
            settings.save()

            # 重新載入
            settings2 = Settings(config_dir=temp_dir)
            cfg2 = settings2.load()

            self.assertEqual(cfg2["llmModel"], "gpt-4.1-mini")
            self.assertEqual(cfg2["dictionary"], ["TestWord", "AnotherWord"])
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_config_handles_missing_keys(self):
        """舊版設定檔缺少新 key 時應自動補齊"""
        temp_dir = tempfile.mkdtemp()
        try:
            # 寫入一個缺少 autoStart 和 dictionary 的舊設定
            old_config = {"sttProvider": "groq", "llmProvider": "openai"}
            config_path = os.path.join(temp_dir, "config.json")
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(old_config, f)

            from config.settings import Settings
            settings = Settings(config_dir=temp_dir)
            cfg = settings.load()

            # 應自動補上預設值
            self.assertIn("autoStart", cfg)
            self.assertIn("dictionary", cfg)
            self.assertIn("systemPrompt", cfg)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

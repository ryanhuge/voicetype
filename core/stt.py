"""
語音轉文字模組 (Speech-to-Text)
支援 Groq Whisper、OpenAI Whisper、本地 Whisper
"""

import io
import logging
import threading
from pathlib import Path
from core.routing import Router, STT, ensure_active
import numpy as np
from core.recorder import audio_to_wav_bytes

logger = logging.getLogger("VoiceType.STT")

# Whisper 使用 ISO 639-1 語言碼
LANGUAGE_MAP = {"zh-TW": "zh", "zh-CN": "zh", "en": "en", "ja": "ja"}


def dictionary_prompt(words, limit=890):
    """Keep whole words within the provider's UTF-8 byte budget."""
    parts = []
    used = 0
    for word in words:
        size = len(word.encode("utf-8")) + bool(parts)
        if used + size > limit:
            break
        parts.append(word)
        used += size
    return ",".join(parts) or None


class SpeechToText:
    """語音轉文字引擎"""

    def __init__(self, settings):
        self.settings = settings
        self.router = Router("stt", STT)
        self._local_lock = threading.Lock()

    def transcribe(self, audio: np.ndarray) -> str:
        """將音訊轉為文字"""
        cfg = self.settings.get_config()
        language = cfg.get("language", "auto")
        prompt = dictionary_prompt(cfg.get("dictionary", []))

        def invoke(provider, model):
            if provider == "local":
                with self._local_lock:
                    ensure_active()
                    return self._transcribe_local(audio, model, language, prompt)
            return self._transcribe_cloud(provider, audio, model, language, prompt)

        return self.router.run(cfg, self.settings, invoke)

    def _transcribe_cloud(self, provider, audio, model, language, prompt):
        from openai import OpenAI

        api_key = self.settings.get_api_key(provider)
        if not api_key:
            raise ValueError(f"{provider} API Key 未設定")
        options = {"base_url": "https://api.groq.com/openai/v1"} if provider == "groq" else {}
        client = OpenAI(api_key=api_key, timeout=15, max_retries=0, **options)
        wav_bytes = audio_to_wav_bytes(audio)
        audio_file = io.BytesIO(wav_bytes)
        audio_file.name = "recording.wav"

        kwargs = {
            "model": model,
            "file": audio_file,
            "response_format": "text",
        }
        if language and language != "auto":
            # Whisper 使用 ISO 639-1 語言碼
            kwargs["language"] = LANGUAGE_MAP.get(language, language)
        if prompt:
            kwargs["prompt"] = prompt

        result = client.audio.transcriptions.create(**kwargs)
        return result.strip() if isinstance(result, str) else result.text.strip()

    # ── 本地 Whisper ─────────────────────────────────────────────────────────

    def _transcribe_local(self, audio, model, language, prompt):
        """使用本地 faster-whisper 模型"""
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise ImportError(
                "本地 Whisper 需要安裝 faster-whisper：\n"
                "pip install faster-whisper"
            )

        # 快取模型實例
        if not hasattr(self, "_local_model") or self._local_model_name != model:
            logger.info("載入本地 Whisper 模型: %s ...", model)
            bundled = Path(__file__).resolve().parent.parent / "assets" / "whisper-tiny"
            source = str(bundled) if model == "tiny" and bundled.is_dir() else model
            self._local_model = WhisperModel(source, device="cpu", compute_type="int8",
                                             cpu_threads=4)
            self._local_model_name = model

        # faster-whisper 需要 float32 音訊
        audio_f32 = audio.astype(np.float32) / 32768.0

        kwargs = {"beam_size": 3, "condition_on_previous_text": False}
        if language and language != "auto":
            kwargs["language"] = LANGUAGE_MAP.get(language, language)

        if prompt:
            kwargs["initial_prompt"] = prompt
        segments, _ = self._local_model.transcribe(audio_f32, **kwargs)
        text = " ".join(seg.text for seg in segments)
        return text.strip()

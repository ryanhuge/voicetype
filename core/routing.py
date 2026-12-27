"""Ordered, per-stage failover. Never store credentials or transcripts here."""
import logging
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from email.utils import parsedate_to_datetime

STT = {"groq": "whisper-large-v3-turbo", "openai": "whisper-1", "local": "tiny"}
LLM = {"openai": "gpt-5.4-nano", "groq": "openai/gpt-oss-20b", "anthropic": "claude-haiku-5-5"}
LABELS = {"groq": "Groq", "openai": "OpenAI", "local": "Whisper",
          "anthropic": "Claude", "ollama": "Ollama", "none": "原文"}
logger = logging.getLogger(__name__)
_current = ContextVar("dictation_route", default=None)


class Unavailable(RuntimeError):
    pass


@contextmanager
def track_route(active):
    steps = {}
    token = _current.set((active, steps))
    try:
        yield steps
    finally:
        _current.reset(token)


def ensure_active():
    context = _current.get()
    if context and not context[0]():
        raise Unavailable("Expired dictation")


def record(stage, provider):
    context = _current.get()
    if context:
        context[1][stage] = LABELS[provider]


def retry_delay(exc):
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    status = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    value = headers.get("Retry-After") or headers.get("retry-after")
    if value:
        try:
            delay = float(value)
        except (ValueError, TypeError):
            try:
                delay = parsedate_to_datetime(value).timestamp() - time.time()
            except (ValueError, TypeError, OverflowError):
                delay = 0
        if delay > 0:
            return min(delay, 86400)
    if status in (401, 402, 403, 429):
        return 60
    return 10


class Router:
    def __init__(self, stage, defaults):
        self.stage = stage
        self.defaults = defaults
        self._until = {}
        self._lock = threading.Lock()

    def reset(self):
        with self._lock:
            self._until.clear()

    def run(self, cfg, settings, invoke):
        primary = cfg.get(self.stage + "Provider", next(iter(self.defaults)))
        chain = [primary]
        auto = cfg.get("autoFallback", True) and primary in self.defaults and primary != "local"
        if auto:
            chain.extend(p for p in self.defaults if p != primary)
        for provider in chain:
            ensure_active()
            if provider not in self.defaults and not (self.stage == "llm" and provider == "ollama"):
                continue
            if provider not in ("local", "ollama") and not settings.get_api_key(provider):
                continue
            model = cfg.get(self.stage + "Model") if provider == primary else None
            model = model or self.defaults.get(provider, "qwen3:8b")
            key = provider, model
            with self._lock:
                if auto and self._until.get(key, 0) > time.monotonic():
                    continue
            try:
                result = invoke(provider, model)
                if not isinstance(result, str) or (self.stage == "llm" and not result.strip()):
                    raise ValueError("Missing provider output")
            except Exception as exc:
                ensure_active()
                # Local models and explicitly selected single providers can retry immediately.
                if auto and provider != "local":
                    with self._lock:
                        self._until[key] = time.monotonic() + retry_delay(exc)
                logger.warning("%s %s failed (%s)", self.stage, provider, type(exc).__name__)
                continue
            ensure_active()
            record(self.stage, provider)
            return result.strip()
        raise Unavailable(self.stage)

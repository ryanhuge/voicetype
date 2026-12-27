"""One recording owns its destination until completion, cancellation or timeout."""
import logging
import threading
from dataclasses import dataclass
from queue import SimpleQueue
from core.routing import track_route

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Target:
    identity: object
    app: str = ""


class Dictation:
    def __init__(self, recorder, stt, llm, output, status, timeout=30):
        self.recorder = recorder
        self.stt = stt
        self.llm = llm
        self.output = output
        self._status_callback = status
        self.timeout = timeout
        self.state = "idle"
        self._events = SimpleQueue()
        self._timer = None
        self._raw = ""
        self._job = None
        self._closed = threading.Event()
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()

    def status(self, message, icon):
        try:
            self._status_callback(message, icon)
        except Exception as exc:
            logger.warning("Tray update failed (%s)", type(exc).__name__)

    def press(self):
        self._events.put(("start",))

    def release(self):
        self._events.put(("stop",))

    def toggle(self):
        self._events.put(("toggle",))

    def close(self):
        self._closed.set()
        self._events.put(("quit",))
        self._worker.join(timeout=5)

    def _finish(self, message="就緒", icon="idle"):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        self._raw = ""
        self._job = None
        self.state = "idle"
        self.status(message, icon)

    def _loop(self):
        while True:
            action, *args = self._events.get()
            if self._closed.is_set():
                if self._timer:
                    self._timer.cancel()
                if self.state == "recording":
                    self.recorder.stop()
                return
            try:
                if action == "toggle":
                    action = "stop" if self.state == "recording" else "start"
                if action == "start" and self.state == "idle":
                    try:
                        self._target = self.output.capture()
                    except Exception:
                        self._target = None
                    self.recorder.start()
                    self.state = "recording"
                    self.status("錄音中", "recording")
                elif action == "stop" and self.state == "recording":
                    audio = self.recorder.stop()
                    if len(audio) < 4800:  # 300 ms at 16 kHz
                        self._finish("錄音太短")
                        continue
                    self.state = "processing"
                    self.status("辨識中", "processing")
                    self._raw = ""
                    job = self._job = object()
                    self._timer = threading.Timer(
                        self.timeout, self._events.put, args=(("timeout", job),)
                    )
                    self._timer.daemon = True
                    self._timer.start()
                    threading.Thread(target=self._recognize, args=(job, audio, self._target),
                                     daemon=True).start()
                elif args and args[0] is self._job:
                    if action == "raw":
                        self._raw = args[1]
                    elif action == "timeout":
                        if self._raw:
                            self._deliver(self._raw, "修飾逾時，保留原文")
                        else:
                            self._finish("辨識逾時，請重試", "error")
                    elif action == "error":
                        self._finish("辨識失敗，請檢查設定", "error")
                    elif action == "result":
                        self._deliver(args[1], args[2])
            except Exception as exc:
                logger.error("Dictation %s failed (%s)", action, type(exc).__name__)
                self._finish("操作失敗，請檢查麥克風或輸出設定", "error")

    def _deliver(self, text, route):
        if not text:
            self._finish("未辨識到語音")
        elif self.output.deliver(text, self._target):
            self._finish(route or "就緒")
        else:
            self._finish("已複製，請手動貼上" + (f" · {route}" if route else ""))

    def _recognize(self, job, audio, target):
        def active():
            return not self._closed.is_set() and job is self._job

        try:
            with track_route(active) as steps:
                raw = self.stt.transcribe(audio).strip()
                if not active():
                    return
                self._events.put(("raw", job, raw))
                text = self.llm.polish(raw, app=target.app if target else "") if raw else ""
                self._events.put(("result", job, (text or "").strip() or raw,
                                  " → ".join(steps.values())))
        except Exception as exc:
            logger.error("Speech processing failed (%s)", type(exc).__name__)
            self._events.put(("error", job))

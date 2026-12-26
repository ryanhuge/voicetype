"""Interactive focus test. Run on Windows, focus an empty draft and tap F9.

Uses a fixed transcript to exercise the actual shortcut, queue and output path
without recording a microphone or sending data to a provider. Replaces clipboard.
"""
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.settings import Settings
from core.desktop.windows import Windows
from core.session import Dictation
from core.llm import LLMProcessor


def main():
    with tempfile.TemporaryDirectory() as directory:
        settings = Settings(directory)
        settings.load()
        settings.update_all({"hotkey": "F9", "llmProvider": "none"})
        desktop = Windows(settings)
        recorder = Mock()
        recorder.stop.return_value = bytes(16000)
        stt = Mock()
        stt.transcribe.side_effect = lambda audio: time.sleep(0.15) or "VoiceTypeTest"
        def status(message, state):
            print(state, message, flush=True)
        session = Dictation(recorder, stt, LLMProcessor(settings), desktop, status)
        try:
            desktop.start(session.press, session.release)
            print("F9 ready", flush=True)
            threading.Event().wait(240)
        finally:
            desktop.stop()
            session.close()


if __name__ == "__main__":
    main()

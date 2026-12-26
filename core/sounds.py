"""
音效模組
錄音開始/結束時播放提示音
使用 winsound.Beep，在背景執行緒播放避免阻塞
"""

import logging
import threading

import sys
import subprocess
import shutil

if sys.platform == "win32":
    import winsound
else:
    winsound = None

logger = logging.getLogger("VoiceType.Sounds")


def _beep(freq: int, duration_ms: int):
    """在背景執行緒播放 beep"""
    try:
        if winsound:
            winsound.Beep(freq, duration_ms)
        elif sys.platform == "darwin":
            sound = "Tink" if freq == 500 else "Pop"
            subprocess.run(["afplay", f"/System/Library/Sounds/{sound}.aiff"], timeout=3)
        elif shutil.which("canberra-gtk-play"):
            name = "audio-volume-change" if freq == 500 else "complete"
            subprocess.run(["canberra-gtk-play", "-i", name], timeout=3)
    except Exception as e:
        logger.debug("Beep failed: %s", e)


def play_start():
    """錄音開始：柔和上升音 (500Hz, 120ms)"""
    threading.Thread(target=_beep, args=(500, 120), daemon=True).start()


def play_stop():
    """錄音結束：柔和下降音 (350Hz, 120ms)"""
    threading.Thread(target=_beep, args=(350, 120), daemon=True).start()

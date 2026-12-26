import ctypes
from contextlib import contextmanager
from ctypes import wintypes

import pyautogui
import pyperclip

from core.hotkey import HotkeyManager
from core.session import Target
from .base import Desktop


class GuiThreadInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("active", wintypes.HWND), ("focus", wintypes.HWND),
                ("capture", wintypes.HWND), ("menu", wintypes.HWND),
                ("move", wintypes.HWND), ("caret", wintypes.HWND),
                ("rect", wintypes.RECT)]


class Windows(Desktop):
    name = "Windows"

    def __init__(self, settings):
        super().__init__(settings)
        self.hotkey = HotkeyManager(settings)
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.GetForegroundWindow.restype = wintypes.HWND
        self.user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]

    def start(self, press, release):
        self._callbacks = press, release
        self.hotkey.register(press, release)

    def stop(self):
        self.hotkey.stop()

    def capture(self):
        window = self.user.GetForegroundWindow()
        if not window:
            return None
        pid = wintypes.DWORD()
        tid = self.user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        info = GuiThreadInfo()
        info.cbSize = ctypes.sizeof(info)
        if not tid or not self.user.GetGUIThreadInfo(tid, ctypes.byref(info)):
            return None
        if not info.focus or info.menu or info.active != window:
            return None
        title = ctypes.create_unicode_buffer(512)
        self.user.GetWindowTextW(window, title, len(title))
        return Target((pid.value, window, info.focus), title.value)

    @contextmanager
    def paste_guard(self):
        conflict = self.hotkey.conflicts_with_paste
        if conflict:
            self.hotkey.unhook()
        try:
            yield
        finally:
            if conflict:
                self.hotkey.register(*self._callbacks)

    def copy(self, text):
        pyperclip.copy(text)

    def paste(self, target):
        pyautogui.hotkey("ctrl", "v")

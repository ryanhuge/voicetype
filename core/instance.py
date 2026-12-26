"""Hold the existing Windows mutex or a per-user POSIX file lock."""
import os
from contextlib import contextmanager


@contextmanager
def single_instance(directory):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.CreateMutexW(None, False, r"Global\VoiceType_SingleInstance")
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield ctypes.get_last_error() != 183
        finally:
            kernel.CloseHandle(handle)
    else:
        import fcntl
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (directory / "instance.lock").open("a+") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            yield True

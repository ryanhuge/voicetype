"""Load only the dependencies of the active desktop."""
import sys


def create_desktop(settings):
    if sys.platform == "win32":
        from .windows import Windows as Desktop
    elif sys.platform == "darwin":
        from .macos import MacOS as Desktop
    elif sys.platform.startswith("linux"):
        from .ubuntu import Ubuntu as Desktop
    else:
        raise RuntimeError("VoiceType supports Windows, macOS and Linux")
    return Desktop(settings)

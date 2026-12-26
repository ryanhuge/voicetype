import logging
from contextlib import nullcontext


class Desktop:
    def __init__(self, settings):
        self.settings = settings

    def paste_guard(self):
        return nullcontext()

    def deliver(self, text, target):
        self.copy(text)
        if not target or self.settings.get_config().get("outputMode") == "copy":
            return False
        try:
            with self.paste_guard():
                current = self.capture()
                if not current or current.identity != target.identity:
                    return False
                self.paste(current)
                return True
        except Exception as exc:
            logging.warning("Manual paste required (%s)", type(exc).__name__)
            return False

    def schedule(self, callback):
        callback()

    def run_tray(self, tray):
        tray.run()

"""
設定頁面本地伺服器
啟動一個小型 HTTP 伺服器，讓使用者透過瀏覽器管理設定
提供 REST API 讀寫 config.json
"""

import json
import logging
import os
import sys
import threading
import webbrowser
from core import __version__
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

logger = logging.getLogger("VoiceType.SettingsServer")

_server_thread = None
_server_instance = None

# ── Windows 開機啟動 ─────────────────────────────────────────────────────────

_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_REG_NAME = "VoiceType"


def sync_autostart(enable: bool):
    """同步 Windows 登錄檔的開機啟動項"""
    if os.name != "nt":
        return
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG_PATH, 0,
                             winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE)
        if enable:
            if getattr(sys, 'frozen', False):
                exe_path = f'"{sys.executable}"'
            else:
                exe_path = f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'
            winreg.SetValueEx(key, _REG_NAME, 0, winreg.REG_SZ, exe_path)
            logger.info("Autostart enabled: %s", exe_path)
        else:
            try:
                winreg.DeleteValue(key, _REG_NAME)
                logger.info("Autostart disabled")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        logger.error("Failed to update autostart registry: %s", e)


class SettingsAPIHandler(BaseHTTPRequestHandler):
    """處理設定 API 和靜態檔案"""

    settings = None  # 由外部注入

    def _allowed(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        return (self.headers.get("Host") == origin[7:] and
                self.headers.get("Origin", origin) == origin)

    def do_GET(self):
        if not self._allowed():
            return self.send_error(403)
        path = urlparse(self.path).path
        if path == "/api/config":
            self._send_json(self.settings.get_config())
        elif path == "/api/health":
            self._send_json({"status": "ok", "version": __version__, "platform": self.server.platform,
                             "path": str(self.settings.config_path)})
        elif path in ("/", "/settings.html"):
            page = (Path(__file__).resolve().parent.parent / "ui" / "settings.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(page)
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._allowed() or self.headers.get_content_type() != "application/json":
            return self.send_error(403)
        parsed = urlparse(self.path)
        if parsed.path == "/api/config":
            # 更新設定
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                new_config = json.loads(body.decode("utf-8"))
                self.settings.update_all(new_config)
                # 同步開機啟動登錄檔
                if "autoStart" in new_config:
                    sync_autostart(new_config["autoStart"])
                self._send_json({"status": "ok", "message": "設定已儲存"})
                logger.info("設定已透過 Web UI 更新")
            except Exception as e:
                self._send_json({"status": "error", "message": str(e)}, code=400)

        elif parsed.path == "/api/config/key":
            # 更新單一 API Key
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body.decode("utf-8"))
                provider = data.get("provider")
                key = data.get("key", "")
                self.settings.set_api_key(provider, key)
                self._send_json({"status": "ok"})
            except Exception as e:
                self._send_json({"status": "error", "message": str(e)}, code=400)
        else:
            self._send_json({"error": "Not Found"}, code=404)

    def _send_json(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def log_message(self, format, *args):
        """靜默 HTTP 請求日誌（太多雜訊）"""
        pass


def start_settings_server(settings, port=18923, platform=sys.platform):
    global _server_instance, _server_thread
    if _server_instance is None:
        SettingsAPIHandler.settings = settings
        try:
            server = HTTPServer(("127.0.0.1", port), SettingsAPIHandler)
        except OSError:
            server = HTTPServer(("127.0.0.1", 0), SettingsAPIHandler)
        server.platform = platform
        _server_instance = server
        _server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        _server_thread.start()
    webbrowser.open(f"http://127.0.0.1:{_server_instance.server_port}/")


def stop_settings_server():
    global _server_instance
    if _server_instance:
        _server_instance.shutdown()
        _server_instance.server_close()
        _server_instance = None

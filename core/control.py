"""A per-user Unix socket lets a Wayland desktop shortcut toggle recording."""
import os
import socket
import threading


class ToggleSocket:
    def __init__(self, directory):
        self.path = directory / "toggle.sock"
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)

    def send(self):
        with self.sock:
            self.sock.sendto(b"toggle", str(self.path))

    def start(self, toggle):
        self.path.unlink(missing_ok=True)
        self.sock.bind(str(self.path))
        os.chmod(self.path, 0o600)
        self.sock.settimeout(0.25)

        def listen():
            while True:
                try:
                    command = self.sock.recv(16)
                except socket.timeout:
                    continue
                except OSError:
                    return
                if command == b"toggle":
                    toggle()

        self.thread = threading.Thread(target=listen, daemon=True)
        self.thread.start()

    def close(self):
        self.sock.close()
        if hasattr(self, 'thread'):
            self.thread.join(timeout=1)
        self.path.unlink(missing_ok=True)

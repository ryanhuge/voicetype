"""Stage the pinned multilingual Whisper Tiny weights for offline use."""
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen
from time import sleep

REV = "d90ca5fe260221311c53c58e660288d3deb8d356"
BASE = "https://huggingface.co/Systran/faster-whisper-tiny/resolve/" + REV
TARGET = Path(__file__).resolve().parents[1] / "assets" / "whisper-tiny"
CACHE = Path.home() / ".cache/huggingface/hub/models--Systran--faster-whisper-tiny/snapshots" / REV
FILES = {
    "config.json": "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
    "model.bin": "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def valid(path, digest):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest


def prepare():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as folder:
        for name, digest in FILES.items():
            path = TARGET / name
            if valid(path, digest):
                continue
            tmp = Path(folder) / name
            if valid(CACHE / name, digest):
                shutil.copyfile(CACHE / name, tmp)
            else:
                for attempt in range(3):
                    try:
                        with urlopen(f"{BASE}/{name}", timeout=90) as src, tmp.open("wb") as out:
                            shutil.copyfileobj(src, out)
                        break
                    except OSError:
                        if attempt == 2:
                            raise
                        sleep(2)
            if not valid(tmp, digest):
                raise ValueError(f"Unexpected Whisper file: {name}")
            tmp.replace(path)


if __name__ == "__main__":
    prepare()

#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ "$(uname -s)" != Darwin ]]; then
    echo "Please build on macOS."
    exit 1
fi
python3 -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"'
python3 -m venv .venv-mac
.venv-mac/bin/python -m pip install -r requirements.txt 'pyinstaller>=6.10'
.venv-mac/bin/python packaging/prepare_model.py
.venv-mac/bin/python -m PyInstaller --noconfirm --distpath dist/macos packaging/macos/VoiceType.spec
.venv-mac/bin/python -m unittest discover -s tests -q
dist/macos/VoiceType.app/Contents/MacOS/VoiceType --check
HF_HUB_OFFLINE=1 dist/macos/VoiceType.app/Contents/MacOS/VoiceType --check-local
ditto -c -k --keepParent dist/macos/VoiceType.app "dist/macos/VoiceType-$(uname -m).zip"
echo "VoiceType.app is ready in dist/macos."
if [[ -z "${CI:-}" ]]; then
    open -R dist/macos/VoiceType.app
fi

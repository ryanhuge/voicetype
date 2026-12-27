#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
version=$(python3 -c 'from core import __version__; print(__version__)')
arch=$(dpkg --print-architecture)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir -p dist/ubuntu
python3 packaging/prepare_model.py
python3 -m PyInstaller --noconfirm --onedir --name VoiceType \
    --distpath "$stage/dist" --workpath "$stage/work" --specpath "$stage" \
    --add-data "$PWD/ui/settings.html:ui" --add-data "$PWD/LICENSE:." \
    --hidden-import pystray._appindicator --hidden-import gi.repository.Gtk \
    --hidden-import gi.repository.AyatanaAppIndicator3 --hidden-import gi.repository.Gio \
    --exclude-module tkinter --exclude-module core.desktop.windows \
    --add-data "$PWD/assets/whisper-tiny:assets/whisper-tiny" \
    --add-data "$PWD/assets/WHISPER-LICENSE.txt:assets" \
    --collect-submodules av --collect-binaries ctranslate2 --collect-data faster_whisper \
    --exclude-module core.desktop.macos --exclude-module onnxruntime --exclude-module torch "$PWD/main.py"
"$stage/dist/VoiceType/VoiceType" --check
HF_HUB_OFFLINE=1 "$stage/dist/VoiceType/VoiceType" --check-local
tar -C "$stage/dist" -czf "dist/ubuntu/VoiceType-$version-Ubuntu-$arch.tar.gz" VoiceType

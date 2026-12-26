#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x dist/macos/VoiceType.app/Contents/MacOS/VoiceType ]]; then
    CI=1 bash "packaging/macos/Build VoiceType.command"
fi
open dist/macos/VoiceType.app

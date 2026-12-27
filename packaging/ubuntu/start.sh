#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
venv="${XDG_DATA_HOME:-$HOME/.local/share}/voicetype/venv"
if [ ! -f "$venv/.ready-0.2.1" ]; then
    python3 -m venv --system-site-packages "$venv"
    "$venv/bin/python" -m pip install -r requirements.txt
    touch "$venv/.ready-0.2.1"
fi
exec "$venv/bin/python" main.py "$@"

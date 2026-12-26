#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
version=$(python3 -c 'from core import __version__; print(__version__)')
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
app="$stage/usr/share/voicetype"
mkdir -p "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/share/applications" "$app" dist/ubuntu
cat > "$stage/DEBIAN/control" <<EOF
Package: voicetype
Version: $version
Architecture: all
Maintainer: VoiceType <ryanhuge@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-openai (>= 1.30), python3-pystray, python3-gi, python3-xlib, python3-sounddevice, python3-numpy, python3-pil, python3-requests, libportaudio2, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1, xdotool, xsel, wl-clipboard
Recommends: libcanberra-gtk3-module, gnome-shell-extension-appindicator
Description: VoiceType desktop dictation for X11 and Wayland
EOF
install -m 644 main.py LICENSE "$app/"
find config core ui -type f \( -name '*.py' -o -name 'settings.html' \) -exec install -Dm644 '{}' "$app/{}" \;
cat > "$stage/usr/bin/voicetype" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/share/voicetype/main.py "$@"
EOF
chmod 755 "$stage/usr/bin/voicetype"
cat > "$stage/usr/share/applications/voicetype.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=VoiceType
Comment=Desktop dictation
Exec=voicetype
Icon=audio-input-microphone
Terminal=false
Categories=Utility;Audio;
Actions=Toggle;

[Desktop Action Toggle]
Name=Start or stop dictation
Exec=voicetype --toggle
EOF
dpkg-deb --root-owner-group --build "$stage" "dist/ubuntu/voicetype_${version}_all.deb"

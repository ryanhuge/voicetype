#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
version=$(python3 -c 'from core import __version__; print(__version__)')
arch=$(dpkg --print-architecture)
archive="dist/ubuntu/VoiceType-$version-Ubuntu-$arch.tar.gz"
if [ ! -f "$archive" ]; then
    bash packaging/ubuntu/build-binary.sh
fi
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
app="$stage/opt/voicetype"
mkdir -p "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/share/applications" "$app" dist/ubuntu
cat > "$stage/DEBIAN/control" <<EOF
Package: voicetype
Version: $version
Architecture: $arch
Maintainer: VoiceType <ryanhuge@users.noreply.github.com>
Depends: libc6 (>= 2.43), libportaudio2, libgtk-3-0t64, libayatana-appindicator3-1, xdotool, xsel, wl-clipboard
Recommends: libcanberra-gtk3-module, gnome-shell-extension-appindicator
Description: VoiceType desktop dictation for X11 and Wayland
EOF
tar -xzf "$archive" -C "$app" --strip-components=1 --no-same-owner
test -x "$app/VoiceType"
test "$("$app/VoiceType" --version)" = "$version"
cat > "$stage/usr/bin/voicetype" <<'EOF'
#!/bin/sh
exec /opt/voicetype/VoiceType "$@"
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
dpkg-deb -Zgzip --root-owner-group --build "$stage" "dist/ubuntu/voicetype_${version}_${arch}.deb"

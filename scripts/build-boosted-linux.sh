#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

release=${1:?Pass a release tag such as v4.0.0-boosted.1}
if [[ ! $release =~ ^v([0-9]+\.[0-9]+\.[0-9]+)-boosted\.([0-9]+)$ ]]; then
    echo 'Expected a tag like v4.0.0-boosted.1' >&2
    exit 1
fi
version=${BASH_REMATCH[1]}
revision=${BASH_REMATCH[2]}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Voice following: bundle the offline recognizer when it is installed (the speech model is downloaded by the app)
extra=()
if python -c 'import vosk' 2>/dev/null; then
    extra+=(--collect-all vosk)
fi
python -m PyInstaller --noconfirm --name openlp-boosted --collect-all openlp --collect-all qtawesome "${extra[@]}" \
    --exclude-module PyQt5 --exclude-module PyQt6 --exclude-module PySide6.QtDataVisualization \
    --distpath "$work/dist" --workpath "$work/build" --specpath "$work" --paths "$PWD" "$PWD/run_openlp.py"

package="$work/package"
app="$package/opt/openlp-boosted"
install -d "$app/i18n" "$package/DEBIAN" "$package/usr/bin" "$package/usr/share/applications" \
    "$package/usr/share/icons/hicolor/256x256/apps"
cp -a "$work/dist/openlp-boosted/." "$app/"
cp -a openlp/plugins "$app/"
for resource in core/display/html core/lib/json core/ui/fonts; do
    install -d "$app/$(dirname "$resource")"
    cp -a "openlp/$resource" "$app/$resource"
done
cp LICENSE copyright.txt "$app/"
printf '%s\n' "$version+boosted.$revision" > "$app/.version"
for translation in resources/i18n/*.ts; do
    name=$(basename "$translation" .ts)
    pyside6-lrelease -silent "$translation" -qm "$app/i18n/$name.qm"
done
cat > "$package/usr/bin/openlp-boosted" <<'LAUNCHER'
#!/bin/sh
exec /opt/openlp-boosted/openlp-boosted "$@"
LAUNCHER
chmod 755 "$package/usr/bin/openlp-boosted"
install -m 644 resources/images/openlp-logo-256x256.png \
    "$package/usr/share/icons/hicolor/256x256/apps/openlp-boosted.png"
cat > "$package/usr/share/applications/openlp-boosted.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=OpenLP Boosted
Exec=openlp-boosted %F
Icon=openlp-boosted
Terminal=false
Categories=AudioVideo;Presentation;
DESKTOP
# The program needs at least the C library it was built with
libc_version=$(dpkg-query -W -f='${Version}' libc6 | sed 's/-.*//')
cat > "$package/DEBIAN/control" <<CONTROL
Package: openlp-boosted
Version: $version+boosted.$revision
Section: video
Priority: optional
Architecture: amd64
Maintainer: OpenLP Boosted contributors
Depends: libc6 (>= $libc_version), libgl1, libegl1, libdbus-1-3, libfontconfig1, libglib2.0-0t64 | libglib2.0-0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-image0, libxcb-render-util0, libxcb-shape0, libxcb-xinerama0, libxcomposite1, libxdamage1, libxfixes3, libxrandr2, libnss3, libasound2t64 | libasound2
Recommends: libreoffice-impress
Description: OpenLP Boosted desktop presentation software
 Fork of OpenLP with a streamlined live workflow, mobile remote, OBS Studio
 integration and offline voice following of songs.
CONTROL

mkdir -p dist
dpkg-deb --root-owner-group -Zzstd -z8 --build "$package" "dist/OpenLP-Boosted-$release-amd64.deb"

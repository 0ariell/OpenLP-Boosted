#!/bin/sh
set -eu
cd "$(dirname "$0")"
package=OpenLP-Boosted-v4.0.0-boosted.2-Debian13-amd64.deb
temporary=$(mktemp "./$package.XXXXXX")
trap 'rm -f "$temporary"' EXIT
base=https://raw.githubusercontent.com/0ariell/OpenLP-Boosted/download-v4.0.0-boosted.2-debian
for part in installer.part00 installer.part01 installer.part02 installer.part03; do
    if [ -f "$part" ]; then
        cat "$part" >> "$temporary"
    else
        curl -fsSL --retry 2 "$base/$part" >> "$temporary"
    fi
done
printf '%s  %s\n' '89bec1a4381ab85f0cd6dd8c8fab70398d54b4b8d76310d251c6068714ffcd0b' "$temporary" \
    | sha256sum -c -
mv -- "$temporary" "$package"
printf 'Instalador listo: %s\n' "$package"

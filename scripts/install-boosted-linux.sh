#!/usr/bin/env bash
# Installs OpenLP Boosted for the current user on Linux, from this folder (no root needed, except for the optional
# system libraries it tells you about). It creates a private Python environment, adds a launcher called
# "openlp-boosted" and an entry in the applications menu.
#
#   ./scripts/install-boosted-linux.sh              install or update
#   ./scripts/install-boosted-linux.sh --uninstall  remove it (your songs and settings are kept)
#
# Environment variables (mostly for testing): PREFIX = where to install (default ~/.local/share/openlp-boosted),
# BIN_DIR (default ~/.local/bin), APPS_DIR (default ~/.local/share/applications), PYTHON (default python3).
set -euo pipefail

source_dir=$(cd "$(dirname "$0")/.." && pwd)
prefix=${PREFIX:-$HOME/.local/share/openlp-boosted}
bin_dir=${BIN_DIR:-$HOME/.local/bin}
apps_dir=${APPS_DIR:-$HOME/.local/share/applications}
python=${PYTHON:-python3}

if [[ ${1:-} == --uninstall ]]; then
    rm -rf "$prefix" "$bin_dir/openlp-boosted" "$apps_dir/openlp-boosted.desktop"
    echo "OpenLP Boosted removed. Your data (songs, services, settings) was not touched."
    exit 0
fi

if ! "$python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    echo "Python 3.10 or newer is needed (found: $("$python" --version 2>&1 || echo none))." >&2
    exit 1
fi
if ! "$python" -c 'import venv, ensurepip' 2>/dev/null; then
    echo "The Python venv module is missing. On Debian/Ubuntu: sudo apt install python3-venv" >&2
    exit 1
fi

echo "Installing into $prefix"
rm -rf "$prefix/app"
mkdir -p "$prefix" "$bin_dir" "$apps_dir"
# Copy the program (not the git history, caches or tests)
mkdir -p "$prefix/app"
(cd "$source_dir" && tar --exclude='__pycache__' --exclude='*.pyc' -cf - openlp resources run_openlp.py LICENSE \
    copyright.txt pyproject.toml) | tar -xf - -C "$prefix/app"
# The version comes from the git tag when there is one; the packaging tools cannot read "-boosted" tags
version=$(cd "$source_dir" && git describe --tags 2>/dev/null | sed 's/^v//' || true)
printf '%s\n' "${version:-4.0.0-boosted}" > "$prefix/app/openlp/.version"

if [[ ! -x $prefix/venv/bin/python ]]; then
    "$python" -m venv "$prefix/venv"
fi
"$prefix/venv/bin/python" -m pip install --quiet --upgrade pip

# Install the dependencies listed in pyproject.toml (the program itself runs from the copy above)
"$prefix/venv/bin/python" - "$source_dir/pyproject.toml" > "$prefix/requirements.txt" <<'PY'
import sys
import tomllib

with open(sys.argv[1], 'rb') as pyproject:
    for requirement in tomllib.load(pyproject)['project']['dependencies']:
        # PyICU needs a compiler and the ICU headers; OpenLP works without it (it only sorts names less exactly)
        if not requirement.lower().startswith('pyicu'):
            print(requirement)
PY
"$prefix/venv/bin/python" -m pip install --quiet -r "$prefix/requirements.txt"
if "$prefix/venv/bin/python" -m pip install --quiet PyICU >/dev/null 2>&1; then
    echo "Installed PyICU (better sorting of names)."
else
    echo "Skipped PyICU (it needs: sudo apt install libicu-dev pkg-config python3-dev g++). Not required."
fi

cat > "$bin_dir/openlp-boosted" <<LAUNCHER
#!/bin/sh
exec "$prefix/venv/bin/python" "$prefix/app/run_openlp.py" "\$@"
LAUNCHER
chmod 755 "$bin_dir/openlp-boosted"
icon="$prefix/app/resources/images/openlp-logo-256x256.png"
cat > "$apps_dir/openlp-boosted.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=OpenLP Boosted
Comment=Church presentation and lyrics projection
Exec=$bin_dir/openlp-boosted %F
Icon=$icon
Terminal=false
Categories=AudioVideo;Presentation;
DESKTOP

echo
echo "Done. Start it from the applications menu (OpenLP Boosted) or with: openlp-boosted"
case ":$PATH:" in
    *":$bin_dir:"*) ;;
    *) echo "Note: $bin_dir is not in your PATH; use $bin_dir/openlp-boosted or open a new terminal." ;;
esac
echo
echo "If the window does not open, install the Qt system libraries (Debian/Ubuntu):"
echo "  sudo apt install libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \\"
echo "       libxcb-image0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libnss3 libasound2t64"
echo "For LibreOffice presentations (.pptx/.odp) also: sudo apt install libreoffice-impress python3-uno"
echo "  (python3-uno only works with the system Python; PDF presentations always work.)"

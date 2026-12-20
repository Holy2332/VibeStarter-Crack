#!/bin/bash
# install-tools.sh - installe v3d et vibestarter-engine dans WSL/Linux.
# A lancer depuis WSL : bash install-tools.sh
set -e

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HERE/bin"

for f in v3d vibestarter-engine vvfx; do
  if [ ! -f "$BIN/$f" ]; then
    echo "ERREUR : $BIN/$f est absent. Lance ce script depuis le dossier du projet."
    exit 1
  fi
done

mkdir -p /opt/vibestarter/bin
install -m 755 "$BIN/v3d"                /usr/local/bin/v3d
install -m 755 "$BIN/vibestarter-engine" /opt/vibestarter/bin/vibestarter-engine
install -m 755 "$BIN/vvfx"               /opt/vibestarter/bin/vvfx

echo "installes :"
echo "  /usr/local/bin/v3d"
echo "  /opt/vibestarter/bin/vibestarter-engine"
echo "  /opt/vibestarter/bin/vvfx"
echo

v3d --version
/opt/vibestarter/bin/vibestarter-engine version

#!/usr/bin/env bash
# Everbloom SSH installer dispatcher: Termux on Android, Linux elsewhere.
#   bash install.sh           auto-detect platform
#   bash install.sh --gui     (Linux) also install the PySide6 GUI
set -euo pipefail

cd "$(dirname "$0")"

case "${PREFIX:-}" in
  *com.termux*)
    exec bash ./install_termux.sh "$@"
    ;;
esac

if [ -n "${TERMUX_VERSION:-}" ] || command -v pkg >/dev/null 2>&1 && [ -d /data/data/com.termux ]; then
  exec bash ./install_termux.sh "$@"
fi

exec bash ./install_linux.sh "$@"

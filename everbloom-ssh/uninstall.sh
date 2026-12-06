#!/usr/bin/env bash
# Everbloom SSH uninstaller.
# Removes the project venv and our launcher only.
# Your configuration (~/.config/everbloom-ssh: profiles, known_hosts,
# history, generated keys) is KEPT unless you pass --purge-config.
set -euo pipefail

cd "$(dirname "$0")"
PURGE=0
[ "${1:-}" = "--purge-config" ] && PURGE=1

echo "🌸 Everbloom SSH uninstaller"

for dir in "${PREFIX:-}/bin" "$HOME/.local/bin"; do
  launcher="$dir/everbloom-ssh"
  if [ -f "$launcher" ] && grep -q "EVERBLOOM-SSH-LAUNCHER" "$launcher" 2>/dev/null; then
    echo "==> Removing launcher $launcher"
    rm -f "$launcher"
  fi
done

echo "==> Removing virtual environment (.venv)"
rm -rf .venv

CONFIG_DIR="${EVERBLOOM_SSH_HOME:-$HOME/.config/everbloom-ssh}"
if [ "$PURGE" = "1" ]; then
  echo "!! --purge-config given: deleting $CONFIG_DIR (profiles, known_hosts, history, keys)"
  rm -rf "$CONFIG_DIR"
else
  echo "Configuration kept at: $CONFIG_DIR"
  echo "(Re-run with --purge-config to delete it permanently.)"
fi

echo "✓ Uninstalled. Existing SSH keys elsewhere (~/.ssh) were never touched."

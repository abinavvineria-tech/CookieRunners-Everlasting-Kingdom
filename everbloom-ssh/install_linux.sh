#!/usr/bin/env bash
# Everbloom SSH — Ubuntu/Linux installer.
# Usage:
#   bash install_linux.sh           CLI + TUI
#   bash install_linux.sh --gui     also install PySide6 GUI + desktop launcher
set -euo pipefail

cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"
INSTALL_GUI=0
[ "${1:-}" = "--gui" ] && INSTALL_GUI=1

echo "🌸 Everbloom SSH — White Lily Edition (Linux installer)"
echo "   Project: $PROJECT_DIR"

PY="$(command -v python3)"
"$PY" -m venv .venv

echo "==> Installing Everbloom SSH into .venv"
.venv/bin/pip install --upgrade pip >/dev/null 2>&1 || true
.venv/bin/pip install -e .
if [ "$INSTALL_GUI" = "1" ]; then
  echo "==> Installing PySide6 desktop GUI dependencies"
  .venv/bin/pip install -r requirements-gui.txt
fi

LAUNCHER_DIR="$HOME/.local/bin"
mkdir -p "$LAUNCHER_DIR"
LAUNCHER="$LAUNCHER_DIR/everbloom-ssh"
if [ -e "$LAUNCHER" ] && ! grep -q "EVERBLOOM-SSH-LAUNCHER" "$LAUNCHER" 2>/dev/null; then
  echo "!! $LAUNCHER already exists and is not ours — leaving it untouched." >&2
  echo "!! Run with: $PROJECT_DIR/.venv/bin/python -m everbloom_ssh" >&2
  exit 1
fi
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
# EVERBLOOM-SSH-LAUNCHER (managed by install_linux.sh)
exec "$PROJECT_DIR/.venv/bin/python" -m everbloom_ssh "\$@"
EOF
chmod +x "$LAUNCHER"

if [ "$INSTALL_GUI" = "1" ]; then
  DESKTOP_DIR="$HOME/.local/share/applications"
  mkdir -p "$DESKTOP_DIR"
  sed "s|Exec=everbloom-ssh gui|Exec=$LAUNCHER gui|" assets/everbloom-ssh.desktop > "$DESKTOP_DIR/everbloom-ssh.desktop"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" || true
  echo "==> Desktop launcher installed: $DESKTOP_DIR/everbloom-ssh.desktop"
fi

echo "==> Smoke test"
"$LAUNCHER" version
"$LAUNCHER" config init

cat <<EOF

✓ Everbloom SSH installed.

Next steps:
  everbloom-ssh keygen --type ed25519
  everbloom-ssh add myserver --host example.com --user alice --auth key --key ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
  everbloom-ssh trust myserver
  everbloom-ssh            # TUI
  everbloom-ssh gui        # desktop GUI (with --gui install)
  everbloom-ssh connect myserver

Config: ~/.config/everbloom-ssh (override with \$EVERBLOOM_SSH_HOME)
EOF

#!/data/data/com.termux/files/usr/bin/env bash
# Everbloom SSH — Termux (Android) installer.
#
# Why pkg python-pynacl / python-cryptography first:
#   PyNaCl's bundled libsodium fails to build on Android, and pip-built
#   cryptography wheels can be broken on Termux's Python. Termux ships
#   both as native packages; the venv is created with
#   --system-site-packages so pip sees (and keeps) those versions.
set -euo pipefail

cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

echo "🌸 Everbloom SSH — White Lily Edition (Termux installer)"
echo "   Project: $PROJECT_DIR"

PY="${PREFIX:-/data/data/com.termux/files/usr}/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"

echo "==> Installing system packages (python, openssh, python-pynacl, python-cryptography)"
pkg install -y python openssh python-pynacl python-cryptography

echo "==> Creating virtual environment (.venv, --system-site-packages)"
rm -rf .venv
"$PY" -m venv --system-site-packages .venv

echo "==> Installing Everbloom SSH (editable)"
.venv/bin/pip install --upgrade pip >/dev/null 2>&1 || true
.venv/bin/pip install -e .
if [ "${1:-}" = "--dev" ]; then
  .venv/bin/pip install -r requirements-dev.txt
fi

# Launcher: prefer $PREFIX/bin (on PATH in Termux), fall back to ~/.local/bin.
LAUNCHER_DIR="${PREFIX:-$HOME/.local}/bin"
[ -d "$LAUNCHER_DIR" ] && [ -w "$LAUNCHER_DIR" ] || LAUNCHER_DIR="$HOME/.local/bin"
mkdir -p "$LAUNCHER_DIR"
LAUNCHER="$LAUNCHER_DIR/everbloom-ssh"
if [ -e "$LAUNCHER" ] && ! grep -q "EVERBLOOM-SSH-LAUNCHER" "$LAUNCHER" 2>/dev/null; then
  if [ "${1:-}" != "--force" ] && [ "${2:-}" != "--force" ]; then
    echo "!! $LAUNCHER already exists and is not ours — leaving it untouched." >&2
    echo "!! Run the app with: $PROJECT_DIR/.venv/bin/python -m everbloom_ssh" >&2
    exit 1
  fi
fi
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
# EVERBLOOM-SSH-LAUNCHER (managed by install_termux.sh)
exec "$PROJECT_DIR/.venv/bin/python" -m everbloom_ssh "\$@"
EOF
chmod +x "$LAUNCHER"

echo "==> Smoke test"
"$LAUNCHER" version
"$LAUNCHER" config init

cat <<EOF

✓ Everbloom SSH installed.

Next steps:
  everbloom-ssh keygen --type ed25519
  everbloom-ssh keys pub ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
  # install that public key on your server (see: everbloom-ssh keys install-help <key>)
  everbloom-ssh add myserver --host example.com --user alice --auth key --key ~/.config/everbloom-ssh/keys/id_everbloom_ed25519
  everbloom-ssh trust myserver     # verify the SHA256 fingerprint, then confirm
  everbloom-ssh                    # White Lily TUI (interactive terminal)
  everbloom-ssh connect myserver   # interactive shell

Config:  ~/.config/everbloom-ssh  (override with \$EVERBLOOM_SSH_HOME)
Note: the PySide6 GUI is Linux-desktop only; on Termux use the TUI/CLI.
EOF

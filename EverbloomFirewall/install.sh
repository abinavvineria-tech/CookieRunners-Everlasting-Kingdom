#!/data/data/com.termux/files/usr/bin/env bash
# install.sh — Everbloom Firewall / CRU Guard installer for native Termux.
#
# Cookie Runners United
# One Run. One Dream. One Secure Kingdom.
#
# Safety guarantees:
#   * Never requires root.
#   * Never overwrites an existing installation without creating a backup.
#   * Never modifies an existing ~/.everbloom/firewall configuration.
#   * Never runs privileged or kernel-level network commands.

set -uo pipefail

PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
HOME_DIR="${HOME:-/data/data/com.termux/files/home}"
INSTALL_ROOT="$PREFIX/share/everbloom-firewall"
BIN_DIR="$PREFIX/bin"
CONFIG_DIR="$HOME_DIR/.everbloom/firewall"

GOLD=$'\033[38;5;226m'
BLUE=$'\033[38;5;63m'
WHITE=$'\033[38;5;255m'
GREEN=$'\033[38;5;46m'
RED=$'\033[38;5;196m'
DIM=$'\033[38;5;244m'
RESET=$'\033[0m'

info()  { printf '%s[INFO]%s %s\n' "$BLUE" "$RESET" "$1"; }
ok()    { printf '%s[ OK ]%s %s\n' "$GREEN" "$RESET" "$1"; }
warn()  { printf '%s[WARN]%s %s\n' "$GOLD" "$RESET" "$1"; }
fail()  { printf '%s[FAIL]%s %s\n' "$RED" "$RESET" "$1"; }
banner(){ printf '%s\n' "$GOLD Everbloom Firewall — CRU Guard installer $RESET"; printf '%s\n' "$DIM Cookie Runners United · One Run. One Dream. One Secure Kingdom. $RESET"; echo; }

# Resolve the directory containing this script.
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

banner

# ---------------------------------------------------------------------------
# 1. Preflight checks
# ---------------------------------------------------------------------------
info "Checking prerequisites…"

PYTHON=""
for candidate in "$PREFIX/bin/python3" python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done

if [ -z "$PYTHON" ]; then
  fail "python3 was not found."
  fail "Install it with:  pkg install python"
  exit 1
fi
ok "Python: $("$PYTHON" -V 2>&1)"

if command -v jq >/dev/null 2>&1; then
  ok "jq: $(jq --version)"
else
  warn "jq is missing (optional):  pkg install jq"
fi

if command -v gum >/dev/null 2>&1; then
  ok "gum: $(command -v gum)"
else
  warn "gum is missing — interactive menus will fall back to plain text."
  warn "Install it with:  pkg install gum"
fi

if [ "$(id -u)" = "0" ]; then
  warn "Running as root. CRU Guard is designed for a normal Termux user."
  warn "It does not need root and will not use privileged network commands."
fi

# ---------------------------------------------------------------------------
# 2. Back up any existing installation
# ---------------------------------------------------------------------------
STAMP="$(date +%Y%m%d-%H%M%S)"

if [ -d "$INSTALL_ROOT" ]; then
  BACKUP_TARGET="$INSTALL_ROOT.backup-$STAMP"
  info "Existing installation found — backing up to $BACKUP_TARGET"
  if cp -a "$INSTALL_ROOT" "$BACKUP_TARGET" 2>/dev/null; then
    ok "Backup created: $BACKUP_TARGET"
  else
    fail "Could not back up the existing installation. Aborting."
    exit 1
  fi
fi

if [ -f "$BIN_DIR/cruguard" ]; then
  BIN_BACKUP="$BIN_DIR/cruguard.backup-$STAMP"
  info "Existing cruguard binary found — backing up to $BIN_BACKUP"
  cp -a "$BIN_DIR/cruguard" "$BIN_BACKUP" 2>/dev/null && ok "Backup created: $BIN_BACKUP"
fi

# ---------------------------------------------------------------------------
# 3. Install the engine
# ---------------------------------------------------------------------------
info "Installing the CRU Guard engine into $INSTALL_ROOT…"
rm -rf "$INSTALL_ROOT" 2>/dev/null
mkdir -p "$INSTALL_ROOT/src" || { fail "Cannot create $INSTALL_ROOT"; exit 1; }
cp -a "$SOURCE_DIR/src/." "$INSTALL_ROOT/src/" || { fail "Failed to copy engine sources"; exit 1; }
if [ -d "$SOURCE_DIR/config" ]; then
  cp -a "$SOURCE_DIR/config" "$INSTALL_ROOT/" 2>/dev/null
fi
if [ -d "$SOURCE_DIR/policies" ]; then
  cp -a "$SOURCE_DIR/policies" "$INSTALL_ROOT/" 2>/dev/null
fi
if [ -f "$SOURCE_DIR/run.sh" ]; then
  cp "$SOURCE_DIR/run.sh" "$INSTALL_ROOT/run.sh" 2>/dev/null
  chmod 755 "$INSTALL_ROOT/run.sh" 2>/dev/null
fi
chmod 700 "$INSTALL_ROOT" 2>/dev/null
ok "Engine installed."

# ---------------------------------------------------------------------------
# 4. Install the CLI launcher
# ---------------------------------------------------------------------------
info "Installing the cruguard command into $BIN_DIR…"
mkdir -p "$BIN_DIR"
cp "$SOURCE_DIR/cruguard" "$BIN_DIR/cruguard" || { fail "Failed to install cruguard"; exit 1; }
chmod 755 "$BIN_DIR/cruguard"
ok "Installed: $BIN_DIR/cruguard"

# ---------------------------------------------------------------------------
# 5. Prepare the configuration directory (never overwriting)
# ---------------------------------------------------------------------------
info "Preparing the configuration directory $CONFIG_DIR…"
mkdir -p "$CONFIG_DIR" "$CONFIG_DIR/logs" "$CONFIG_DIR/backups" "$CONFIG_DIR/profiles" "$CONFIG_DIR/wrappers"
chmod 700 "$CONFIG_DIR" "$CONFIG_DIR/logs" "$CONFIG_DIR/backups" "$CONFIG_DIR/profiles" "$CONFIG_DIR/wrappers"

if [ -f "$CONFIG_DIR/rules.json" ]; then
  ok "Existing rules.json preserved — your configuration was not overwritten."
else
  printf '%s\n' '{' '  "schema_version": 1,' '  "rules": []' '}' > "$CONFIG_DIR/rules.json"
  chmod 600 "$CONFIG_DIR/rules.json"
  ok "Created a fresh rules.json."
fi

if [ -f "$CONFIG_DIR/config.json" ]; then
  ok "Existing config.json preserved."
else
  printf '%s\n' '{' '  "version": "1.0.0",' '  "engine": "CRU Guard",' '  "organization": "Cookie Runners United"' '}' > "$CONFIG_DIR/config.json"
  chmod 600 "$CONFIG_DIR/config.json"
  ok "Created a fresh config.json."
fi

# Copy the example policies without overwriting user edits.
if [ -d "$SOURCE_DIR/policies" ] && [ -d "$CONFIG_DIR/policies" ]; then
  cp -an "$SOURCE_DIR/policies/." "$CONFIG_DIR/policies/" 2>/dev/null
  ok "Example policies copied (existing files left untouched)."
fi

# ---------------------------------------------------------------------------
# 6. Verify
# ---------------------------------------------------------------------------
info "Verifying the installation…"
if "$BIN_DIR/cruguard" --version >/dev/null 2>&1; then
  ok "cruguard is working: $("$BIN_DIR/cruguard" --version 2>&1)"
else
  fail "cruguard did not run successfully. Try: $BIN_DIR/cruguard --help"
  exit 1
fi

echo
printf '%s\n' "$GOLD==============================================$RESET"
printf '%s\n' "$GOLD Everbloom Firewall is installed — One Run. One Dream. One Secure Kingdom.$RESET"
printf '%s\n' "$GOLD==============================================$RESET"
echo
echo "Next steps:"
echo "  cruguard status            # show the current protection status"
echo "  cruguard menu              # open the interactive Everbloom menu"
echo "  cruguard profile list      # list the security profiles"
echo "  cruguard profile apply cru # apply the Cookie Runners United profile"
echo "  cruguard monitor           # probe services for LAN exposure"
echo
printf '%s\n' "$DIM CRU Guard is a user-space service exposure manager. It does not filter"
printf '%s\n' "$DIM packets and does not provide system-wide Android firewall protection.$RESET"
echo
exit 0

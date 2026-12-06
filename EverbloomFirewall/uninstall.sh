#!/data/data/com.termux/files/usr/bin/env bash
# uninstall.sh — remove Everbloom Firewall / CRU Guard from Termux.
#
# Safety guarantees:
#   * Never requires root.
#   * Never deletes configuration without an explicit --purge flag AND a
#     timestamped backup being taken first.
#   * Never touches running services.

set -uo pipefail

PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
HOME_DIR="${HOME:-/data/data/com.termux/files/home}"
INSTALL_ROOT="$PREFIX/share/everbloom-firewall"
BIN_DIR="$PREFIX/bin"
CONFIG_DIR="$HOME_DIR/.everbloom/firewall"

GOLD=$'\033[38;5;226m'
BLUE=$'\033[38;5;63m'
GREEN=$'\033[38;5;46m'
RED=$'\033[38;5;196m'
DIM=$'\033[38;5;244m'
RESET=$'\033[0m'

PURGE=0
FORCE=0

for arg in "$@"; do
  case "$arg" in
    --purge) PURGE=1 ;;
    --force|--yes|-y) FORCE=1 ;;
    --help|-h)
      cat <<'USAGE'
uninstall.sh — Everbloom Firewall / CRU Guard

Usage:
  bash uninstall.sh            Remove the engine and the cruguard command.
                               Configuration and audit logs are KEPT.
  bash uninstall.sh --purge    Also remove ~/.everbloom/firewall after
                               taking a timestamped backup.
  bash uninstall.sh --force    Skip the confirmation prompt.

Running services are never stopped or modified.
USAGE
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n' "$arg" >&2
      exit 2
      ;;
  esac
done

info() { printf '%s[INFO]%s %s\n' "$BLUE" "$RESET" "$1"; }
ok()   { printf '%s[ OK ]%s %s\n' "$GREEN" "$RESET" "$1"; }
warn() { printf '%s[WARN]%s %s\n' "$GOLD" "$RESET" "$1"; }
fail() { printf '%s[FAIL]%s %s\n' "$RED" "$RESET" "$1"; }

printf '%s\n' "$GOLD Everbloom Firewall — CRU Guard uninstaller $RESET"
echo

if [ "$PURGE" -eq 1 ] && [ "$FORCE" -eq 0 ]; then
  warn "--purge will delete $CONFIG_DIR (a backup is taken first)."
  printf 'Type %syes%s to continue: ' "$GOLD" "$RESET"
  read -r answer
  if [ "$answer" != "yes" ]; then
    info "Cancelled. Nothing was changed."
    exit 0
  fi
fi

# ---------------------------------------------------------------------------
# Remove the command
# ---------------------------------------------------------------------------
if [ -f "$BIN_DIR/cruguard" ]; then
  rm -f "$BIN_DIR/cruguard"
  ok "Removed $BIN_DIR/cruguard"
else
  info "cruguard was not installed in $BIN_DIR"
fi

# Remove leftover backups of the launcher.
find "$BIN_DIR" -maxdepth 1 -name 'cruguard.backup-*' -type f -mtime +30 -delete 2>/dev/null

# ---------------------------------------------------------------------------
# Remove the engine
# ---------------------------------------------------------------------------
if [ -d "$INSTALL_ROOT" ]; then
  rm -rf "$INSTALL_ROOT"
  ok "Removed $INSTALL_ROOT"
else
  info "Engine directory was not present"
fi

# ---------------------------------------------------------------------------
# Optionally purge the configuration
# ---------------------------------------------------------------------------
if [ "$PURGE" -eq 1 ]; then
  if [ -d "$CONFIG_DIR" ]; then
    STAMP="$(date +%Y%m%d-%H%M%S)"
    BACKUP_ROOT="$HOME_DIR/.everbloom/firewall-backups"
    mkdir -p "$BACKUP_ROOT"
    ARCHIVE="$BACKUP_ROOT/firewall-$STAMP.tar.gz"
    if tar -czf "$ARCHIVE" -C "$HOME_DIR/.everbloom" firewall 2>/dev/null; then
      ok "Configuration backed up to $ARCHIVE"
      rm -rf "$CONFIG_DIR"
      ok "Removed $CONFIG_DIR"
    else
      fail "Backup failed — configuration was NOT deleted."
      exit 1
    fi
  else
    info "Configuration directory was not present"
  fi
else
  info "Configuration kept at $CONFIG_DIR"
  info "Reinstall with 'bash install.sh' to restore your setup."
fi

echo
printf '%s\n' "$GOLD==============================================$RESET"
printf '%s\n' "$GOLD Everbloom Firewall has been removed.$RESET"
printf '%s\n' "$GOLD One Run. One Dream. One Secure Kingdom.$RESET"
printf '%s\n' "$GOLD==============================================$RESET"
echo
printf '%s\n' "$DIM Your running services were not stopped or modified.$RESET"
exit 0

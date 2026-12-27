#!/usr/bin/env bash
# install.sh — Universal installer for Oh My CookieRunners (OMCR).
#
# Installs OMCR into ~/.omcr, provisions the default (Everbloom) profile,
# backs up any existing configurations before touching them, and wires up
# the detected adapters (Hermes, Pi, OpenCode, Xonsh, Neovim, Zsh).
#
# Safety:
#   * Never requires root.
#   * Never overwrites existing configs without --approve.
#   * Always creates a timestamped backup before modifications.
#   * Never touches Hermes/Pi/OpenCode secret data (.env, auth.json, keys).
#   * Reversible: re-run with --undo to restore the pre-install backup.
#
# Usage:
#   bash install.sh                 # install with Everbloom profile
#   bash install.sh --profile developer
#   bash install.sh --dry-run       # show what would happen, write nothing
#   bash install.sh --approve       # allow overwriting existing OMCR config
#   bash install.sh --undo          # restore most recent pre-install backup
set -euo pipefail

OMCR_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"

DRY_RUN=0
APPROVE=0
UNDO=0
PROFILE="everbloom"

log()  { printf '%s\n' "$*"; }
info() { printf '  ℹ️  %s\n' "$*"; }
ok()   { printf '  ✅  %s\n' "$*"; }
warn() { printf '  ⚠️  %s\n' "$*" >&2; }
err()  { printf '  ❌  %s\n' "$*" >&2; }

usage() {
  cat <<EOF
Oh My CookieRunners — universal configuration manager
Motto: One Run. One Dream. One United. 🌸🍪

Usage: bash install.sh [options]

Options:
  --profile <name>   Profile to install (default: everbloom)
  --dry-run          Show what would happen; write nothing
  --approve          Allow overwriting an existing OMCR config
  --undo             Restore the most recent pre-install backup (reverse install)
  -h, --help         Show this help
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --profile) PROFILE="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --approve) APPROVE=1; shift ;;
    --undo) UNDO=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) err "Unknown option: $1"; usage; exit 2 ;;
  esac
done

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  err "Python interpreter '$PYTHON' not found."
  exit 1
fi

if [ "$UNDO" -eq 1 ]; then
  info "Reversing OMCR installation (--undo)..."
  if [ "$DRY_RUN" -eq 1 ]; then
    info "[dry-run] would run: $PYTHON \"$OMCR_DIR/omcr.py\" install --undo --dry-run"
  else
    $PYTHON "$OMCR_DIR/omcr.py" install --undo --approve
  fi
  exit $?
fi

info "Target directory: ~/.omcr"
info "Profile: $PROFILE"
[ "$DRY_RUN" -eq 1 ] && warn "DRY-RUN MODE: nothing will be written."

APPROVE_FLAG=""
[ "$APPROVE" -eq 1 ] && APPROVE_FLAG="--approve"
DRY_FLAG=""
[ "$DRY_RUN" -eq 1 ] && DRY_FLAG="--dry-run"

$PYTHON "$OMCR_DIR/omcr.py" install "$PROFILE" $DRY_FLAG $APPROVE_FLAG

exit $?

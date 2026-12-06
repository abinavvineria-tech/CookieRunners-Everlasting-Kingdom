#!/data/data/com.termux/files/usr/bin/env bash
# run.sh — Everbloom Firewall / CRU Guard launcher
#
# Cookie Runners United
# One Run. One Dream. One Secure Kingdom.
#
# Usage:
#   ./run.sh                  open the interactive Everbloom menu
#   ./run.sh <command> ...    run any cruguard command, e.g.:
#                               ./run.sh status
#                               ./run.sh monitor
#                               ./run.sh allow gitea --scope lan
#                               ./run.sh profile apply cru
#                               ./run.sh --help
#
# This script never requires root, never runs privileged network commands,
# and never stops or restarts a service. It only launches the engine.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"

GOLD=$'\033[38;5;226m'
BLUE=$'\033[38;5;63m'
WHITE=$'\033[38;5;255m'
GREEN=$'\033[38;5;46m'
RED=$'\033[38;5;196m'
DIM=$'\033[38;5;244m'
RESET=$'\033[0m'

info() { printf '%s[INFO]%s %s\n' "$BLUE" "$RESET" "$1"; }
ok()   { printf '%s[ OK ]%s %s\n' "$GREEN" "$RESET" "$1"; }
warn() { printf '%s[WARN]%s %s\n' "$GOLD" "$RESET" "$1"; }
fail() { printf '%s[FAIL]%s %s\n' "$RED" "$RESET" "$1"; }

# --- locate the engine -----------------------------------------------------
# Prefer the checkout next to this script (so development edits take effect
# immediately), then fall back to the installed copy.
ENGINE_SRC=""
for candidate in \
  "$SCRIPT_DIR/src" \
  "$PREFIX/share/everbloom-firewall/src"; do
  if [ -d "$candidate/everbloom_firewall" ]; then
    ENGINE_SRC="$candidate"
    break
  fi
done

if [ -z "$ENGINE_SRC" ]; then
  fail "The CRU Guard engine could not be located." >&2
  {
    printf '%s\n' "   Looked in:"
    printf '%s\n' "     $SCRIPT_DIR/src"
    printf '%s\n' "     $PREFIX/share/everbloom-firewall/src"
    printf '%s\n' "   Install it with:  bash install.sh"
  } >&2
  exit 127
fi

# --- locate python ---------------------------------------------------------
PYTHON=""
for candidate_python in \
  "$PREFIX/bin/python3" \
  "$(command -v python3 2>/dev/null)" \
  "$(command -v python 2>/dev/null)"; do
  if [ -n "$candidate_python" ] && command -v "$candidate_python" >/dev/null 2>&1; then
    PYTHON="$candidate_python"
    break
  fi
done

if [ -z "$PYTHON" ]; then
  fail "python3 was not found."
  printf '%s\n' "   Install it with:  pkg install python" >&2
  exit 127
fi

export PYTHONPATH="$ENGINE_SRC${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1

# --- helpers ----------------------------------------------------------------
doctor() {
  printf '%s\n' "${GOLD} Everbloom Firewall — environment check ${RESET}"
  printf '%s\n' "${DIM} Cookie Runners United · One Run. One Dream. One Secure Kingdom. ${RESET}"
  echo

  printf '%-22s %s\n' "Engine" "$ENGINE_SRC"
  printf '%-22s %s\n' "Python" "$("$PYTHON" -V 2>&1)"

  if command -v gum >/dev/null 2>&1; then
    printf '%-22s %s\n' "Gum (menus)" "$(command -v gum)"
  else
    printf '%-22s %s\n' "Gum (menus)" "${DIM}not installed — menus fall back to plain text${RESET}"
  fi

  if command -v script >/dev/null 2>&1; then
    printf '%-22s %s\n' "script(1)" "$(command -v script)"
  else
    printf '%-22s %s\n' "script(1)" "${DIM}not installed — Gum widgets fall back to plain text${RESET}"
  fi

  printf '%-22s %s\n' "Config dir" "${HOME}/.everbloom/firewall"
  if [ -f "${HOME}/.everbloom/firewall/rules.json" ]; then
    printf '%-22s %s\n' "Rules" "present"
  else
    printf '%-22s %s\n' "Rules" "${DIM}not created yet${RESET}"
  fi

  echo
  if [ "$(id -u)" = "0" ]; then
    warn "Running as root — CRU Guard is designed for a normal Termux user."
  fi
  printf '%s\n' "${DIM} CRU Guard is a user-space service exposure manager. It does not filter"
  printf '%s\n' "${DIM} packets and does not provide system-wide Android firewall protection.${RESET}"
}

# --- argument handling ------------------------------------------------------
case "${1:-}" in
  doctor|check|env)
    doctor
    exit 0
    ;;
  install)
    shift
    exec bash "$SCRIPT_DIR/install.sh" "$@"
    ;;
  uninstall)
    shift
    exec bash "$SCRIPT_DIR/uninstall.sh" "$@"
    ;;
  test|tests)
    shift
    exec bash "$SCRIPT_DIR/tests/run_tests.sh" "$@"
    ;;
  help|-h)
    printf '%s\n' "${GOLD} Everbloom Firewall — CRU Guard${RESET}"
    printf '%s\n' "${DIM} Cookie Runners United · One Run. One Dream. One Secure Kingdom.${RESET}"
    echo
    echo "Usage:"
    echo "  ./run.sh                  open the interactive Everbloom menu"
    echo "  ./run.sh <command> ...    run any cruguard command"
    echo
    echo "Shortcuts:"
    echo "  ./run.sh doctor           check the environment"
    echo "  ./run.sh install          install CRU Guard"
    echo "  ./run.sh uninstall        remove CRU Guard"
    echo "  ./run.sh test             run the test suite"
    echo
    echo "Common commands:"
    echo "  ./run.sh status           show protection status"
    echo "  ./run.sh monitor          probe services for LAN exposure"
    echo "  ./run.sh rules            list active rules"
    echo "  ./run.sh profile list     list security profiles"
    echo "  ./run.sh profile apply cru   apply the CRU profile"
    echo "  ./run.sh audit            show the audit trail"
    echo
    echo "For the full command list:  ./run.sh --help"
    exit 0
    ;;
esac

# No arguments -> the interactive menu.
if [ "$#" -eq 0 ]; then
  exec "$PYTHON" -m everbloom_firewall menu
fi

# Everything else passes straight through to the engine.
exec "$PYTHON" -m everbloom_firewall "$@"

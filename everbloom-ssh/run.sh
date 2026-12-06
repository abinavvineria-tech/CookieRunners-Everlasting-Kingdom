#!/usr/bin/env bash
# Everbloom SSH — White Lily Edition: tools launcher
#
# Usage:
#   ./run.sh                  interactive menu (TUI, profiles, keys, SFTP, ...)
#   ./run.sh <command> ...    pass through to everbloom-ssh, e.g.:
#                               ./run.sh list
#                               ./run.sh connect myserver
#                               ./run.sh exec myserver uname -a
#                               ./run.sh --help
#
# Secrets are never handled by this script: passwords/passphrases are
# always prompted by Everbloom SSH itself (getpass / masked fields)
# and are never stored here.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$SCRIPT_DIR/.venv/bin/everbloom-ssh"
PY="$SCRIPT_DIR/.venv/bin/python"

if [ ! -x "$BIN" ]; then
  echo "🌸 Everbloom SSH is not installed in this project yet (.venv missing)." >&2
  echo "   Run one of these first, from $SCRIPT_DIR :" >&2
  case "${PREFIX:-}" in
    *com.termux*) echo "     bash install_termux.sh" >&2 ;;
    *)            echo "     bash install_linux.sh [--gui]" >&2 ;;
  esac
  exit 1
fi

# Pass-through mode: any arguments go straight to everbloom-ssh.
if [ "$#" -gt 0 ]; then
  exec "$BIN" "$@"
fi

prompt() { # prompt VARNAME  (EOF -> empty)
  local var_name="$1" text="$2" value=""
  read -rp "$text" value || value="${value:-}"
  printf -v "$var_name" '%s' "$value"
}

pause() {
  if [ -t 0 ]; then read -rp "Press Enter to return to the menu..." _ || true; fi
}

add_profile() {
  local name host port user auth key_path default_key
  prompt name "Profile name (e.g. myserver): "
  [ -n "$name" ] || { echo "Cancelled — name is required."; return; }
  prompt host "Hostname or IP (e.g. example.com): "
  [ -n "$host" ] || { echo "Cancelled — host is required."; return; }
  prompt port "Port [22]: "
  port="${port:-22}"
  prompt user "Username: "
  [ -n "$user" ] || { echo "Cancelled — username is required."; return; }
  prompt auth "Auth type [key/password/agent] (default: key): "
  auth="${auth:-key}"
  local args=(add "$name" --host "$host" --port "$port" --user "$user" --auth "$auth")
  if [ "$auth" = "key" ]; then
    default_key="${EVERBLOOM_SSH_HOME:-$HOME/.config/everbloom-ssh}/keys/id_everbloom_ed25519"
    prompt key_path "Private key path [$default_key]: "
    key_path="${key_path:-$default_key}"
    args+=(--key "$key_path")
  fi
  "$BIN" "${args[@]}" || true
}

generate_key() {
  local ktype bits use_pass out_path
  prompt ktype "Key type [ed25519/rsa] (default: ed25519): "
  ktype="${ktype:-ed25519}"
  local args=(keygen --type "$ktype")
  if [ "$ktype" = "rsa" ]; then
    prompt bits "RSA bits [3072]: "
    args+=(--bits "${bits:-3072}")
  fi
  prompt use_pass "Protect with a passphrase? [y/N]: "
  case "$use_pass" in y|Y|yes|YES) args+=(--passphrase) ;; esac
  prompt out_path "Output private key path (Enter for default): "
  [ -n "$out_path" ] && args+=(--out "$out_path")
  "$BIN" "${args[@]}" || true
}

while true; do
  if [ -t 1 ]; then clear 2>/dev/null || true; fi
  cat <<'MENU'
  _   _           _            ____ ____  _   _       ____  ____  _   _
 | \ | | ___ _   | |__   ___  / ___/ ___|| | | |     / ___|/ ___|| | | |
 |  \ / _ \ \ / / _ \ / _ \ \___ \___ \| |_| |     \___ \ \___ \| |_| |
 | |\  |  __/\ V / |_) | (_) | ___) | ___) |  _  |     ___) | ___) |  _  |
 |_| \_|\___| \_/|_.__/ \___/ |____/|____/|_| |_|    |____/|____/|_| |_|

  Everbloom SSH — White Lily 🌸   One Connection. One Kingdom. One United.

   1) Launch White Lily TUI
   2) Add a server profile
   3) List profiles
   4) Trust a host key (verify fingerprint first)
   5) Connect (interactive shell)
   6) Run one remote command
   7) Generate SSH key
   8) SFTP: list a remote directory
   9) Local port forwarding
  10) Connection logs
  11) Config show / path
  12) Run test suite
  13) Desktop GUI (Linux only)
   0) Quit
MENU
  prompt choice "Choose [0-13] (Enter = TUI): "
  case "${choice:-1}" in
    1)
      "$BIN" tui || true
      ;;
    2)
      add_profile
      pause
      ;;
    3)
      "$BIN" list || true
      pause
      ;;
    4)
      prompt pname "Profile name to trust: "
      [ -n "$pname" ] && { "$BIN" trust "$pname" || true; }
      pause
      ;;
    5)
      prompt pname "Profile name to connect: "
      if [ -n "$pname" ]; then
        echo "Interactive shell — type 'exit' to leave."
        "$BIN" connect "$pname" || true
      fi
      pause
      ;;
    6)
      prompt pname "Profile name: "
      if [ -n "$pname" ]; then
        prompt rcmd "Remote command (e.g. uname -a): "
        [ -n "$rcmd" ] && { "$BIN" connect "$pname" --command "$rcmd" || true; }
      fi
      pause
      ;;
    7)
      generate_key
      pause
      ;;
    8)
      prompt pname "Profile name: "
      if [ -n "$pname" ]; then
        prompt rpath "Remote path [.]: "
        "$BIN" sftp "$pname" ls "${rpath:-.}" || true
      fi
      pause
      ;;
    9)
      prompt pname "Profile name: "
      if [ -n "$pname" ]; then
        prompt lport "Local port (e.g. 8080): "
        prompt rhost "Remote host [127.0.0.1]: "
        prompt rport "Remote port (e.g. 80): "
        if [ -n "$lport" ] && [ -n "$rport" ]; then
          echo "Forwarding until Ctrl-C…"
          "$BIN" forward local "$pname" --local-port "$lport" \
                 --remote-host "${rhost:-127.0.0.1}" --remote-port "$rport" || true
        else
          echo "Cancelled — local and remote ports are required."
        fi
      fi
      pause
      ;;
    10)
      "$BIN" logs --limit 20 || true
      pause
      ;;
    11)
      "$BIN" config show || true
      echo
      "$BIN" config path || true
      pause
      ;;
    12)
      echo "Running test suite in $SCRIPT_DIR …"
      (cd "$SCRIPT_DIR" && "$PY" -m pytest tests/ -q) || \
        echo "(pytest not installed — run: .venv/bin/pip install -r requirements-dev.txt)"
      pause
      ;;
    13)
      "$BIN" gui || true
      pause
      ;;
    0)
      echo "🌸 One Kingdom. Every Cookie. One Everlasting Bloom."
      exit 0
      ;;
    *)
      echo "Unknown choice: $choice"
      pause
      ;;
  esac
done

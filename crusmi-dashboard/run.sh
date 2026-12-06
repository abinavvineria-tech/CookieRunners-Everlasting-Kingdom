#!/data/data/com.termux/files/usr/bin/bash
# CRUSMI Training Dashboard launcher (Termux / Linux).
# Usage: ./run.sh [start|stop|status|logs]
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.server.pid"
LOG_FILE="$DIR/.server.log"
PORT="${CRUSMI_PORT:-8891}"
HOST="${CRUSMI_HOST:-127.0.0.1}"

running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

start() {
  if running; then
    echo "Already running (pid $(cat "$PID_FILE"))."
    echo "Dashboard: http://$HOST:$PORT/"
    return 0
  fi
  if python3 - "$HOST" "$PORT" <<'PY' 2>/dev/null
import socket, sys
s = socket.socket()
s.settimeout(1)
try:
    s.connect((sys.argv[1], int(sys.argv[2])))
except OSError:
    sys.exit(1)
finally:
    s.close()
sys.exit(0)
PY
  then
    echo "Port $PORT is already in use by another process." >&2
    echo "Start on a different port: CRUSMI_PORT=9000 ./run.sh start" >&2
    return 1
  fi
  cd "$DIR" || exit 1
  python3 app.py --host "$HOST" --port "$PORT" >"$LOG_FILE" 2>&1 &
  echo $! >"$PID_FILE"
  sleep 1
  if running; then
    echo "CRUSMI Training Dashboard started (pid $(cat "$PID_FILE"))."
    echo "Open: http://$HOST:$PORT/"
  else
    echo "Failed to start. Check $LOG_FILE" >&2
    tail -n 20 "$LOG_FILE" >&2
    rm -f "$PID_FILE"
    return 1
  fi
}

stop() {
  if running; then
    kill "$(cat "$PID_FILE")" 2>/dev/null
    sleep 1
    echo "Stopped."
  else
    echo "Not running."
  fi
  rm -f "$PID_FILE"
}

status() {
  if running; then
    echo "Running (pid $(cat "$PID_FILE")) — http://$HOST:$PORT/"
  else
    echo "Not running."
    return 1
  fi
}

logs() {
  [[ -f "$LOG_FILE" ]] && tail -n 40 "$LOG_FILE" || echo "No log file yet."
}

case "${1:-start}" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) status ;;
  logs) logs ;;
  *) echo "Usage: $0 [start|stop|restart|status|logs]" >&2; exit 1 ;;
esac

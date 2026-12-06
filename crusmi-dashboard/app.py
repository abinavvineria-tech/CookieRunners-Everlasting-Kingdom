"""CRUSMI Training Dashboard — local web server.

Standard library only (http.server + json), so it runs on Termux with no
pip install. Serve the dashboard on 127.0.0.1:8891 by default.

Usage:
    python3 app.py                 # serve on 127.0.0.1:8891
    python3 app.py --port 9000     # custom port
    python3 app.py --host 0.0.0.0  # expose on the LAN (use with care)
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import crusmi_core as core

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "CRUSMIDashboard/1.0"

    # ---------------------------------------------------------------- utils
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _send_error_json(self, message: str, status: int = 400) -> None:
        self._send_json({"ok": False, "error": message}, status)

    def _serve_static(self, relative: str) -> None:
        target = (STATIC_DIR / relative).resolve()
        try:
            target.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_error_json("Forbidden path", 403)
            return
        if not target.is_file():
            self._send_error_json(f"Not found: {relative}", 404)
            return
        content_type = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self._send(200, target.read_bytes(), content_type)

    # ---------------------------------------------------------------- routes
    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        try:
            if path == "/":
                self._serve_static("index.html")
            elif path == "/api/dashboard":
                self._send_json({"ok": True, "dashboard": core.build_dashboard()})
            elif path == "/api/squad":
                self._send_json({"ok": True, "squad": core.load_squad()})
            elif path == "/api/training":
                self._send_json({"ok": True, "training": core.load_training()})
            elif path == "/api/matches":
                self._send_json({"ok": True, "matches": core.load_matches()})
            elif path.startswith("/static/"):
                self._serve_static(path[len("/static/"):])
            elif path == "/api/health":
                self._send_json({"ok": True, "status": "healthy"})
            else:
                self._send_error_json(f"Unknown route: {path}", 404)
        except core.DashboardError as exc:
            self._send_error_json(str(exc), 500)
        except Exception as exc:  # pragma: no cover - defensive
            self._send_error_json(f"Unexpected error: {exc}", 500)

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib naming
        self.do_GET()

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - stdlib signature
        sys.stderr.write("[crusmi-dashboard] %s\n" % (format % args))


def main() -> int:
    parser = argparse.ArgumentParser(description="CRUSMI Training Dashboard server")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8891, help="bind port (default 8891)")
    args = parser.parse_args()

    try:
        core.build_dashboard()
    except core.DashboardError as exc:
        print(f"Data error: {exc}", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print("CRUSMI Training Dashboard")
    print("  Motto: One Run. One Dream. One United.")
    print(f"  Open:  http://{args.host}:{args.port}/")
    print("  Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

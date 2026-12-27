"""Hermes Agent adapter — verified gateway interface only.

Documented interface (verified `hermes --help`, `hermes gateway --help`,
`hermes gateway attach --help`):
  hermes status                        overall component status
  hermes gateway status                gateway status
  hermes gateway attach --json         WebSocket URL + single-use session ticket
                                       (ticket is a credential: never log it)
  hermes --profile everbloom status    per-profile status

Read-only where possible. We never start/stop/restart the gateway or change
bind addresses without explicit approval, and we never run arbitrary shell
commands through Hermes.
"""
import json
import os
import time
from typing import Any, Dict, List

from .base import AdapterError, BaseAdapter


class HermesAdapter(BaseAdapter):
    name = "hermes"
    binary = "/data/data/com.termux/files/usr/bin/hermes"
    profile = "everbloom"
    _home = os.path.expanduser("~")
    _gateway_state_path = f"{_home}/.hermes/gateway_state.json"
    _gateway_socket = f"{_home}/.hermes/gateway.sock"
    _version_cache: Dict[str, Any] = {"value": None, "ts": 0}

    def health(self) -> Dict[str, Any]:
        if not self.available:
            return {"adapter": "hermes", "available": False, "error": "binary not found"}
        # Fast read-only gateway detection: socket file + gateway state file.
        # Avoids the slow `hermes status`/`gateway status` CLI calls (~8-9s each)
        # on every health poll; version is cached separately.
        gateway_ok = self._gateway_ok_fast()
        return {
            "adapter": "hermes",
            "available": True,
            "profile": self.profile,
            "gateway_ok": gateway_ok,
            "version": self._version_cached(),
            "error": None,
        }

    def _gateway_ok_fast(self) -> bool:
        try:
            if not os.path.exists(self._gateway_socket):
                return False
            with open(self._gateway_state_path, "r") as f:
                import json as _json
                state = _json.load(f)
            return str(state.get("gateway_state", "")).lower() == "running"
        except Exception:
            return False

    def _version_cached(self, ttl: int = 300) -> str:
        now = time.time()
        if self._version_cache["value"] and now - self._version_cache["ts"] < ttl:
            return self._version_cache["value"]
        try:
            result = self.run_cli(["--version"], timeout=10)
            version = "unknown"
            if result["ok"] and result["stdout"]:
                version = result["stdout"].strip().splitlines()[0]
        except Exception:
            version = "unknown"
        self._version_cache = {"value": version, "ts": now}
        return version

    def discover_agents(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "Hermes Agent",
                "adapter": "hermes",
                "adapter_ref": f"hermes:{self.profile}",
                "capabilities": ["operations", "agent-management", "gateway", "heartbeat"],
            }
        ]

    def get_status(self, agent_ref: str) -> Dict[str, Any]:
        health = self.health()
        return {
            "adapter": "hermes",
            "adapter_ref": agent_ref,
            "available": health["available"],
            "status": "online" if (health["available"] and health["gateway_ok"]) else "offline",
            "profile": self.profile,
            "gateway_ok": health["gateway_ok"],
        }

    def create_session(self, agent_ref: str) -> Dict[str, Any]:
        # Hermes sessions are established via the gateway WebSocket (attach),
        # which returns a single-use ticket. Return attach info so the client
        # can dial /api/ws itself. The ticket is NOT logged here.
        return self.attach()

    def list_sessions(self, agent_ref: str) -> List[Dict[str, Any]]:
        return []

    def run(self, agent_ref: str, prompt: str) -> Dict[str, Any]:
        # Hermes is chat/gateway-oriented, not a stateless prompt runner.
        # The documented way to interact is via the gateway WebSocket ticket.
        # Return attach info rather than attempting an interactive chat.
        return self.attach()

    # ------------------------------------------------------------------ #
    # Gateway operations
    # ------------------------------------------------------------------ #
    def gateway_status(self) -> Dict[str, Any]:
        result = self.run_cli(["gateway", "status"], timeout=30)
        return self._to_dict(result, "gateway status")

    def attach(self) -> Dict[str, Any]:
        """Mint a single-use gateway attach ticket (WebSocket URL + ticket).

        The ticket is a short-lived credential: include it in the response to
        the caller, but never write it to logs.
        """
        result = self.run_cli(["gateway", "attach", "--json"], timeout=60)
        data = self._parse_json(result["stdout"]) if result["ok"] else None
        return {
            "adapter": "hermes",
            "profile": self.profile,
            "ok": result["ok"],
            "attach": data,
            "returncode": result["returncode"],
            # Intentionally do NOT echo result["stderr"] if it may contain the ticket.
            "error": None if result["ok"] else "gateway attach failed",
        }

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _to_dict(self, result: Dict[str, Any], label: str) -> Dict[str, Any]:
        data = self._parse_json(result["stdout"]) if result["ok"] else None
        return {
            "adapter": "hermes",
            "label": label,
            "ok": result["ok"],
            "data": data,
            "raw": result["stdout"].strip(),
            "returncode": result["returncode"],
            "error": None if result["ok"] else result["stderr"].strip(),
        }

    def _parse_json(self, text: str) -> Any:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}

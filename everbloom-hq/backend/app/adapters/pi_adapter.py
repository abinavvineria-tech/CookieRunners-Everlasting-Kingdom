"""Pi Coding Agent adapter.

Documented interface (verified `pi --help`):
  pi --mode <text|json|rpc> --print <prompt>
  pi --session <path|id> --session-id <id> ...
  pi --print = non-interactive, process prompt and exit

With --mode json, pi emits newline-delimited JSON events on stdout:
  {type:"session"}, {type:"agent_start"}, {type:"message_start"},
  {type:"message_update", assistantMessageEvent:{type:"text_delta","delta":...}},
  {type:"message_end"}

We run `pi --mode json --print [--session <id>] <prompt>` and reassemble the
assistant text from text_delta events. No arbitrary shell execution.
"""
import json
from typing import Any, Dict, List

from .base import AdapterError, BaseAdapter


class PiAdapter(BaseAdapter):
    name = "pi"
    binary = "/data/data/com.termux/files/home/.cache/.bun/bin/pi"

    def health(self) -> Dict[str, Any]:
        if not self.available:
            return {"adapter": "pi", "available": False, "error": "binary not found"}
        result = self.run_cli(["--version"], timeout=30)
        version = "unknown"
        if result["ok"]:
            version = result["stdout"].strip().splitlines()[0] if result["stdout"] else "unknown"
        return {"adapter": "pi", "available": True, "version": version}

    def discover_agents(self) -> List[Dict[str, Any]]:
        # Pi is a single coding agent; expose one logical registration.
        return [
            {
                "name": "Pi Coding Agent",
                "adapter": "pi",
                "adapter_ref": "pi:coding-agent",
                "capabilities": ["development", "architecture", "code-review", "rpc"],
            }
        ]

    def get_status(self, agent_ref: str) -> Dict[str, Any]:
        health = self.health()
        return {
            "adapter": "pi",
            "adapter_ref": agent_ref,
            "available": health["available"],
            "status": "online" if health["available"] else "offline",
            "version": health.get("version"),
        }

    def create_session(self, agent_ref: str) -> Dict[str, Any]:
        # Pi sessions are created implicitly on first --print with --session-id.
        result = self.run_cli(
            ["--mode", "json", "--print", "--no-session", "--session-id", "everbloom-pi", "initialize session"],
            timeout=60,
        )
        return self._normalize_run(result, agent_ref)

    def list_sessions(self, agent_ref: str) -> List[Dict[str, Any]]:
        # No documented list command; return empty (session tracking is backend-side).
        return []

    def run(self, agent_ref: str, prompt: str) -> Dict[str, Any]:
        result = self.run_cli(
            ["--mode", "json", "--print", "--no-session", "--session-id", "everbloom-pi", prompt],
            timeout=90,
        )
        return self._normalize_run(result, agent_ref, prompt=prompt)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _normalize_run(self, result: Dict[str, Any], agent_ref: str, prompt: str = "") -> Dict[str, Any]:
        output = ""
        events = []
        if result["ok"] and result["stdout"]:
            for line in result["stdout"].splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    events.append({"raw": line})
                    continue
                events.append(event)
                if (
                    event.get("type") == "message_update"
                    and isinstance(event.get("assistantMessageEvent"), dict)
                    and event["assistantMessageEvent"].get("type") == "text_delta"
                ):
                    output += event["assistantMessageEvent"].get("delta", "")
        return {
            "adapter": "pi",
            "adapter_ref": agent_ref,
            "ok": result["ok"],
            "output": output.strip(),
            "events": events,
            "returncode": result["returncode"],
            "error": result["stderr"].strip() if not result["ok"] and result["stderr"] else None,
            "prompt": prompt,
        }

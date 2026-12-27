"""Oh My Pi adapter.

Documented interface (verified `omp --help`):
  omp --mode <text|json|rpc|acp|rpc-ui> -p/--print <messages>
  omp --session <id> | --session-id <id> | --continue | --resume
  omp --no-session = ephemeral (don't save session)

With --mode json, omp emits the same newline-delimited JSON event stream as pi.
We run `omp --mode json --print --no-session <prompt>` and reassemble assistant
text from text_delta events. No arbitrary shell execution.
"""
import json
from typing import Any, Dict, List

from .base import AdapterError, BaseAdapter


class OMPAdapter(BaseAdapter):
    name = "omp"
    binary = "/data/data/com.termux/files/usr/bin/omp"

    def health(self) -> Dict[str, Any]:
        if not self.available:
            return {"adapter": "omp", "available": False, "error": "binary not found"}
        result = self.run_cli(["--version"], timeout=30)
        version = "unknown"
        if result["ok"]:
            version = result["stdout"].strip().splitlines()[0] if result["stdout"] else "unknown"
        return {"adapter": "omp", "available": True, "version": version}

    def discover_agents(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "Oh My Pi",
                "adapter": "omp",
                "adapter_ref": "omp:workflow-agent",
                "capabilities": ["coding-workflows", "sessions", "rpc"],
            }
        ]

    def get_status(self, agent_ref: str) -> Dict[str, Any]:
        health = self.health()
        return {
            "adapter": "omp",
            "adapter_ref": agent_ref,
            "available": health["available"],
            "status": "online" if health["available"] else "offline",
            "version": health.get("version"),
        }

    def create_session(self, agent_ref: str) -> Dict[str, Any]:
        result = self.run_cli(
            ["--mode", "json", "--print", "--no-session", "initialize session"],
            timeout=60,
        )
        return self._normalize_run(result, agent_ref)

    def list_sessions(self, agent_ref: str) -> List[Dict[str, Any]]:
        return []

    def run(self, agent_ref: str, prompt: str) -> Dict[str, Any]:
        result = self.run_cli(
            ["--mode", "json", "--print", "--no-session", prompt],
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
            "adapter": "omp",
            "adapter_ref": agent_ref,
            "ok": result["ok"],
            "output": output.strip(),
            "events": events,
            "returncode": result["returncode"],
            "error": result["stderr"].strip() if not result["ok"] and result["stderr"] else None,
            "prompt": prompt,
        }

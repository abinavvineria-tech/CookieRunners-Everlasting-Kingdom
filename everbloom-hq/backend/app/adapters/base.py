"""Base adapter: common interface and subprocess helper.

Adapters must NOT run arbitrary shell commands. run_cli() executes a fixed
binary with an explicitly built argument list (no shell interpolation of
user-controlled text into the command line).
"""
import json
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

_HEALTH_CACHE: Dict[str, tuple] = {}  # adapter_name -> (ts, result)



class AdapterError(Exception):
    pass


class BaseAdapter(ABC):
    name: str = "base"
    binary: Optional[str] = None

    def __init__(self):
        self._binary = self._resolve_binary()

    def _resolve_binary(self) -> Optional[str]:
        if self.binary and shutil.which(self.binary):
            return self.binary
        # Fallback to PATH lookup by bare name.
        bare = self.binary.split("/")[-1] if self.binary else self.name
        path = shutil.which(bare)
        return path

    @property
    def available(self) -> bool:
        return self._binary is not None

    def health_cached(self, ttl: int = 60) -> Dict[str, Any]:
        """Return health, cached for ttl seconds to avoid repeated slow CLI calls."""
        now = time.time()
        entry = _HEALTH_CACHE.get(self.name)
        if entry and now - entry[0] < ttl:
            return entry[1]
        result = self.health()
        _HEALTH_CACHE[self.name] = (now, result)
        return result

    # ------------------------------------------------------------------ #
    # Subprocess helper (fixed command list only)
    # ------------------------------------------------------------------ #
    def run_cli(self, args: List[str], timeout: int = 60) -> Dict[str, Any]:
        if self._binary is None:
            raise AdapterError(f"{self.name} binary not found")
        cmd = [self._binary] + args
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError:
            raise AdapterError(f"{self.name} binary not found: {self._binary}")
        except subprocess.TimeoutExpired:
            raise AdapterError(f"{self.name} command timed out ({timeout}s)")
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "ok": proc.returncode == 0,
        }

    # ------------------------------------------------------------------ #
    # Interface to implement
    # ------------------------------------------------------------------ #
    @abstractmethod
    def health(self) -> Dict[str, Any]:
        ...

    @abstractmethod
    def discover_agents(self) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def get_status(self, agent_ref: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def create_session(self, agent_ref: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def list_sessions(self, agent_ref: str) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def run(self, agent_ref: str, prompt: str) -> Dict[str, Any]:
        ...

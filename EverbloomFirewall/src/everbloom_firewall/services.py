"""Service catalog and configuration adapters for CRU Guard.

CRU Guard is a *user-space* firewall: without root it cannot filter packets.
What it can do — and what it actually does — is control how managed services
bind to the network, then verify the result.

Each adapter knows how to:
  * detect whether its service is present and running,
  * read the service's current bind scope,
  * rewrite the bind scope (localhost <-> lan/any) safely, and
  * report whether a restart is required for the change to take effect.

Adapters never stop or restart a service on their own.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Binding scopes, ordered from most restrictive to least.
SCOPE_ORDER = ("localhost", "lan", "any")
BIND_LOCALHOST = "127.0.0.1"
BIND_ANY = "0.0.0.0"


def scope_rank(scope: str) -> int:
    try:
        return SCOPE_ORDER.index(scope)
    except ValueError:
        return 0


@dataclass
class ServiceStatus:
    """Observed state of a managed service."""

    name: str
    installed: bool = False
    running: bool = False
    config_path: str = ""
    current_scope: str = "unknown"
    ports: list[int] = field(default_factory=list)
    restart_required: bool = False
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "installed": self.installed,
            "running": self.running,
            "config_path": self.config_path,
            "current_scope": self.current_scope,
            "ports": self.ports,
            "restart_required": self.restart_required,
            "details": self.details,
        }


class ServiceAdapter:
    """Base adapter. Subclasses implement the service-specific behaviour.

    This is deliberately *not* a dataclass: subclasses declare their
    identity as class attributes (``name``, ``label``, ``default_ports``).
    A dataclass base would generate an ``__init__`` that overwrites those
    subclass attributes with the base defaults.
    """

    name: str = ""
    label: str = ""
    default_ports: list[int] = []
    protocol: str = "tcp"

    # -- detection ----------------------------------------------------------
    def detect(self) -> ServiceStatus:  # pragma: no cover - overridden
        return ServiceStatus(name=self.name)

    # -- scope control ------------------------------------------------------
    def current_scope(self) -> str:  # pragma: no cover - overridden
        return "unknown"

    def apply_scope(self, scope: str, dry_run: bool = False) -> tuple[bool, str]:
        """Apply a bind scope. Returns ``(changed, message)``."""
        raise NotImplementedError

    # -- helpers ------------------------------------------------------------
    def _process_running(self, needle: str) -> bool:
        try:
            result = subprocess.run(
                ["ps", "-A", "-o", "args"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        for line in result.stdout.splitlines():
            if needle in line and "ps -A" not in line:
                return True
        return False

    def _port_open(self, port: int, host: str = "127.0.0.1", timeout: float = 0.35) -> bool:
        import socket

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            return sock.connect_ex((host, port)) == 0
        except OSError:
            return False
        finally:
            sock.close()


# ---------------------------------------------------------------------------
# Gitea
# ---------------------------------------------------------------------------
class GiteaAdapter(ServiceAdapter):
    """Gitea web server + built-in SSH server.

    The bind scope is controlled through ``HTTP_ADDR`` in the ``[server]``
    section of Gitea's ``app.ini``. Gitea must be restarted by the operator
    for the change to take effect — CRU Guard never restarts it silently.
    """

    name = "gitea"
    label = "Gitea server"
    default_ports = [3000, 2222]
    protocol = "tcp"

    def _config_candidates(self) -> list[Path]:
        home = Path.home()
        return [
            home / ".config" / "gitea" / "app.ini",
            home / ".everbloom-gitea" / "config" / "app.ini",
        ]

    def _config_path(self) -> Path | None:
        for candidate in self._config_candidates():
            if candidate.is_file():
                return candidate
        return None

    def detect(self) -> ServiceStatus:
        status = ServiceStatus(name=self.name)
        config = self._config_path()
        if config:
            status.installed = True
            status.config_path = str(config)
        status.running = self._process_running("gitea")
        status.current_scope = self.current_scope()
        status.ports = [p for p in self.default_ports if self._port_open(p)]
        if status.running and status.current_scope == "unknown":
            status.details = "Gitea is running but its bind address could not be read"
        return status

    def current_scope(self) -> str:
        config = self._config_path()
        if not config:
            return "unknown"
        try:
            text = config.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return "unknown"
        section = ""
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped[1:-1].strip().lower()
                continue
            if section == "server" and "=" in stripped and not stripped.startswith("#"):
                key, _, value = stripped.partition("=")
                if key.strip().lower() == "http_addr":
                    addr = value.strip()
                    if addr in ("127.0.0.1", "localhost"):
                        return "localhost"
                    if addr in ("0.0.0.0", "::", "*"):
                        return "any"
                    if addr:
                        return "lan"
        return "unknown"

    def apply_scope(self, scope: str, dry_run: bool = False) -> tuple[bool, str]:
        if scope not in SCOPE_ORDER:
            raise ValueError(f"invalid scope {scope!r}")
        config = self._config_path()
        if not config:
            return False, "Gitea configuration file was not found"
        desired = BIND_LOCALHOST if scope == "localhost" else BIND_ANY
        try:
            text = config.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return False, f"cannot read {config}: {exc}"

        lines = text.splitlines()
        section = ""
        changed = False
        replaced = False
        for index, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped[1:-1].strip().lower()
                continue
            if section == "server" and "=" in stripped and not stripped.startswith("#"):
                key, _, value = stripped.partition("=")
                if key.strip().lower() == "http_addr":
                    if value.strip() != desired:
                        lines[index] = f"{key.strip()} = {desired}"
                        changed = True
                    replaced = True
                    break
        if not replaced:
            # Insert into the [server] section, creating it when absent.
            if "[server]" not in [ln.strip().lower() for ln in lines]:
                lines.append("")
                lines.append("[server]")
            insert_at = len(lines)
            for index, line in enumerate(lines):
                if line.strip().lower() == "[server]":
                    insert_at = index + 1
                    break
            lines.insert(insert_at, f"HTTP_ADDR = {desired}")
            changed = True

        if not changed:
            return False, f"Gitea already binds to {desired} — no change needed"
        if dry_run:
            return True, f"would set Gitea HTTP_ADDR = {desired} in {config}"
        try:
            tmp = config.with_suffix(".ini.cruguard-tmp")
            tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            shutil.copymode(config, tmp)
            os.replace(tmp, config)
        except OSError as exc:
            return False, f"cannot update {config}: {exc}"
        return True, f"Gitea HTTP_ADDR set to {desired} — restart Gitea to apply"


# ---------------------------------------------------------------------------
# OpenSSH server (Termux)
# ---------------------------------------------------------------------------
class SshdAdapter(ServiceAdapter):
    """Termux OpenSSH server.

    Scope is controlled with ``ListenAddress`` in ``sshd_config``. The
    configuration is validated with ``sshd -t`` before it is written, and the
    running server is never stopped by CRU Guard.
    """

    name = "sshd"
    label = "Termux SSH server"
    default_ports = [8022]
    protocol = "tcp"

    def _config_path(self) -> Path | None:
        prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
        candidate = Path(prefix) / "etc" / "ssh" / "sshd_config"
        return candidate if candidate.is_file() else None

    def detect(self) -> ServiceStatus:
        status = ServiceStatus(name=self.name)
        config = self._config_path()
        if config:
            status.installed = True
            status.config_path = str(config)
        status.running = self._process_running("sshd")
        status.current_scope = self.current_scope()
        status.ports = [p for p in self.default_ports if self._port_open(p)]
        return status

    def current_scope(self) -> str:
        config = self._config_path()
        if not config:
            return "unknown"
        try:
            text = config.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return "unknown"
        addresses = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or "=" in stripped:
                continue
            match = re.match(r"^ListenAddress\s+(\S+)", stripped, re.IGNORECASE)
            if match:
                addresses.append(match.group(1))
        if not addresses:
            return "any"
        if all(addr in ("127.0.0.1", "localhost") for addr in addresses):
            return "localhost"
        if all(addr in ("0.0.0.0", "::", "*") for addr in addresses):
            return "any"
        return "lan"

    def apply_scope(self, scope: str, dry_run: bool = False) -> tuple[bool, str]:
        if scope not in SCOPE_ORDER:
            raise ValueError(f"invalid scope {scope!r}")
        config = self._config_path()
        if not config:
            return False, "sshd_config was not found"
        desired = BIND_LOCALHOST if scope == "localhost" else BIND_ANY
        try:
            text = config.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return False, f"cannot read {config}: {exc}"

        lines = text.splitlines()
        new_lines: list[str] = []
        replaced = False
        changed = False
        for line in lines:
            stripped = line.strip()
            if not stripped.startswith("#") and re.match(r"^ListenAddress\s+\S+", stripped, re.IGNORECASE):
                if not replaced:
                    new_lines.append(f"ListenAddress {desired}")
                    replaced = True
                    changed = changed or stripped.split()[1] != desired
                else:
                    # Drop extra ListenAddress directives — they only widen exposure.
                    changed = True
                continue
            new_lines.append(line)
        if not replaced:
            new_lines.append(f"ListenAddress {desired}")
            changed = True

        candidate = "\n".join(new_lines) + "\n"
        if not changed:
            return False, f"sshd already binds to {desired} — no change needed"
        if dry_run:
            return True, f"would set sshd ListenAddress = {desired} in {config}"

        tmp = config.with_suffix(".config.cruguard-tmp")
        try:
            tmp.write_text(candidate, encoding="utf-8")
            shutil.copymode(config, tmp)
        except OSError as exc:
            return False, f"cannot stage {config}: {exc}"
        # Validate the staged configuration before it replaces the live one.
        sshd = shutil.which("sshd")
        if sshd:
            check = subprocess.run(
                [sshd, "-t", "-f", str(tmp)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if check.returncode != 0:
                tmp.unlink(missing_ok=True)
                detail = (check.stderr or check.stdout).strip().splitlines()
                reason = detail[0] if detail else "configuration rejected by sshd -t"
                return False, f"refusing to write an invalid sshd_config: {reason}"
        try:
            os.replace(tmp, config)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            return False, f"cannot update {config}: {exc}"
        return True, f"sshd ListenAddress set to {desired} — restart sshd to apply"


# ---------------------------------------------------------------------------
# Local development servers
# ---------------------------------------------------------------------------
class DevServerAdapter(ServiceAdapter):
    """Local development servers (Flask, Django, Vite, Node, …).

    CRU Guard cannot dictate how an arbitrary application binds. Instead it
    manages *launch policies*: wrapper scripts that start the service bound to
    the loopback interface, and it verifies exposure with an active probe.
    """

    name = "devserver"
    label = "Local development server"
    default_ports = [3000, 5000, 5173, 8000, 8080]
    protocol = "tcp"

    def detect(self) -> ServiceStatus:
        status = ServiceStatus(name=self.name)
        status.installed = True
        status.config_path = str(self.paths_wrapper_dir()) if hasattr(self, "paths_wrapper_dir") else ""
        open_ports = [p for p in self.default_ports if self._port_open(p)]
        status.ports = open_ports
        status.running = bool(open_ports)
        if open_ports:
            status.current_scope = "unknown"
            status.details = "development ports detected by active probe"
        return status

    def paths_wrapper_dir(self) -> Path:
        return Path.home() / ".everbloom" / "firewall" / "wrappers"

    def current_scope(self) -> str:
        return "unknown"

    def apply_scope(self, scope: str, dry_run: bool = False) -> tuple[bool, str]:
        # Dev servers are controlled through launch wrappers, not config edits.
        return False, (
            "development servers are controlled with 'cruguard profile apply dev-local' "
            "or by launching them through the generated wrapper"
        )


def build_catalog() -> dict[str, ServiceAdapter]:
    """Return the catalog of adapters keyed by service name."""
    adapters: list[ServiceAdapter] = [GiteaAdapter(), SshdAdapter(), DevServerAdapter()]
    return {adapter.name: adapter for adapter in adapters}

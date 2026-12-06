"""Exposure monitoring for CRU Guard.

Detection strategy
------------------
Android on this device mounts ``/proc`` with ``hidepid=invisible``, so
``/proc/net/tcp`` is unreadable, netlink ``ss`` is denied, and ``lsof`` /
``netstat`` cannot enumerate sockets. CRU Guard therefore discovers exposure
with **active TCP probes** against the loopback and LAN addresses, which
works without any privileged access.

A probe answers a precise question: "can this address reach this port right
now?" That is exactly the question an operator cares about, and it reflects
the real runtime state rather than a stale configuration file.
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import Any, Iterable

from .services import ServiceAdapter

DEFAULT_PROBE_TIMEOUT = 0.4


@dataclass
class ProbeResult:
    """Outcome of a single active probe."""

    host: str
    port: int
    protocol: str = "tcp"
    open: bool = False
    error: str = ""
    elapsed_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "port": self.port,
            "protocol": self.protocol,
            "open": self.open,
            "error": self.error,
            "elapsed_ms": self.elapsed_ms,
        }


@dataclass
class ExposureReport:
    """Aggregated exposure findings for the monitored services."""

    generated_at: str = ""
    findings: list[dict[str, Any]] = field(default_factory=list)
    interfaces: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def exposed_count(self) -> int:
        return sum(1 for finding in self.findings if finding.get("exposed"))

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "interfaces": self.interfaces,
            "notes": self.notes,
            "exposed_count": self.exposed_count,
            "findings": self.findings,
        }


def local_interfaces() -> list[str]:
    """Return non-loopback IPv4 addresses of this device.

    ``ifconfig`` is used because netlink is not readable in the Termux
    sandbox. A UDP "connect" is used as a fallback; it sends no packets.
    """
    addresses: list[str] = []
    try:
        import subprocess

        result = subprocess.run(
            ["ifconfig"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith("inet "):
                candidate = stripped.split()[1]
                if candidate and not candidate.startswith("127.") and candidate not in addresses:
                    addresses.append(candidate)
    except (OSError, ImportError, Exception):  # noqa: BLE001 - best effort discovery
        pass

    if not addresses:
        try:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            probe.settimeout(0.2)
            probe.connect(("8.8.8.8", 80))
            candidate = probe.getsockname()[0]
            probe.close()
            if candidate and not candidate.startswith("127."):
                addresses.append(candidate)
        except OSError:
            pass
    return addresses


def probe_port(host: str, port: int, timeout: float = DEFAULT_PROBE_TIMEOUT, protocol: str = "tcp") -> ProbeResult:
    """Actively probe a TCP port."""
    started = time.monotonic()
    if protocol == "udp":
        # A UDP probe cannot confirm a listener; report it as inconclusive.
        return ProbeResult(host=host, port=port, protocol=protocol, open=False, error="udp probes are inconclusive")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        code = sock.connect_ex((host, port))
        elapsed = int((time.monotonic() - started) * 1000)
        if code == 0:
            return ProbeResult(host=host, port=port, protocol=protocol, open=True, elapsed_ms=elapsed)
        return ProbeResult(host=host, port=port, protocol=protocol, open=False, error=f"errno {code}", elapsed_ms=elapsed)
    except OSError as exc:
        elapsed = int((time.monotonic() - started) * 1000)
        return ProbeResult(host=host, port=port, protocol=protocol, open=False, error=exc.__class__.__name__, elapsed_ms=elapsed)
    finally:
        sock.close()


class Monitor:
    """Probes managed services and reports where they are reachable."""

    def __init__(self, catalog: dict[str, ServiceAdapter], timeout: float = DEFAULT_PROBE_TIMEOUT):
        self.catalog = catalog
        self.timeout = timeout

    def scan_service(self, service: str, ports: Iterable[int] | None = None) -> dict[str, Any]:
        """Probe one service on loopback and on every LAN interface."""
        adapter = self.catalog[service]
        target_ports = list(ports) if ports is not None else list(adapter.default_ports)
        interfaces = local_interfaces()
        probes: list[dict[str, Any]] = []
        lan_open: list[int] = []
        loopback_open: list[int] = []

        for port in target_ports:
            loop = probe_port("127.0.0.1", port, self.timeout, adapter.protocol)
            probes.append(loop.to_dict())
            if loop.open:
                loopback_open.append(port)
            for interface in interfaces:
                result = probe_port(interface, port, self.timeout, adapter.protocol)
                probes.append(result.to_dict())
                if result.open:
                    lan_open.append(port)

        exposed = bool(lan_open)
        return {
            "service": service,
            "label": adapter.label,
            "ports": target_ports,
            "loopback_open": sorted(set(loopback_open)),
            "lan_open": sorted(set(lan_open)),
            "exposed": exposed,
            "probes": probes,
        }

    def scan(self, services: Iterable[str] | None = None) -> ExposureReport:
        """Scan the given services (or every service in the catalog)."""
        from datetime import datetime

        report = ExposureReport(generated_at=datetime.now().astimezone().isoformat(timespec="seconds"))
        report.interfaces = local_interfaces()
        targets = list(services) if services is not None else sorted(self.catalog)
        for service in targets:
            if service not in self.catalog:
                continue
            report.findings.append(self.scan_service(service))
        report.notes.append(
            "Exposure is measured with active TCP probes; /proc/net/tcp is not readable on this device."
        )
        return report

    def watch(self, services: Iterable[str] | None = None, interval: float = 5.0, iterations: int | None = None) -> Iterable[ExposureReport]:
        """Yield reports continuously until ``iterations`` is exhausted."""
        count = 0
        while iterations is None or count < iterations:
            yield self.scan(services)
            count += 1
            if iterations is None or count < iterations:
                time.sleep(max(0.1, interval))

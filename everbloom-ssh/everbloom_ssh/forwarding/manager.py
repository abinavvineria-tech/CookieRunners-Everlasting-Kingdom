"""Local and remote SSH port forwarding.

Local forwarding (``-L`` semantics): listen locally, tunnel every
accepted connection through the SSH transport to the remote target.

Remote forwarding (``-R`` semantics): ask the server to listen; every
connection the server accepts is tunnelled back to a local target.

Both pump bytes in dedicated threads and shut down cleanly:
stopping a session closes its listener/channels and (for remote
forwarding) cancels the server-side forward.
"""

from __future__ import annotations

import select
import socket
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from everbloom_ssh.core.errors import ForwardingError, ValidationError

if TYPE_CHECKING:
    from everbloom_ssh.connections.manager import SSHConnection


def _validate_port(name: str, port: int) -> int:
    try:
        value = int(port)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{name} must be an integer, got {port!r}") from exc
    if not (0 <= value <= 65535):
        raise ValidationError(f"{name} must be between 0 and 65535, got {value}")
    return value


def _pump(source, destination, stop_event: threading.Event, channel_sink: set) -> None:
    """Copy bytes source -> destination until EOF or stop_event."""
    try:
        while not stop_event.is_set():
            try:
                readable, _, _ = select.select([source], [], [], 0.25)
            except (OSError, ValueError):
                break
            if source not in readable:
                # Channels become unreadable when closed by the peer.
                try:
                    if hasattr(source, "closed") and source.closed:  # paramiko channel
                        break
                except Exception:
                    break
                continue
            try:
                data = source.recv(16384)
            except (OSError, EOFError):
                break
            if not data:
                break
            try:
                destination.sendall(data)
            except (OSError, EOFError, AttributeError):
                break
    finally:
        for endpoint in (source, destination):
            try:
                endpoint.shutdown(socket.SHUT_RDWR)
            except Exception:
                try:
                    endpoint.close()
                except Exception:
                    pass
        channel_sink.discard(source)
        channel_sink.discard(destination)


@dataclass
class ForwardSession:
    id: str
    kind: str  # "local" | "remote"
    profile_name: str
    bind_host: str
    bind_port: int  # requested (local) or requested remote port
    remote_host: str = ""
    remote_port: int = 0
    local_host: str = ""   # remote-forwarding target
    local_port: int = 0    # remote-forwarding target
    assigned_port: int | None = None  # server-assigned (remote, port=0)
    started_at: float = field(default_factory=time.time)
    active: bool = False
    _listener: socket.socket | None = field(default=None, repr=False)
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)
    _channels: set = field(default_factory=set, repr=False)

    @property
    def display_port(self) -> int:
        return self.assigned_port if self.assigned_port is not None else self.bind_port

    def describe(self) -> str:
        if self.kind == "local":
            return (f"local  {self.bind_host}:{self.bind_port} "
                    f"-> {self.remote_host}:{self.remote_port} via {self.profile_name}")
        return (f"remote {self.remote_host}:{self.display_port} "
                f"-> {self.local_host}:{self.local_port} via {self.profile_name}")


class ForwardingManager:
    """Owns every forwarding session for one SSH connection."""

    def __init__(self, connection: "SSHConnection") -> None:
        self._connection = connection
        self._sessions: dict[str, ForwardSession] = {}
        self._lock = threading.Lock()

    # -- registry -------------------------------------------------------------
    def list_sessions(self) -> list[ForwardSession]:
        with self._lock:
            return [s for s in self._sessions.values() if s.active]

    def get(self, session_id: str) -> ForwardSession:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise ForwardingError(f"No forwarding session {session_id!r}") from exc

    # -- local forwarding ---------------------------------------------------------
    def start_local(self, bind_host: str = "127.0.0.1", bind_port: int = 0,
                    remote_host: str = "127.0.0.1", remote_port: int = 22) -> ForwardSession:
        bind_port = _validate_port("local port", bind_port)
        remote_port = _validate_port("remote port", remote_port)
        if remote_port == 0:
            raise ValidationError("remote port must not be 0 for local forwarding")
        transport = self._connection.transport

        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind((bind_host, bind_port))
            listener.listen(16)
        except OSError as exc:
            listener.close()
            raise ForwardingError(f"Cannot bind {bind_host}:{bind_port}: {exc}") from exc
        actual_port = listener.getsockname()[1]

        session = ForwardSession(
            id=uuid.uuid4().hex[:8],
            kind="local",
            profile_name=self._connection.profile.name,
            bind_host=bind_host,
            bind_port=actual_port,
            remote_host=remote_host,
            remote_port=remote_port,
            active=True,
            _listener=listener,
        )
        with self._lock:
            self._sessions[session.id] = session

        def accept_loop() -> None:
            listener.settimeout(0.5)
            while not session._stop.is_set():
                try:
                    client_sock, origin = listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                try:
                    channel = transport.open_channel(
                        "direct-tcpip",
                        (remote_host, remote_port),
                        origin,
                    )
                except Exception:
                    client_sock.close()
                    continue
                session._channels.add(channel)
                session._channels.add(client_sock)
                t1 = threading.Thread(target=_pump, args=(client_sock, channel, session._stop, session._channels), daemon=True)
                t2 = threading.Thread(target=_pump, args=(channel, client_sock, session._stop, session._channels), daemon=True)
                t1.start()
                t2.start()

        threading.Thread(target=accept_loop, daemon=True, name=f"everbloom-fwd-{session.id}").start()
        return session

    # -- remote forwarding ----------------------------------------------------------
    def start_remote(self, remote_host: str = "127.0.0.1", remote_port: int = 0,
                     local_host: str = "127.0.0.1", local_port: int = 22) -> ForwardSession:
        remote_port = _validate_port("remote port", remote_port)
        local_port = _validate_port("local port", local_port)
        if local_port == 0:
            raise ValidationError("local port must not be 0 for remote forwarding")
        transport = self._connection.transport

        session = ForwardSession(
            id=uuid.uuid4().hex[:8],
            kind="remote",
            profile_name=self._connection.profile.name,
            bind_host=remote_host,
            bind_port=remote_port,
            remote_host=remote_host,
            remote_port=remote_port,
            local_host=local_host,
            local_port=local_port,
            active=True,
        )

        def handler(channel, *args) -> None:  # paramiko passes (channel, origin[, addr])
            try:
                target = socket.create_connection((local_host, local_port), timeout=10)
            except OSError:
                try:
                    channel.close()
                except Exception:
                    pass
                return
            session._channels.add(channel)
            session._channels.add(target)
            threading.Thread(target=_pump, args=(channel, target, session._stop, session._channels), daemon=True).start()
            threading.Thread(target=_pump, args=(target, channel, session._stop, session._channels), daemon=True).start()

        try:
            assigned = transport.request_port_forward(remote_host, remote_port, handler)
        except Exception as exc:
            raise ForwardingError(
                f"Server refused remote forwarding {remote_host}:{remote_port}: {exc}"
            ) from exc
        session.assigned_port = int(assigned) if assigned else remote_port
        with self._lock:
            self._sessions[session.id] = session
        return session

    # -- lifecycle ---------------------------------------------------------------------
    def stop(self, session_id: str) -> ForwardSession:
        session = self.get(session_id)
        session._stop.set()
        session.active = False
        if session._listener is not None:
            try:
                session._listener.close()
            except OSError:
                pass
            session._listener = None
        if session.kind == "remote":
            try:
                self._connection.transport.cancel_port_forward(
                    session.remote_host, session.display_port
                )
            except Exception:
                pass
        for endpoint in list(session._channels):
            try:
                endpoint.close()
            except Exception:
                pass
        session._channels.clear()
        return session

    def stop_all(self) -> None:
        for session in list(self._sessions.values()):
            if session.active:
                self.stop(session.id)

    def wait(self, timeout: float | None = None) -> None:
        """Block while any session is active (used by the foreground CLI)."""
        deadline = None if timeout is None else time.time() + timeout
        while True:
            if not self.list_sessions():
                return
            if deadline is not None and time.time() >= deadline:
                return
            time.sleep(0.2)

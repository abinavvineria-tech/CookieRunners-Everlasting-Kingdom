"""Integration test: real SSH exec + SFTP + local forwarding against a
local Paramiko demo SSH server on 127.0.0.1 (no external network, no
system sshd required). This exercises the exact client code paths
with strict host-key verification: unknown keys are refused, only an
explicitly trusted key connects.
"""
from __future__ import annotations

import errno
import io
import os
import socket
import threading
import time

import paramiko
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from paramiko.sftp_attr import SFTPAttributes
from paramiko.sftp_handle import SFTPHandle

from everbloom_ssh.connections.manager import SSHConnection
from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.core.errors import ChangedHostKeyError, UnknownHostKeyError
from everbloom_ssh.forwarding.manager import ForwardingManager
from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.security import hostkey as hostkey_mod

PASSWORD = "test-password-local-only"


def make_host_key():
    pem = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.OpenSSH,
        serialization.NoEncryption(),
    )
    return paramiko.Ed25519Key.from_private_key(io.StringIO(pem.decode()))


class DemoServerInterface(paramiko.ServerInterface):
    def __init__(self, password: str) -> None:
        self._password = password
        self._destinations: dict[int, tuple] = {}

    def check_auth_password(self, username, password):
        return paramiko.AUTH_SUCCESSFUL if password == self._password else paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "password"

    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_direct_tcpip_request(self, chanid, origin, destination):
        # Record where this tunnel must go; the accept loop relays it
        # (what OpenSSH does internally for direct-tcpip channels).
        self._destinations[chanid] = destination
        return paramiko.OPEN_SUCCEEDED

    def check_channel_pty_request(self, channel, term, width, height, pixwidth, pixheight, modes):
        return True

    def check_channel_shell_request(self, channel, term_type=None):
        # handled by exec-path tests; accept shells quietly
        threading.Thread(target=self._close_channel, args=(channel,), daemon=True).start()
        return True

    def _close_channel(self, channel):
        try:
            channel.sendall(b"demo-shell\n")
            channel.shutdown_write()
            channel.close()
        except Exception:
            pass

    def check_channel_exec_request(self, channel, command):
        threading.Thread(target=self._run_exec, args=(channel, command.decode()), daemon=True).start()
        return True

    def _run_exec(self, channel, cmd: str):
        status = 0
        if cmd.startswith("echo "):
            channel.sendall((cmd[5:] + "\n").encode())
        elif cmd == "exit 7":
            status = 7
        else:
            channel.sendall(b"ok\n")
        try:
            channel.send_exit_status(status)
            time.sleep(0.1)  # let the client process the exec success before EOF
            channel.shutdown_write()
            channel.close()
        except Exception:
            pass

    # NOTE: check_channel_subsystem_request is intentionally NOT overridden:
    # Paramiko's default implementation constructs + starts the handler
    # registered via Transport.set_subsystem_handler("sftp", ...).


class DemoSFTPHandle(SFTPHandle):
    """SFTPHandle backed by a real binary file object."""

    def __init__(self, fileobj, flags=0):
        super().__init__(flags)
        self.readfile = fileobj
        self.writefile = fileobj
        self._fh = fileobj

    def stat(self):
        return SFTPAttributes.from_stat(os.fstat(self._fh.fileno()))

    def close(self):
        try:
            self._fh.flush()
        except Exception:
            pass
        try:
            self._fh.close()
        except Exception:
            pass


class DemoSFTPInterface(paramiko.SFTPServerInterface):
    """Filesystem-backed SFTP interface for the local demo server."""

    def open(self, path, flags, attr):
        # Paramiko's SFTPServer converts SFTP pflags to OS flags before
        # calling this interface (e.g. O_WRONLY|O_CREAT|O_TRUNC = 0x241).
        is_write = bool(flags & (os.O_WRONLY | os.O_RDWR))
        if flags & os.O_APPEND:
            mode = "a+b"
        elif is_write and flags & os.O_TRUNC:
            mode = "w+b"
        elif is_write and flags & os.O_CREAT:
            mode = "a+b"
        elif is_write:
            mode = "r+b"
        else:
            mode = "rb"
        try:
            handle = open(path, mode)
        except FileNotFoundError:
            if flags & os.O_CREAT:
                handle = open(path, "w+b")
            else:
                raise IOError(errno.ENOENT, "No such file")
        return DemoSFTPHandle(handle, flags)

    def stat(self, path):
        return SFTPAttributes.from_stat(os.stat(path))

    def lstat(self, path):
        return SFTPAttributes.from_stat(os.lstat(path))

    def list_folder(self, path):
        # Paramiko's SFTPServer._open_folder calls list_folder() and
        # expects SFTPAttributes entries with .filename set.
        entries = []
        for name in os.listdir(path):
            attr = SFTPAttributes.from_stat(os.lstat(os.path.join(path, name)))
            attr.filename = name
            entries.append(attr)
        return entries

    # Backwards-compatible alias
    listdir = list_folder

    def mkdir(self, path, attr):
        os.mkdir(path)
        return 0

    def rmdir(self, path):
        os.rmdir(path)
        return 0

    def remove(self, path):
        os.unlink(path)
        return 0

    def rename(self, oldpath, newpath):
        os.rename(oldpath, newpath)
        return 0

    def readlink(self, path):
        return os.readlink(path)

    def realpath(self, path):
        return os.path.realpath(path)

    def chown(self, path, uid, gid):
        try:
            os.chown(path, uid, gid)
        except OSError:
            pass
        return 0

    def chmod(self, path, mode):
        try:
            os.chmod(path, mode)
        except OSError:
            pass
        return 0

    def truncate(self, path, size):
        with open(path, "r+b") as fh:
            fh.truncate(size)
        return 0

    def utime(self, path, atime, mtime):
        try:
            os.utime(path, (atime, mtime))
        except OSError:
            pass
        return 0


class DemoSFTPServer(paramiko.SFTPServer):
    def __init__(self, channel, name, server):
        super().__init__(channel, name, server, sftp_si=DemoSFTPInterface)


class LocalDemoSSHServer:
    def __init__(self, host_key, port: int = 0):
        self.host_key = host_key
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if port:
            # Rebinding a just-released port (changed-host-key test): retry
            # briefly while the previous listener fully releases.
            deadline = time.time() + 10
            while True:
                try:
                    self.listener.bind(("127.0.0.1", port))
                    break
                except OSError:
                    if time.time() >= deadline:
                        raise
                    time.sleep(0.25)
        else:
            self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(16)
        self.listener.settimeout(0.5)
        self.port = self.listener.getsockname()[1]
        self._transports: list[paramiko.Transport] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                sock, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            transport = paramiko.Transport(sock)
            transport.add_server_key(self.host_key)
            transport.set_subsystem_handler("sftp", DemoSFTPServer)
            self._transports.append(transport)
            iface = DemoServerInterface(PASSWORD)
            threading.Thread(
                target=self._channel_loop, args=(transport, iface), daemon=True
            ).start()
            try:
                transport.start_server(server=iface)
            except Exception:
                continue

    def _channel_loop(self, transport, iface):
        """Accept queued channels and relay direct-tcpip tunnels.

        Session channels (exec/SFTP) have no destination recorded and
        are left to the ServerInterface callbacks untouched.
        """
        # Wait for negotiation/auth to finish before serving: this loop
        # thread starts just before start_server() in the accept thread.
        deadline = time.time() + 15
        while not self._stop.is_set() and not transport.is_active() and time.time() < deadline:
            time.sleep(0.05)
        while not self._stop.is_set() and transport.is_active():
            try:
                channel = transport.accept(timeout=1)
            except Exception:
                break
            if channel is None:
                continue
            destination = iface._destinations.get(channel.get_id())
            if destination is None:
                continue
            threading.Thread(
                target=self._relay_tunnel, args=(channel, destination), daemon=True
            ).start()

    @staticmethod
    def _relay_tunnel(channel, destination):
        try:
            target = socket.create_connection(destination, timeout=10)
        except OSError:
            try:
                channel.close()
            except Exception:
                pass
            return

        def pump(source, sink):
            try:
                while True:
                    data = source.recv(16384)
                    if not data:
                        break
                    sink.sendall(data)
            except (OSError, EOFError):
                pass
            finally:
                for endpoint in (source, sink):
                    try:
                        endpoint.close()
                    except Exception:
                        pass

        t1 = threading.Thread(target=pump, args=(channel, target), daemon=True)
        t2 = threading.Thread(target=pump, args=(target, channel), daemon=True)
        t1.start()
        t2.start()
        t1.join(timeout=30)
        t2.join(timeout=30)

    def stop(self):
        self._stop.set()
        try:
            self.listener.close()
        except OSError:
            pass
        for t in self._transports:
            try:
                t.close()
            except Exception:
                pass
        if self._thread.is_alive():
            self._thread.join(timeout=2)


def echo_server():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    listener.settimeout(0.5)
    port = listener.getsockname()[1]
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            def handle(c=conn):
                try:
                    data = c.recv(4096)
                    if data:
                        c.sendall(b"echo:" + data)
                except OSError:
                    pass
                finally:
                    c.close()

            threading.Thread(target=handle, daemon=True).start()

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    return port, stop, listener


@pytest.fixture()
def demo_server():
    server = LocalDemoSSHServer(make_host_key()).start()
    yield server
    server.stop()


def make_profile(port: int) -> ServerProfile:
    return ServerProfile(
        name="local-demo", host="127.0.0.1", port=port, username="tester",
        auth_type="password", connect_timeout=5,
    )


def provider(kind: str):
    return PASSWORD if kind == "password" else None


def test_unknown_host_key_refused_then_trust_connects(demo_server, tmp_path):
    cfg = AppConfig(root=tmp_path / "home")
    cfg.ensure_dirs()
    profile = make_profile(demo_server.port)
    conn = SSHConnection(profile, config=cfg, credential_provider=provider)

    with pytest.raises(UnknownHostKeyError) as excinfo:
        conn.connect()
    assert excinfo.value.fingerprint.startswith("SHA256:")

    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=5)
    assert captured.fingerprint == excinfo.value.fingerprint
    assert hostkey_mod.append_trusted_host(cfg.known_hosts_file, profile.host, profile.port, captured.key)

    conn.connect()
    try:
        result = conn.run_command("echo hello-everbloom")
        assert result.success
        assert result.stdout.strip() == "hello-everbloom"
        failing = conn.run_command("exit 7")
        assert failing.exit_status == 7
        assert not failing.success
    finally:
        conn.disconnect()
    assert not conn.is_connected
    # Reconnect path works (credentials re-asked via provider).
    conn.connect()
    assert conn.is_connected
    conn.disconnect()


def test_wrong_password_rejected_after_trust(demo_server, tmp_path):
    cfg = AppConfig(root=tmp_path / "home")
    cfg.ensure_dirs()
    profile = make_profile(demo_server.port)
    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=5)
    hostkey_mod.append_trusted_host(cfg.known_hosts_file, profile.host, profile.port, captured.key)

    bad = SSHConnection(profile, config=cfg, credential_provider=lambda kind: "wrong-password")
    with pytest.raises(Exception) as excinfo:
        bad.connect()
    assert "Authentication failed" in str(excinfo.value)


def test_changed_host_key_refused(tmp_path):
    first = LocalDemoSSHServer(make_host_key()).start()
    cfg = AppConfig(root=tmp_path / "home")
    cfg.ensure_dirs()
    profile = make_profile(first.port)
    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=5)
    hostkey_mod.append_trusted_host(cfg.known_hosts_file, profile.host, profile.port, captured.key)
    port = first.port
    first.stop()
    time.sleep(0.2)

    second = LocalDemoSSHServer(make_host_key(), port=port).start()
    try:
        conn = SSHConnection(profile, config=cfg, credential_provider=provider)
        with pytest.raises(ChangedHostKeyError):
            conn.connect()
    finally:
        second.stop()


def test_sftp_roundtrip_and_local_forwarding(demo_server, tmp_path):
    cfg = AppConfig(root=tmp_path / "home")
    cfg.ensure_dirs()
    profile = make_profile(demo_server.port)
    captured = hostkey_mod.capture_host_key(profile.host, profile.port, timeout=5)
    hostkey_mod.append_trusted_host(cfg.known_hosts_file, profile.host, profile.port, captured.key)

    echo_port, echo_stop, echo_listener = echo_server()
    conn = SSHConnection(profile, config=cfg, credential_provider=provider)
    conn.connect()
    try:
        # --- SFTP against the demo server's filesystem view ---
        remote_root = tmp_path / "remote-root"
        remote_root.mkdir()
        local_file = tmp_path / "payload.txt"
        local_file.write_text("everbloom-sftp-payload\n", encoding="utf-8")
        with conn.open_sftp() as sftp:
            remote = sftp.upload(local_file, f"{remote_root}/everbloom-upload-test.txt")
            assert remote.endswith("everbloom-upload-test.txt")
            entries = sftp.list_dir(str(remote_root))
            assert any(e.name == "everbloom-upload-test.txt" and not e.is_dir for e in entries)
            downloaded = tmp_path / "downloaded.txt"
            sftp.download(remote, downloaded)
            assert downloaded.read_text(encoding="utf-8") == "everbloom-sftp-payload\n"
            subdir = f"{remote_root}/everbloom-dir-test"
            sftp.mkdir(subdir)
            sftp.rename(remote, f"{subdir}/moved.txt")
            assert sftp.exists(f"{subdir}/moved.txt")
            sftp.delete(f"{subdir}/moved.txt")
            assert not sftp.exists(f"{subdir}/moved.txt")
            sftp.delete(subdir)

        # --- Local forwarding through the demo server to the echo server ---
        forwarding = ForwardingManager(conn)
        session = forwarding.start_local(
            bind_host="127.0.0.1", bind_port=0,
            remote_host="127.0.0.1", remote_port=echo_port,
        )
        assert session.active and session.bind_port > 0
        with socket.create_connection(("127.0.0.1", session.bind_port), timeout=5) as sock:
            sock.settimeout(10)
            sock.sendall(b"ping-eb")
            data = sock.recv(4096)
        assert data == b"echo:ping-eb"
        forwarding.stop(session.id)
        assert not session.active
    finally:
        conn.disconnect()
        echo_stop.set()
        echo_listener.close()

"""White Lily Textual TUI for Everbloom SSH (Termux + Linux).

All SSH/SFTP/key work happens in thread workers via the shared core;
the UI never touches Paramiko directly. Passwords typed into the
password fields are held only in memory, cleared after each connect
attempt, and never written to profiles, history or logs.
"""

from __future__ import annotations

import time
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Log,
    Static,
    TabbedContent,
    TabPane,
    TextArea,
)

from everbloom_ssh import __version__
from everbloom_ssh.connections.manager import SSHConnection
from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.core.errors import EverbloomSSHError
from everbloom_ssh.forwarding.manager import ForwardingManager
from everbloom_ssh.logging.history import HistoryStore, entry_for_profile
from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.profiles.store import ProfileStore
from everbloom_ssh.security import keys as keys_mod

CSS = """
Screen {
    background: #182332;
    color: #F8F7F0;
}
Header {
    background: #536D55;
    color: #FFFFFF;
}
Footer {
    background: #182332;
    color: #D8BD78;
}
#sidebar {
    width: 34;
    border: round #536D55;
    padding: 1;
    margin: 1;
}
#main {
    border: round #536D55;
    padding: 1;
    margin: 1;
}
#status {
    color: #D8BD78;
    text-style: bold;
    padding-bottom: 1;
}
Button {
    margin: 1 1 0 0;
}
#connect-btn {
    background: #536D55;
    color: #FFFFFF;
}
#disconnect-btn {
    background: #7a2e2e;
    color: #FFFFFF;
}
.panel-title {
    color: #D8BD78;
    text-style: bold;
}
Input {
    margin: 1 0;
}
"""


class EverbloomSSHApp(App):
    """White Lily dashboard + SFTP + keys + forwarding + history."""

    TITLE = "Everbloom SSH — White Lily 🌸"
    SUB_TITLE = "One Connection. One Kingdom. One United."
    CSS = CSS
    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit", show=True),
    ]

    def __init__(self, config: AppConfig | None = None, store: ProfileStore | None = None) -> None:
        super().__init__()
        self.config = config or AppConfig.load()
        self.store = store or ProfileStore(config=self.config)
        self.history = HistoryStore(self.config.history_file)
        self._conn: SSHConnection | None = None
        self._forwarding: ForwardingManager | None = None
        self._profiles: list[ServerProfile] = []
        self._selected: ServerProfile | None = None
        self._sftp_path = "."
        self._delete_armed_until = 0.0
        self._delete_target = ""

    # -- layout ------------------------------------------------------------
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            with Vertical(id="sidebar"):
                yield Label("🌸 Server Profiles", classes="panel-title")
                yield ListView(id="profile-list")
                yield Static("No profile selected.", id="profile-detail")
            with Vertical(id="main"):
                yield Static("● Not connected", id="status")
                with TabbedContent():
                    with TabPane("Dashboard", id="tab-dashboard"):
                        yield Input(placeholder="SSH password (only for password auth — never stored)",
                                    password=True, id="password")
                        yield Input(placeholder="Key passphrase (if the private key is encrypted)",
                                    password=True, id="passphrase")
                        yield Input(placeholder="Remote command, e.g. uname -a && df -h", id="command")
                        with Horizontal():
                            yield Button("Connect", id="connect-btn")
                            yield Button("Disconnect", id="disconnect-btn")
                            yield Button("Reconnect", id="reconnect-btn")
                            yield Button("Run command", id="run-btn")
                        yield Log(id="output")
                    with TabPane("SFTP", id="tab-sftp"):
                        yield Input(value=".", placeholder="Remote path", id="sftp-path")
                        with Horizontal():
                            yield Button("List", id="sftp-list-btn")
                            yield Button("Mkdir (path above)", id="sftp-mkdir-btn")
                            yield Button("Delete selected ×2", id="sftp-delete-btn")
                        yield Input(placeholder="Local path (upload source / download dest)", id="sftp-local")
                        yield Input(placeholder="Remote path (upload dest / download source)", id="sftp-remote")
                        with Horizontal():
                            yield Button("Upload", id="sftp-upload-btn")
                            yield Button("Download", id="sftp-download-btn")
                        yield DataTable(id="sftp-table")
                    with TabPane("Forward", id="tab-forward"):
                        yield Label("Local forwarding: local port -> remote host:port (via SSH)",
                                    classes="panel-title")
                        with Horizontal():
                            yield Input(value="8080", id="fwd-local-port")
                            yield Input(value="127.0.0.1", id="fwd-remote-host")
                            yield Input(value="80", id="fwd-remote-port")
                        with Horizontal():
                            yield Button("Start local forward", id="fwd-start-btn")
                            yield Button("Stop forwards", id="fwd-stop-btn")
                        yield Log(id="fwd-output")
                    with TabPane("Keys", id="tab-keys"):
                        with Horizontal():
                            yield Button("Generate Ed25519", id="keygen-ed-btn")
                            yield Button("Generate RSA 3072", id="keygen-rsa-btn")
                            yield Button("List keys", id="keys-list-btn")
                        yield Log(id="keys-output")
                        yield Label("Public key:", classes="panel-title")
                        yield TextArea("", id="pubkey", read_only=True)
                    with TabPane("History", id="tab-history"):
                        yield Button("Refresh history", id="history-refresh-btn")
                        yield DataTable(id="history-table")
                    with TabPane("Settings", id="tab-settings"):
                        yield Static(self._settings_text(), id="settings-text")
                        yield Button("Initialise config dirs", id="config-init-btn")
        yield Footer()

    def _settings_text(self) -> str:
        info = self.config.describe()
        lines = [f"Everbloom SSH v{__version__} — White Lily Edition", ""]
        lines += [f"{k}: {v}" for k, v in info.items()]
        lines += ["", "Passwords are never stored. Host keys are strict (see 'trust')."]
        return "\n".join(lines)

    # -- lifecycle ------------------------------------------------------------
    def on_mount(self) -> None:
        self.config.ensure_dirs()
        # Table columns MUST exist before any add_row (refresh) call.
        self._ensure_sftp_columns()
        self._ensure_history_columns()
        self._refresh_profiles()
        self._refresh_history()
        self._log_output("Welcome to Everbloom SSH — White Lily 🌸")
        self._log_output("Strict host keys: run trust for a new host before connecting (CLI: everbloom-ssh trust NAME).")

    def on_unmount(self) -> None:
        self._disconnect_silent()

    # -- helpers ------------------------------------------------------------
    def _log_output(self, text: str) -> None:
        self.query_one("#output", Log).write_line(text)

    def _log_keys(self, text: str) -> None:
        self.query_one("#keys-output", Log).write_line(text)

    def _log_fwd(self, text: str) -> None:
        self.query_one("#fwd-output", Log).write_line(text)

    def _set_status(self, text: str) -> None:
        self.query_one("#status", Static).update(text)

    def _refresh_profiles(self) -> None:
        list_view = self.query_one("#profile-list", ListView)
        list_view.clear()
        try:
            self._profiles = self.store.list()
        except EverbloomSSHError as exc:
            self.notify(str(exc), severity="error")
            self._profiles = []
            return
        for profile in self._profiles:
            list_view.append(ListItem(Label(f"{profile.name}\n{profile.target()}")))
        if self._profiles and self._selected is None:
            self._selected = self._profiles[0]
        self._update_profile_detail()

    def _update_profile_detail(self) -> None:
        detail = self.query_one("#profile-detail", Static)
        if self._selected is None:
            detail.update("No profiles yet.\nAdd one with the CLI:\n" + "everbloom-ssh add NAME --host H --user U")
            return
        p = self._selected
        detail.update(
            f"{p.name}\n{p.target()}\nauth: {p.auth_type}"
            + (f"\nkey: {p.key_path}" if p.key_path else "")
        )

    def _ensure_sftp_columns(self) -> None:
        table = self.query_one("#sftp-table", DataTable)
        if not table.ordered_columns:
            for title in ("Name", "Type", "Size", "Modified"):
                table.add_column(title)

    def _ensure_history_columns(self) -> None:
        table = self.query_one("#history-table", DataTable)
        if not table.ordered_columns:
            for title in ("Time", "Profile", "Status", "Target", "Message"):
                table.add_column(title)

    def _refresh_history(self) -> None:
        table = self.query_one("#history-table", DataTable)
        self._ensure_history_columns()
        table.clear()
        for entry in self.history.read(limit=50):
            table.add_row(
                entry.timestamp,
                entry.profile,
                entry.status,
                f"{entry.username}@{entry.host}:{entry.port}",
                entry.message,
            )

    def _disconnect_silent(self) -> None:
        profile = self._conn.profile if self._conn else None
        was = bool(self._conn and self._conn.is_connected)
        if self._forwarding is not None:
            try:
                self._forwarding.stop_all()
            except Exception:
                pass
            self._forwarding = None
        if self._conn is not None:
            self._conn.disconnect()
            self._conn = None
        if profile is not None and was:
            try:
                self.history.append(entry_for_profile(profile, "disconnect", "TUI session closed"))
            except Exception:
                pass

    # -- events ---------------------------------------------------------------
    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        list_view = self.query_one("#profile-list", ListView)
        index = list_view.index
        if index is not None and 0 <= index < len(self._profiles):
            self._selected = self._profiles[index]
            self._update_profile_detail()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "connect-btn":
            self._start_connect()
        elif button_id == "disconnect-btn":
            self._disconnect_silent()
            self._set_status("● Not connected")
            self._log_output("Disconnected.")
            self._refresh_history()
        elif button_id == "reconnect-btn":
            self._disconnect_silent()
            self._start_connect()
        elif button_id == "run-btn":
            self._start_run()
        elif button_id == "sftp-list-btn":
            self._start_sftp_list()
        elif button_id == "sftp-mkdir-btn":
            self._start_sftp_mkdir()
        elif button_id == "sftp-delete-btn":
            self._start_sftp_delete()
        elif button_id == "sftp-upload-btn":
            self._start_sftp_transfer(upload=True)
        elif button_id == "sftp-download-btn":
            self._start_sftp_transfer(upload=False)
        elif button_id == "fwd-start-btn":
            self._start_forward()
        elif button_id == "fwd-stop-btn":
            if self._forwarding is not None:
                self._forwarding.stop_all()
            self._log_fwd("All forwarding sessions stopped.")
        elif button_id == "keygen-ed-btn":
            self._start_keygen("ed25519")
        elif button_id == "keygen-rsa-btn":
            self._start_keygen("rsa")
        elif button_id == "keys-list-btn":
            self._list_keys_ui()
        elif button_id == "history-refresh-btn":
            self._refresh_history()
        elif button_id == "config-init-btn":
            self.config.ensure_dirs()
            self.query_one("#settings-text", Static).update(self._settings_text())
            self.notify("Configuration directories initialised (existing files preserved).")

    # -- connect / run ----------------------------------------------------------
    def _credential_values(self) -> tuple[str, str]:
        password = self.query_one("#password", Input).value
        passphrase = self.query_one("#passphrase", Input).value
        return password, passphrase

    def _clear_secret_fields(self) -> None:
        self.query_one("#password", Input).value = ""
        self.query_one("#passphrase", Input).value = ""

    def _start_connect(self) -> None:
        if self._selected is None:
            self.notify("No profile selected. Add one with the CLI first.", severity="warning")
            return
        if self._conn is not None and self._conn.is_connected:
            self.notify("Already connected — disconnect first.", severity="warning")
            return
        profile = self._selected
        password, passphrase = self._credential_values()

        def provider(kind: str) -> str | None:
            if kind == "password":
                return password or None
            if kind == "key_passphrase":
                return passphrase or None
            return None

        started = time.monotonic()

        def work() -> None:
            conn = SSHConnection(profile, config=self.config, credential_provider=provider)
            try:
                conn.connect()
            except Exception as exc:
                self.call_from_thread(self._connect_failed, profile, exc, started)
                return
            self._conn = conn
            self.call_from_thread(self._connect_ok, profile, started)

        self._set_status(f"● Connecting to {profile.name} ({profile.target()})…")
        self.run_worker(work, thread=True, exclusive=False)

    def _connect_ok(self, profile: ServerProfile, started: float) -> None:
        duration = time.monotonic() - started
        self.history.append(entry_for_profile(profile, "success", "", duration))
        self._clear_secret_fields()
        version = self._conn.remote_version if self._conn else ""
        self._set_status(f"● Connected to {profile.name} ({profile.target()})" + (f" — {version}" if version else ""))
        self._log_output(f"Connected to {profile.target()}" + (f" ({version})" if version else ""))
        self._refresh_history()

    def _connect_failed(self, profile: ServerProfile, exc: Exception, started: float) -> None:
        self.history.append(entry_for_profile(profile, "failure", str(exc)[:300], time.monotonic() - started))
        self._clear_secret_fields()
        self._set_status("● Not connected")
        self._log_output(f"✗ {exc}")
        self._refresh_history()
        self.notify(str(exc), severity="error", timeout=8)

    def _start_run(self) -> None:
        if self._conn is None or not self._conn.is_connected:
            self.notify("Not connected.", severity="warning")
            return
        command = self.query_one("#command", Input).value.strip()
        if not command:
            self.notify("Type a remote command first.", severity="warning")
            return
        conn = self._conn

        def work() -> None:
            try:
                result = conn.run_command(command)
                self.call_from_thread(self._show_run_result, command, result.stdout, result.stderr, result.exit_status)
            except Exception as exc:
                self.call_from_thread(self._log_output, f"✗ {exc}")

        self._log_output(f"$ {command}")
        self.run_worker(work, thread=True, exclusive=False)

    def _show_run_result(self, command: str, stdout: str, stderr: str, status: int | None) -> None:
        if stdout:
            for line in stdout.splitlines():
                self._log_output(line)
        if stderr:
            for line in stderr.splitlines():
                self._log_output(f"[stderr] {line}")
        self._log_output(f"[exit {status}]")

    # -- SFTP -------------------------------------------------------------------
    def _require_conn(self) -> SSHConnection | None:
        if self._conn is None or not self._conn.is_connected:
            self.notify("Connect first (Dashboard tab).", severity="warning")
            return None
        return self._conn

    def _start_sftp_list(self) -> None:
        conn = self._require_conn()
        if conn is None:
            return
        path = self.query_one("#sftp-path", Input).value.strip() or "."
        self._sftp_path = path

        def work() -> None:
            try:
                with conn.open_sftp() as sftp:
                    entries = sftp.list_dir(path)
                self.call_from_thread(self._show_sftp_entries, entries)
            except Exception as exc:
                self.call_from_thread(self.notify, f"SFTP list failed: {exc}", severity="error")

        self.run_worker(work, thread=True, exclusive=False)

    def _show_sftp_entries(self, entries) -> None:
        table = self.query_one("#sftp-table", DataTable)
        self._ensure_sftp_columns()
        table.clear()
        for e in entries:
            when = e.modified.strftime("%Y-%m-%d %H:%M") if e.modified else "?"
            table.add_row(e.name, "dir" if e.is_dir else "file", e.size_display(), when)

    def _start_sftp_mkdir(self) -> None:
        conn = self._require_conn()
        if conn is None:
            return
        path = self.query_one("#sftp-path", Input).value.strip()
        if not path or path == ".":
            self.notify("Type the new directory path first.", severity="warning")
            return

        def work() -> None:
            try:
                with conn.open_sftp() as sftp:
                    sftp.mkdir(path)
                self.call_from_thread(self.notify, f"Created {path}")
                self.call_from_thread(self._start_sftp_list)
            except Exception as exc:
                self.call_from_thread(self.notify, f"Mkdir failed: {exc}", severity="error")

        self.run_worker(work, thread=True, exclusive=False)

    def _start_sftp_delete(self) -> None:
        conn = self._require_conn()
        if conn is None:
            return
        table = self.query_one("#sftp-table", DataTable)
        if table.row_count == 0 or table.cursor_row is None:
            self.notify("List a directory and select a row first.", severity="warning")
            return
        name = str(table.get_row_at(table.cursor_row)[0])
        target = f"{self._sftp_path.rstrip('/')}/{name}" if self._sftp_path != "." else name
        now = time.monotonic()
        if self._delete_target != target or now > self._delete_armed_until:
            self._delete_target = target
            self._delete_armed_until = now + 5
            self.notify(f"Press Delete again within 5s to delete {target}", severity="warning")
            return
        self._delete_target = ""
        self._delete_armed_until = 0.0

        def work() -> None:
            try:
                with conn.open_sftp() as sftp:
                    sftp.delete(target)
                self.call_from_thread(self.notify, f"Deleted {target}")
                self.call_from_thread(self._start_sftp_list)
            except Exception as exc:
                self.call_from_thread(self.notify, f"Delete failed: {exc}", severity="error")

        self.run_worker(work, thread=True, exclusive=False)

    def _start_sftp_transfer(self, upload: bool) -> None:
        conn = self._require_conn()
        if conn is None:
            return
        local = self.query_one("#sftp-local", Input).value.strip()
        remote = self.query_one("#sftp-remote", Input).value.strip()
        if not local or not remote:
            self.notify("Fill local and remote paths first.", severity="warning")
            return

        def work() -> None:
            try:
                with conn.open_sftp() as sftp:
                    if upload:
                        dest = sftp.upload(Path(local), remote)
                        msg = f"Uploaded -> {dest}"
                    else:
                        dest = sftp.download(remote, Path(local))
                        msg = f"Downloaded -> {dest}"
                self.call_from_thread(self.notify, msg)
            except Exception as exc:
                self.call_from_thread(self.notify, f"Transfer failed: {exc}", severity="error")

        self.run_worker(work, thread=True, exclusive=False)

    # -- forwarding ----------------------------------------------------------------
    def _start_forward(self) -> None:
        conn = self._require_conn()
        if conn is None:
            return
        try:
            local_port = int(self.query_one("#fwd-local-port", Input).value.strip())
            remote_host = self.query_one("#fwd-remote-host", Input).value.strip() or "127.0.0.1"
            remote_port = int(self.query_one("#fwd-remote-port", Input).value.strip())
        except ValueError:
            self.notify("Ports must be numbers.", severity="error")
            return
        if self._forwarding is None:
            self._forwarding = ForwardingManager(conn)
        try:
            session = self._forwarding.start_local(
                bind_host="127.0.0.1", bind_port=local_port,
                remote_host=remote_host, remote_port=remote_port,
            )
        except EverbloomSSHError as exc:
            self.notify(str(exc), severity="error")
            return
        self._log_fwd(f"● {session.describe()} [id {session.id}]")

    # -- keys ------------------------------------------------------------------------
    def _start_keygen(self, key_type: str) -> None:
        out_path = self.config.keys_dir / f"id_everbloom_{key_type}"

        def work() -> None:
            try:
                info = keys_mod.generate_key_pair(key_type, out_path, bits=3072)
            except Exception as exc:
                self.call_from_thread(self._log_keys, f"✗ {exc}")
                return
            self.call_from_thread(self._show_generated_key, info)

        self._log_keys(f"Generating {key_type} key at {out_path} …")
        self.run_worker(work, thread=True, exclusive=False)

    def _show_generated_key(self, info) -> None:
        self._log_keys(f"✓ {info.key_type}  {info.fingerprint}")
        self._log_keys(f"  private: {info.private_path} (0600)")
        self._log_keys(f"  public:  {info.public_path}")
        self.query_one("#pubkey", TextArea).text = info.public_key_text
        self._log_keys(keys_mod.install_instructions(info.public_key_text))

    def _list_keys_ui(self) -> None:
        seen = set()
        for directory in (self.config.keys_dir, Path.home() / ".ssh"):
            for summary in keys_mod.list_keys(directory):
                if summary.path in seen:
                    continue
                seen.add(summary.path)
                fp = summary.fingerprint or f"({summary.note})"
                self._log_keys(f"{summary.path}  [{summary.key_type}]  {fp}")


def run_tui(config: AppConfig | None = None, store: ProfileStore | None = None) -> None:
    """Launch the White Lily TUI (blocking)."""
    EverbloomSSHApp(config=config, store=store).run()

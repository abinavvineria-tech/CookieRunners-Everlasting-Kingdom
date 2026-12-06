"""PySide6 desktop GUI for Everbloom SSH (Ubuntu/Linux desktop only).

Platform note: PySide6 is NOT supported natively on Android/Termux.
On Termux use the TUI/CLI (`everbloom-ssh tui`). This module raises a
clear error when PySide6 is unavailable instead of failing obscurely.

The GUI drives the same UI-independent core as the CLI/TUI. Blocking
SSH work runs on the Qt thread pool; passwords live only in the
password fields' memory and are cleared after each connect attempt.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.core.theme import BOTANICAL_GREEN, MIDNIGHT, PEARL_WHITE, ROYAL_GOLD
from everbloom_ssh.profiles.store import ProfileStore

try:
    from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )

    QT_AVAILABLE = True
except Exception as exc:  # ImportError and friends
    QT_AVAILABLE = False
    _QT_IMPORT_ERROR = exc


def _light_stylesheet() -> str:
    return f"""
    QMainWindow, QWidget {{ background: {PEARL_WHITE}; color: {MIDNIGHT}; }}
    QPushButton {{ background: {BOTANICAL_GREEN}; color: white; border-radius: 6px; padding: 6px 12px; }}
    QPushButton:hover {{ background: #43593f; }}
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {{
        background: white; border: 1px solid {ROYAL_GOLD}; border-radius: 6px; padding: 4px;
    }}
    """


def _dark_stylesheet() -> str:
    return f"""
    QMainWindow, QWidget {{ background: {MIDNIGHT}; color: {PEARL_WHITE}; }}
    QPushButton {{ background: {BOTANICAL_GREEN}; color: white; border-radius: 6px; padding: 6px 12px; }}
    QPushButton:hover {{ background: #6b856d; }}
    QLineEdit, QTextEdit, QListWidget, QTableWidget, QComboBox {{
        background: #22303f; color: {PEARL_WHITE}; border: 1px solid {ROYAL_GOLD}; border-radius: 6px; padding: 4px;
    }}
    """


if QT_AVAILABLE:

    class _WorkerSignals(QObject):
        done = Signal(object, object)  # (result, error)

    class _Worker(QRunnable):
        def __init__(self, fn, callback):
            super().__init__()
            self._fn = fn
            self._callback = callback
            self.signals = _WorkerSignals()
            self.signals.done.connect(callback)

        def run(self) -> None:
            try:
                result = self._fn()
                self.signals.done.emit(result, None)
            except Exception as exc:  # surfaced in the UI, never swallowed
                self.signals.done.emit(None, exc)

    class MainWindow(QMainWindow):
        """Desktop dashboard: profiles, terminal, SFTP, keys, forwarding, logs."""

        def __init__(self, config: AppConfig, store: ProfileStore) -> None:
            super().__init__()
            from everbloom_ssh.connections.manager import SSHConnection
            from everbloom_ssh.forwarding.manager import ForwardingManager
            from everbloom_ssh.logging.history import HistoryStore, entry_for_profile
            from everbloom_ssh.security import keys as keys_mod

            self._SSHConnection = SSHConnection
            self._ForwardingManager = ForwardingManager
            self._HistoryStore = HistoryStore
            self._entry_for_profile = entry_for_profile
            self._keys_mod = keys_mod

            self.config = config
            self.store = store
            self.history = HistoryStore(config.history_file)
            self._conn = None
            self._forwarding = None
            self._profiles = []
            self._pool = QThreadPool.globalInstance()
            self._dark = False

            self.setWindowTitle("Everbloom SSH — White Lily 🌸")
            self.resize(1100, 720)
            self._build_ui()
            self._refresh_profiles()
            self._refresh_history()

        # -- layout ------------------------------------------------------
        def _build_ui(self) -> None:
            central = QWidget()
            root = QHBoxLayout(central)

            # Sidebar: profiles + status + credentials (never stored)
            sidebar = QVBoxLayout()
            sidebar.addWidget(QLabel("🌸 Server Profiles"))
            self.profile_list = QListWidget()
            self.profile_list.currentRowChanged.connect(self._on_profile_selected)
            sidebar.addWidget(self.profile_list)
            self.profile_detail = QLabel("No profile selected.")
            self.profile_detail.setWordWrap(True)
            sidebar.addWidget(self.profile_detail)
            self.password_edit = QLineEdit()
            self.password_edit.setEchoMode(QLineEdit.Password)
            self.password_edit.setPlaceholderText("SSH password (password auth only)")
            sidebar.addWidget(self.password_edit)
            self.passphrase_edit = QLineEdit()
            self.passphrase_edit.setEchoMode(QLineEdit.Password)
            self.passphrase_edit.setPlaceholderText("Key passphrase (if encrypted)")
            sidebar.addWidget(self.passphrase_edit)
            self.status_label = QLabel("● Not connected")
            sidebar.addWidget(self.status_label)
            self.theme_button = QPushButton("Toggle dark theme")
            self.theme_button.clicked.connect(self._toggle_theme)
            sidebar.addWidget(self.theme_button)
            sidebar.addStretch(1)
            root.addLayout(sidebar, 1)

            # Main tabs
            tabs = QTabWidget()
            tabs.addTab(self._dashboard_tab(), "Dashboard")
            tabs.addTab(self._sftp_tab(), "SFTP")
            tabs.addTab(self._forward_tab(), "Forwarding")
            tabs.addTab(self._keys_tab(), "Keys")
            tabs.addTab(self._logs_tab(), "Connection Logs")
            root.addWidget(tabs, 3)

            self.setCentralWidget(central)
            self.setStyleSheet(_light_stylesheet())

        def _dashboard_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            row = QHBoxLayout()
            self.connect_btn = QPushButton("Connect")
            self.connect_btn.clicked.connect(self._on_connect)
            self.disconnect_btn = QPushButton("Disconnect")
            self.disconnect_btn.clicked.connect(self._on_disconnect)
            self.reconnect_btn = QPushButton("Reconnect")
            self.reconnect_btn.clicked.connect(self._on_reconnect)
            row.addWidget(self.connect_btn)
            row.addWidget(self.disconnect_btn)
            row.addWidget(self.reconnect_btn)
            layout.addLayout(row)
            self.command_edit = QLineEdit()
            self.command_edit.setPlaceholderText("Remote command, e.g. uname -a")
            self.command_edit.returnPressed.connect(self._on_run)
            layout.addWidget(self.command_edit)
            run_btn = QPushButton("Run command")
            run_btn.clicked.connect(self._on_run)
            layout.addWidget(run_btn)
            self.terminal = QTextEdit()
            self.terminal.setReadOnly(True)
            layout.addWidget(self.terminal, 1)
            return page

        def _sftp_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            self.sftp_path_edit = QLineEdit(".")
            layout.addWidget(self.sftp_path_edit)
            row = QHBoxLayout()
            list_btn = QPushButton("List")
            list_btn.clicked.connect(self._on_sftp_list)
            mkdir_btn = QPushButton("Create directory (path above)")
            mkdir_btn.clicked.connect(self._on_sftp_mkdir)
            row.addWidget(list_btn)
            row.addWidget(mkdir_btn)
            layout.addLayout(row)
            self.sftp_table = QTableWidget(0, 4)
            self.sftp_table.setHorizontalHeaderLabels(["Name", "Type", "Size", "Modified"])
            layout.addWidget(self.sftp_table, 1)
            self.sftp_local_edit = QLineEdit()
            self.sftp_local_edit.setPlaceholderText("Local path")
            self.sftp_remote_edit = QLineEdit()
            self.sftp_remote_edit.setPlaceholderText("Remote path")
            layout.addWidget(self.sftp_local_edit)
            layout.addWidget(self.sftp_remote_edit)
            row2 = QHBoxLayout()
            up_btn = QPushButton("Upload")
            up_btn.clicked.connect(lambda: self._on_sftp_transfer(True))
            down_btn = QPushButton("Download")
            down_btn.clicked.connect(lambda: self._on_sftp_transfer(False))
            row2.addWidget(up_btn)
            row2.addWidget(down_btn)
            layout.addLayout(row2)
            return page

        def _forward_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.addWidget(QLabel("Local forwarding: local port -> remote host:port"))
            self.fwd_local_port = QLineEdit("8080")
            self.fwd_remote_host = QLineEdit("127.0.0.1")
            self.fwd_remote_port = QLineEdit("80")
            for label, edit in (("Local port", self.fwd_local_port),
                                ("Remote host", self.fwd_remote_host),
                                ("Remote port", self.fwd_remote_port)):
                row = QHBoxLayout()
                row.addWidget(QLabel(label))
                row.addWidget(edit)
                layout.addLayout(row)
            start_btn = QPushButton("Start local forward")
            start_btn.clicked.connect(self._on_forward_start)
            stop_btn = QPushButton("Stop all forwards")
            stop_btn.clicked.connect(self._on_forward_stop)
            layout.addWidget(start_btn)
            layout.addWidget(stop_btn)
            self.fwd_log = QTextEdit()
            self.fwd_log.setReadOnly(True)
            layout.addWidget(self.fwd_log, 1)
            return page

        def _keys_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            row = QHBoxLayout()
            ed_btn = QPushButton("Generate Ed25519")
            ed_btn.clicked.connect(lambda: self._on_keygen("ed25519"))
            rsa_btn = QPushButton("Generate RSA 3072")
            rsa_btn.clicked.connect(lambda: self._on_keygen("rsa"))
            list_btn = QPushButton("List keys")
            list_btn.clicked.connect(self._on_keys_list)
            row.addWidget(ed_btn)
            row.addWidget(rsa_btn)
            row.addWidget(list_btn)
            layout.addLayout(row)
            self.keys_log = QTextEdit()
            self.keys_log.setReadOnly(True)
            layout.addWidget(self.keys_log, 1)
            return page

        def _logs_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            refresh_btn = QPushButton("Refresh logs")
            refresh_btn.clicked.connect(self._refresh_history)
            layout.addWidget(refresh_btn)
            self.history_table = QTableWidget(0, 5)
            self.history_table.setHorizontalHeaderLabels(
                ["Time", "Profile", "Status", "Target", "Message"]
            )
            layout.addWidget(self.history_table, 1)
            return page

        # -- helpers -----------------------------------------------------
        def _run_async(self, fn, callback) -> None:
            self._pool.start(_Worker(fn, callback))

        def _selected_profile(self):
            index = self.profile_list.currentRow()
            if 0 <= index < len(self._profiles):
                return self._profiles[index]
            return None

        def _refresh_profiles(self) -> None:
            self._profiles = self.store.list()
            self.profile_list.clear()
            for p in self._profiles:
                self.profile_list.addItem(f"{p.name}  ({p.target()})")
            if self._profiles:
                self.profile_list.setCurrentRow(0)

        def _refresh_history(self) -> None:
            entries = self.history.read(limit=100)
            self.history_table.setRowCount(len(entries))
            for row, e in enumerate(entries):
                for col, value in enumerate(
                    [e.timestamp, e.profile, e.status,
                     f"{e.username}@{e.host}:{e.port}", e.message]
                ):
                    self.history_table.setItem(row, col, QTableWidgetItem(value))

        def _on_profile_selected(self, index: int) -> None:
            profile = self._selected_profile()
            if profile is None:
                self.profile_detail.setText("No profile selected.")
                return
            self.profile_detail.setText(
                f"{profile.name}\n{profile.target()}\nauth: {profile.auth_type}"
            )

        def _toggle_theme(self) -> None:
            self._dark = not self._dark
            self.setStyleSheet(_dark_stylesheet() if self._dark else _light_stylesheet())

        def _require_conn(self):
            if self._conn is None or not self._conn.is_connected:
                QMessageBox.warning(self, "Not connected", "Connect to a server first (Dashboard tab).")
                return None
            return self._conn

        # -- connect / run -----------------------------------------------
        def _provider(self):
            password = self.password_edit.text()
            passphrase = self.passphrase_edit.text()

            def provide(kind: str):
                if kind == "password":
                    return password or None
                if kind == "key_passphrase":
                    return passphrase or None
                return None

            return provide

        def _on_connect(self) -> None:
            profile = self._selected_profile()
            if profile is None:
                QMessageBox.warning(self, "No profile", "Add a profile with the CLI first.")
                return
            if self._conn is not None and self._conn.is_connected:
                QMessageBox.warning(self, "Already connected", "Disconnect first.")
                return
            provider = self._provider()
            started = time.monotonic()
            self.status_label.setText(f"● Connecting to {profile.name}…")

            def work():
                conn = self._SSHConnection(profile, config=self.config, credential_provider=provider)
                conn.connect()
                return conn

            def done(result, error):
                self.password_edit.clear()
                self.passphrase_edit.clear()
                if error is not None:
                    self.history.append(self._entry_for_profile(profile, "failure", str(error)[:300], time.monotonic() - started))
                    self.status_label.setText("● Not connected")
                    self.terminal.append(f"✗ {error}")
                    self._refresh_history()
                    return
                self._conn = result
                self._forwarding = self._ForwardingManager(result)
                self.history.append(self._entry_for_profile(profile, "success", "", time.monotonic() - started))
                version = result.remote_version or ""
                self.status_label.setText(f"● Connected to {profile.name} ({profile.target()})")
                self.terminal.append(f"Connected to {profile.target()}" + (f" ({version})" if version else ""))
                self._refresh_history()

            self._run_async(work, done)

        def _on_disconnect(self) -> None:
            if self._forwarding is not None:
                self._forwarding.stop_all()
                self._forwarding = None
            if self._conn is not None:
                profile = self._conn.profile
                self._conn.disconnect()
                self._conn = None
                self.history.append(self._entry_for_profile(profile, "disconnect", "GUI session closed"))
            self.status_label.setText("● Not connected")
            self.terminal.append("Disconnected.")
            self._refresh_history()

        def _on_reconnect(self) -> None:
            self._on_disconnect()
            self._on_connect()

        def _on_run(self) -> None:
            conn = self._require_conn()
            if conn is None:
                return
            command = self.command_edit.text().strip()
            if not command:
                return
            self.terminal.append(f"$ {command}")

            def work():
                return conn.run_command(command)

            def done(result, error):
                if error is not None:
                    self.terminal.append(f"✗ {error}")
                    return
                if result.stdout:
                    self.terminal.append(result.stdout.rstrip("\n"))
                if result.stderr:
                    self.terminal.append(f"[stderr] {result.stderr.rstrip(chr(10))}")
                self.terminal.append(f"[exit {result.exit_status}]")

            self._run_async(work, done)

        # -- SFTP ----------------------------------------------------------
        def _on_sftp_list(self) -> None:
            conn = self._require_conn()
            if conn is None:
                return
            path = self.sftp_path_edit.text().strip() or "."

            def work():
                with conn.open_sftp() as sftp:
                    return sftp.list_dir(path)

            def done(result, error):
                if error is not None:
                    QMessageBox.critical(self, "SFTP list failed", str(error))
                    return
                self.sftp_table.setRowCount(len(result))
                for row, e in enumerate(result):
                    when = e.modified.strftime("%Y-%m-%d %H:%M") if e.modified else "?"
                    for col, value in enumerate([e.name, "dir" if e.is_dir else "file", e.size_display(), when]):
                        self.sftp_table.setItem(row, col, QTableWidgetItem(value))

            self._run_async(work, done)

        def _on_sftp_mkdir(self) -> None:
            conn = self._require_conn()
            if conn is None:
                return
            path = self.sftp_path_edit.text().strip()
            if not path or path == ".":
                QMessageBox.warning(self, "Mkdir", "Type the new directory path first.")
                return

            def work():
                with conn.open_sftp() as sftp:
                    sftp.mkdir(path)

            def done(result, error):
                if error is not None:
                    QMessageBox.critical(self, "Mkdir failed", str(error))
                else:
                    self.terminal.append(f"✓ Created remote directory {path}")
                    self._on_sftp_list()

            self._run_async(work, done)

        def _on_sftp_transfer(self, upload: bool) -> None:
            conn = self._require_conn()
            if conn is None:
                return
            local = self.sftp_local_edit.text().strip()
            remote = self.sftp_remote_edit.text().strip()
            if not local or not remote:
                QMessageBox.warning(self, "Transfer", "Fill local and remote paths first.")
                return

            def work():
                with conn.open_sftp() as sftp:
                    if upload:
                        return sftp.upload(Path(local), remote)
                    return str(sftp.download(remote, Path(local)))

            def done(result, error):
                if error is not None:
                    QMessageBox.critical(self, "Transfer failed", str(error))
                else:
                    self.terminal.append(f"✓ {'Uploaded' if upload else 'Downloaded'} -> {result}")

            self._run_async(work, done)

        # -- forwarding ------------------------------------------------------
        def _on_forward_start(self) -> None:
            conn = self._require_conn()
            if conn is None:
                return
            try:
                local_port = int(self.fwd_local_port.text().strip())
                remote_port = int(self.fwd_remote_port.text().strip())
            except ValueError:
                QMessageBox.warning(self, "Forwarding", "Local and remote ports must be numbers.")
                return
            remote_host = self.fwd_remote_host.text().strip() or "127.0.0.1"
            try:
                session = self._forwarding.start_local(
                    bind_host="127.0.0.1", bind_port=local_port,
                    remote_host=remote_host, remote_port=remote_port,
                )
            except Exception as exc:
                QMessageBox.critical(self, "Forwarding failed", str(exc))
                return
            self.fwd_log.append(f"● {session.describe()} [id {session.id}]")

        def _on_forward_stop(self) -> None:
            if self._forwarding is not None:
                self._forwarding.stop_all()
            self.fwd_log.append("All forwarding sessions stopped.")

        # -- keys ----------------------------------------------------------------
        def _on_keygen(self, key_type: str) -> None:
            out_path = self.config.keys_dir / f"id_everbloom_{key_type}"

            def work():
                return self._keys_mod.generate_key_pair(key_type, out_path, bits=3072)

            def done(result, error):
                if error is not None:
                    self.keys_log.append(f"✗ {error}")
                    return
                self.keys_log.append(f"✓ {result.key_type} {result.fingerprint}")
                self.keys_log.append(f"  private: {result.private_path} (0600)")
                self.keys_log.append(f"  public:  {result.public_path}")
                self.keys_log.append(result.public_key_text)
                self.keys_log.append(self._keys_mod.install_instructions(result.public_key_text))

            self._run_async(work, done)

        def _on_keys_list(self) -> None:
            seen = set()
            for directory in (self.config.keys_dir, Path.home() / ".ssh"):
                for summary in self._keys_mod.list_keys(directory):
                    if summary.path in seen:
                        continue
                    seen.add(summary.path)
                    fp = summary.fingerprint or f"({summary.note})"
                    self.keys_log.append(f"{summary.path}  [{summary.key_type}]  {fp}")

        def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
            self._on_disconnect()
            super().closeEvent(event)

else:

    class MainWindow:  # type: ignore[no-redef]
        """Placeholder when PySide6 is unavailable (e.g. Termux)."""

        def __init__(self, *args, **kwargs) -> None:
            raise RuntimeError(
                "PySide6 is not available. The Everbloom SSH GUI needs a "
                "Linux desktop: pip install PySide6 (see requirements-gui.txt "
                "and docs). On Android/Termux use the TUI instead: "
                "'everbloom-ssh tui'."
            )


def run_gui(config: AppConfig | None = None, store: ProfileStore | None = None) -> int:
    """Launch the desktop GUI. Returns a process exit code."""
    if not QT_AVAILABLE:
        raise RuntimeError(
            f"PySide6 GUI unavailable ({_QT_IMPORT_ERROR}). "
            "This edition's GUI targets Ubuntu/Linux desktops: "
            "pip install -r requirements-gui.txt. "
            "On Termux/Android use the fully supported TUI/CLI: everbloom-ssh tui"
        )
    config = config or AppConfig.load()
    store = store or ProfileStore(config=config)
    app = QApplication(sys.argv)
    window = MainWindow(config, store)
    window.show()
    return app.exec()

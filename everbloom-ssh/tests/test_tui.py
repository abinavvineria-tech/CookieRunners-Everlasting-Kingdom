"""TUI mount test via Textual's pilot (no display required)."""
import asyncio

from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.ui.tui import EverbloomSSHApp


def test_tui_mounts_and_shows_profiles(config, store):
    config.ensure_dirs()
    store.add(ServerProfile(name="alpha", host="example.test", username="alice", auth_type="agent"))
    app = EverbloomSSHApp(config=config, store=store)

    async def exercise():
        async with app.run_test(size=(110, 35)) as pilot:
            await pilot.pause()
            status = app.query_one("#status")
            assert "Not connected" in str(status.render())
            detail = app.query_one("#profile-detail")
            assert "alpha" in str(detail.render())
            # Switch to the SFTP tab and back without crashing.
            tabs = app.query_one("TabbedContent")
            tabs.active = "tab-sftp"
            await pilot.pause()
            tabs.active = "tab-keys"
            await pilot.pause()
            assert app.query_one("#sftp-table") is not None
            assert app.query_one("#pubkey") is not None

    asyncio.run(exercise())


def test_tui_mounts_with_existing_history(config, store):
    """Regression: history rows must not crash on_mount.

    Columns must exist before _refresh_history add_row calls — with a
    seeded history file (the normal case after any real connection),
    mounting used to raise 'More values provided than there are columns'.
    """
    from everbloom_ssh.logging.history import HistoryStore, entry_for_profile
    from textual.widgets import DataTable

    config.ensure_dirs()
    profile = ServerProfile(name="this-termux", host="127.0.0.1", port=8022,
                            username="u0_a266", auth_type="agent")
    store.add(profile)
    history = HistoryStore(config.history_file)
    history.append(entry_for_profile(profile, "success", "SSH-2.0-OpenSSH_10.6", duration_s=0.1))
    history.append(entry_for_profile(profile, "disconnect", "session closed"))

    app = EverbloomSSHApp(config=config, store=store)

    async def exercise():
        async with app.run_test(size=(110, 35)) as pilot:
            await pilot.pause()
            table = app.query_one("#history-table", DataTable)
            assert table.row_count == 2
            assert len(table.ordered_columns) == 5
            # Refreshing again must stay clean (no duplicate columns).
            app._refresh_history()
            await pilot.pause()
            assert table.row_count == 2
            assert len(table.ordered_columns) == 5

    asyncio.run(exercise())

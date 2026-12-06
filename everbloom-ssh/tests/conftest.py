"""Shared pytest fixtures for Everbloom SSH tests."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from everbloom_ssh.core.config import AppConfig
from everbloom_ssh.profiles.store import ProfileStore


@pytest.fixture()
def config(tmp_path: Path) -> AppConfig:
    return AppConfig(root=tmp_path / "everbloom-home")


@pytest.fixture()
def store(config: AppConfig) -> ProfileStore:
    return ProfileStore(config=config)


@pytest.fixture()
def home_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point $EVERBLOOM_SSH_HOME at a temp dir for CLI-level tests."""
    home = tmp_path / "cli-home"
    monkeypatch.setenv("EVERBLOOM_SSH_HOME", str(home))
    return home

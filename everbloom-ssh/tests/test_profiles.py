"""Unit tests: profile model validation and the JSON store."""
import stat

import pytest

from everbloom_ssh.core.errors import (
    ProfileExistsError,
    ProfileNotFoundError,
    ValidationError,
)
from everbloom_ssh.profiles.models import ServerProfile
from everbloom_ssh.profiles.store import ProfileStore


def make_profile(name="alpha", **overrides):
    data = dict(name=name, host="example.test", username="alice",
                auth_type="agent")
    data.update(overrides)
    return ServerProfile(**data)


def test_profile_defaults_and_target():
    p = make_profile()
    assert p.port == 22
    assert p.target() == "alice@example.test:22"
    assert "password" not in p.to_dict()


@pytest.mark.parametrize("kwargs", [
    {"name": ""},
    {"name": "has space"},
    {"name": "-leading-dash"},
    {"host": ""},
    {"host": "https://example.test"},
    {"host": "bad host"},
    {"username": ""},
    {"username": "bad user"},
    {"port": 0},
    {"port": 70000},
    {"port": "not-a-number"},
    {"auth_type": "carrier-pigeon"},
    {"auth_type": "key"},  # key auth without a key path
])
def test_profile_validation_rejects_bad_input(kwargs):
    with pytest.raises(ValidationError):
        make_profile(**kwargs)


def test_profile_rejects_secret_fields_in_file(store: ProfileStore):
    payload = make_profile().to_dict() | {"password": "should-never-be-stored"}
    with pytest.raises(ValidationError):
        ServerProfile.from_dict(payload)


def test_store_crud_and_permissions(store: ProfileStore, config):
    p = make_profile()
    store.add(p)
    assert store.get("alpha") == p
    assert [x.name for x in store.list()] == ["alpha"]

    with pytest.raises(ProfileExistsError):
        store.add(p)

    store.update(make_profile(port=2222))
    assert store.get("alpha").port == 2222

    mode = stat.S_IMODE(config.profiles_file.stat().st_mode)
    assert mode == 0o600

    removed = store.remove("alpha")
    assert removed.name == "alpha"
    with pytest.raises(ProfileNotFoundError):
        store.get("alpha")


def test_store_home_env_roundtrip(tmp_path, monkeypatch):
    from everbloom_ssh.core.config import AppConfig

    home = tmp_path / "home"
    cfg = AppConfig(root=home)
    cfg.ensure_dirs()
    s = ProfileStore(config=cfg)
    s.add(make_profile(name="beta"))
    assert ProfileStore(path=cfg.profiles_file).get("beta").host == "example.test"

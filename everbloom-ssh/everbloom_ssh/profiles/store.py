"""Persistent profile store (JSON file, mode 0600, atomic writes)."""

from __future__ import annotations

from pathlib import Path

from everbloom_ssh.core.config import AppConfig, atomic_write_json, read_json
from everbloom_ssh.core.errors import (
    ConfigurationError,
    ProfileExistsError,
    ProfileNotFoundError,
)
from everbloom_ssh.profiles.models import ServerProfile


class ProfileStore:
    """Load/save :class:`ServerProfile` objects keyed by name."""

    def __init__(self, path: Path | None = None, config: AppConfig | None = None) -> None:
        if path is not None:
            self.path = Path(path)
        elif config is not None:
            self.path = config.profiles_file
        else:
            self.path = AppConfig().profiles_file

    # -- persistence -----------------------------------------------------
    def load(self) -> dict[str, ServerProfile]:
        data = read_json(self.path, {"profiles": []})
        if not isinstance(data, dict) or not isinstance(data.get("profiles"), list):
            raise ConfigurationError(f"{self.path} must contain an object with a 'profiles' list")
        profiles: dict[str, ServerProfile] = {}
        for entry in data["profiles"]:
            profile = ServerProfile.from_dict(entry)
            if profile.name in profiles:
                raise ConfigurationError(f"Duplicate profile name {profile.name!r} in {self.path}")
            profiles[profile.name] = profile
        return profiles

    def save(self, profiles: dict[str, ServerProfile]) -> None:
        payload = {
            "profiles": [profiles[name].to_dict() for name in sorted(profiles)],
        }
        atomic_write_json(self.path, payload)

    # -- CRUD -------------------------------------------------------------
    def list(self) -> list[ServerProfile]:
        return sorted(self.load().values(), key=lambda p: p.name)

    def get(self, name: str) -> ServerProfile:
        profiles = self.load()
        try:
            return profiles[name]
        except KeyError as exc:
            known = ", ".join(sorted(profiles)) or "(none)"
            raise ProfileNotFoundError(
                f"No profile named {name!r}. Known profiles: {known}"
            ) from exc

    def exists(self, name: str) -> bool:
        return name in self.load()

    def add(self, profile: ServerProfile, overwrite: bool = False) -> ServerProfile:
        profiles = self.load()
        if profile.name in profiles and not overwrite:
            raise ProfileExistsError(
                f"Profile {profile.name!r} already exists (use overwrite/edit to change it)"
            )
        profiles[profile.name] = profile
        self.save(profiles)
        return profile

    def update(self, profile: ServerProfile) -> ServerProfile:
        profiles = self.load()
        if profile.name not in profiles:
            raise ProfileNotFoundError(f"No profile named {profile.name!r}")
        profiles[profile.name] = profile
        self.save(profiles)
        return profile

    def remove(self, name: str) -> ServerProfile:
        profiles = self.load()
        if name not in profiles:
            raise ProfileNotFoundError(f"No profile named {name!r}")
        removed = profiles.pop(name)
        self.save(profiles)
        return removed

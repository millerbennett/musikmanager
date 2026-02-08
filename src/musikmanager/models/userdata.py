"""User data store — persists ratings, tags, and timestamps in a JSON sidecar.

This avoids writing to the audio files directly (which causes file-locking
issues when pygame has the file open for playback).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class UserDataStore:
    """Persist per-track user data (ratings, tags, timestamps) to a JSON file."""

    def __init__(self, filepath: Path) -> None:
        self.filepath = filepath
        self._data: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if self.filepath.exists():
            try:
                self._data = json.loads(self.filepath.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._data = {}

    def save(self) -> None:
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        self.filepath.write_text(
            json.dumps(self._data, indent=2, default=str),
            encoding="utf-8",
        )

    def _key(self, track_path: Path) -> str:
        return str(track_path.resolve())

    def get(self, track_path: Path) -> dict[str, Any]:
        return self._data.get(self._key(track_path), {})

    def set_rating(self, track_path: Path, rating: int) -> None:
        key = self._key(track_path)
        entry = self._data.setdefault(key, {})
        entry["rating"] = rating
        entry["last_tagged"] = datetime.now().isoformat()
        self.save()

    def set_tags(self, track_path: Path, tags: list[str]) -> None:
        key = self._key(track_path)
        entry = self._data.setdefault(key, {})
        entry["user_tags"] = tags
        entry["last_tagged"] = datetime.now().isoformat()
        self.save()

    def add_tag(self, track_path: Path, tag: str) -> None:
        key = self._key(track_path)
        entry = self._data.setdefault(key, {})
        tags = entry.get("user_tags", [])
        tag = tag.strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
            entry["user_tags"] = tags
            entry["last_tagged"] = datetime.now().isoformat()
            self.save()

    def remove_tag(self, track_path: Path, tag: str) -> None:
        key = self._key(track_path)
        entry = self._data.get(key, {})
        tags = entry.get("user_tags", [])
        tag = tag.strip().lower()
        if tag in tags:
            tags.remove(tag)
            entry["user_tags"] = tags
            self.save()

    def set_last_played(self, track_path: Path) -> None:
        key = self._key(track_path)
        entry = self._data.setdefault(key, {})
        entry["last_played"] = datetime.now().isoformat()
        self.save()

    def rename_path(self, old_path: Path, new_path: Path) -> None:
        """Move user data from old path to new path when a file is renamed."""
        old_key = self._key(old_path)
        new_key = self._key(new_path)
        if old_key in self._data:
            self._data[new_key] = self._data.pop(old_key)
            self.save()

    def apply_to_track(self, track) -> None:
        """Load persisted user data onto a Track object."""
        data = self.get(track.path)
        if not data:
            return
        track.rating = data.get("rating", track.rating)
        track.user_tags = data.get("user_tags", track.user_tags)
        if data.get("last_played"):
            track.last_played = datetime.fromisoformat(data["last_played"])
        if data.get("last_tagged"):
            track.last_tagged = datetime.fromisoformat(data["last_tagged"])

    @property
    def all_tags(self) -> set[str]:
        """Return the set of all user tags across all tracks."""
        tags: set[str] = set()
        for entry in self._data.values():
            for tag in entry.get("user_tags", []):
                tags.add(tag)
        return tags

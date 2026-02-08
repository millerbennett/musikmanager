"""User configuration management."""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _default_config_dir() -> Path:
    """Platform-appropriate config directory."""
    if platform.system() == "Windows":
        base = Path.home() / "AppData" / "Roaming"
    else:
        xdg = Path.home() / ".config"
        base = Path(xdg) if xdg.exists() else Path.home()
    return base / "musikmanager"


def _default_data_dir() -> Path:
    """Platform-appropriate data directory (for trash, logs, etc.)."""
    if platform.system() == "Windows":
        base = Path.home() / "AppData" / "Local"
    else:
        xdg = Path.home() / ".local" / "share"
        base = Path(xdg) if xdg.exists() else Path.home()
    return base / "musikmanager"


@dataclass
class Config:
    """Application configuration with sensible defaults."""

    music_dir: Path = field(default_factory=lambda: Path.home() / "Music")
    playlist_dir: Path = field(default_factory=lambda: _default_config_dir() / "playlists")
    trash_dir: Path = field(default_factory=lambda: _default_data_dir() / "trash")
    activity_log_path: Path = field(
        default_factory=lambda: _default_data_dir() / "activity.log"
    )

    # Playback
    volume: float = 0.8
    shuffle: bool = False
    repeat_mode: str = "off"  # "off", "one", "all"

    # File operations
    organize_pattern: str = "{artist}/{album}/{track_number:02d} - {title}"
    rename_pattern: str = "{track_number:02d} - {title}"

    # Trash
    trash_undo_seconds: int = 300  # 5 minutes to undo a trash operation

    @classmethod
    def load(cls, config_dir: Path | None = None) -> Config:
        config_dir = config_dir or _default_config_dir()
        config_file = config_dir / "config.json"

        if config_file.exists():
            data = json.loads(config_file.read_text(encoding="utf-8"))
            return cls._from_dict(data)
        return cls()

    def save(self, config_dir: Path | None = None) -> None:
        config_dir = config_dir or _default_config_dir()
        config_dir.mkdir(parents=True, exist_ok=True)
        config_file = config_dir / "config.json"
        config_file.write_text(
            json.dumps(self._to_dict(), indent=2),
            encoding="utf-8",
        )

    def _to_dict(self) -> dict[str, Any]:
        return {
            "music_dir": str(self.music_dir),
            "playlist_dir": str(self.playlist_dir),
            "trash_dir": str(self.trash_dir),
            "volume": self.volume,
            "shuffle": self.shuffle,
            "repeat_mode": self.repeat_mode,
            "organize_pattern": self.organize_pattern,
            "rename_pattern": self.rename_pattern,
            "trash_undo_seconds": self.trash_undo_seconds,
        }

    @classmethod
    def _from_dict(cls, data: dict[str, Any]) -> Config:
        return cls(
            music_dir=Path(data.get("music_dir", str(Path.home() / "Music"))),
            playlist_dir=Path(data.get("playlist_dir", str(_default_config_dir() / "playlists"))),
            trash_dir=Path(data.get("trash_dir", str(_default_data_dir() / "trash"))),
            volume=float(data.get("volume", 0.8)),
            shuffle=bool(data.get("shuffle", False)),
            repeat_mode=str(data.get("repeat_mode", "off")),
            organize_pattern=str(
                data.get("organize_pattern", "{artist}/{album}/{track_number:02d} - {title}")
            ),
            rename_pattern=str(data.get("rename_pattern", "{track_number:02d} - {title}")),
            trash_undo_seconds=int(data.get("trash_undo_seconds", 300)),
        )

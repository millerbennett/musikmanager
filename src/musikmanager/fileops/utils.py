"""File operation utilities — safe move, sanitize, conflict resolution."""

from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


# Characters illegal in filenames on Windows (and generally problematic)
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str) -> str:
    """Remove/replace characters illegal in filenames."""
    name = _ILLEGAL_CHARS.sub("_", name)
    # Collapse multiple underscores/spaces
    name = re.sub(r"_+", "_", name)
    name = name.strip(". _")
    return name or "untitled"


def resolve_conflict(dest: Path) -> Path:
    """If dest exists, append (2), (3), etc. until we find a free name."""
    if not dest.exists():
        return dest

    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    counter = 2

    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def safe_move(src: Path, dest: Path) -> Path:
    """Move a file, creating parent dirs and handling conflicts.

    Returns the actual destination path (may differ from `dest` if conflict resolved).
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = resolve_conflict(dest)
    shutil.move(str(src), str(dest))
    return dest


@dataclass
class TrashEntry:
    """Record of a trashed file for undo support."""

    original_path: Path
    trash_path: Path
    trashed_at: datetime
    undo_deadline: datetime  # After this time, undo is no longer available

    @property
    def can_undo(self) -> bool:
        return datetime.now() < self.undo_deadline


class TrashManager:
    """Soft-delete manager with time-limited undo."""

    def __init__(self, trash_dir: Path, undo_seconds: int = 300) -> None:
        self.trash_dir = trash_dir
        self.undo_seconds = undo_seconds
        self.entries: list[TrashEntry] = []

    def trash(self, filepath: Path) -> TrashEntry:
        """Move a file to the trash directory. Returns a TrashEntry for undo."""
        self.trash_dir.mkdir(parents=True, exist_ok=True)

        # Use timestamp to avoid collisions in trash
        timestamp = int(time.time() * 1000)
        trash_name = f"{timestamp}_{filepath.name}"
        trash_path = self.trash_dir / trash_name

        shutil.move(str(filepath), str(trash_path))

        now = datetime.now()
        from datetime import timedelta
        entry = TrashEntry(
            original_path=filepath,
            trash_path=trash_path,
            trashed_at=now,
            undo_deadline=now + timedelta(seconds=self.undo_seconds),
        )
        self.entries.append(entry)
        return entry

    def undo(self, entry: TrashEntry) -> bool:
        """Restore a trashed file to its original location.

        Returns True if successful, False if undo deadline passed or file missing.
        """
        if not entry.can_undo:
            return False
        if not entry.trash_path.exists():
            return False

        entry.original_path.parent.mkdir(parents=True, exist_ok=True)
        dest = resolve_conflict(entry.original_path)
        shutil.move(str(entry.trash_path), str(dest))
        self.entries.remove(entry)
        return True

    def undo_last(self) -> Optional[TrashEntry]:
        """Undo the most recent trash operation. Returns the entry if successful."""
        for entry in reversed(self.entries):
            if entry.can_undo:
                if self.undo(entry):
                    return entry
        return None

    @property
    def undoable_entries(self) -> list[TrashEntry]:
        """Return entries that can still be undone."""
        return [e for e in self.entries if e.can_undo]

    def cleanup_expired(self) -> int:
        """Permanently delete files whose undo window has expired. Returns count deleted."""
        count = 0
        remaining = []
        for entry in self.entries:
            if not entry.can_undo and entry.trash_path.exists():
                entry.trash_path.unlink()
                count += 1
            elif entry.can_undo:
                remaining.append(entry)
        self.entries = remaining
        return count

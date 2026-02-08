"""Activity tracking — diff-style change log for the session."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


@dataclass
class ActivityEntry:
    """A single recorded action (tag edit, rename, organize, trash, etc.)."""

    timestamp: datetime
    action: str  # "tag_edit" | "rename" | "organize" | "trash" | "restore" | "playlist_save"
    track_path: Path
    changes: dict[str, Any] = field(default_factory=dict)
    # For tag_edit: {"artist": ("Old", "New"), "genre": ("", "Rock")}
    # For rename/organize: {"old_path": str, "new_path": str}
    # For trash: {"trashed_to": str}
    summary: str = ""

    def to_dict(self) -> dict:
        d = {
            "timestamp": self.timestamp.isoformat(),
            "action": self.action,
            "track_path": str(self.track_path),
            "changes": {},
            "summary": self.summary,
        }
        for k, v in self.changes.items():
            if isinstance(v, tuple):
                d["changes"][k] = list(v)
            elif isinstance(v, Path):
                d["changes"][k] = str(v)
            else:
                d["changes"][k] = v
        return d

    @classmethod
    def from_dict(cls, data: dict) -> ActivityEntry:
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            action=data["action"],
            track_path=Path(data["track_path"]),
            changes=data.get("changes", {}),
            summary=data.get("summary", ""),
        )

    def format_diff(self) -> str:
        """Format this entry as a human-readable diff string."""
        lines = [
            f"-- {self.action.replace('_', ' ').title()} -- "
            f"{self.timestamp.strftime('%I:%M %p')} "
            + "-" * 30,
        ]

        if self.action == "tag_edit":
            lines.append(f"  {self.track_path.name}")
            for field_name, change in self.changes.items():
                if isinstance(change, (list, tuple)) and len(change) == 2:
                    old, new = change
                    lines.append(f'  {field_name}:  "{old}"  ->  "{new}"')
        elif self.action in ("rename", "organize"):
            old = self.changes.get("old_path", "?")
            new = self.changes.get("new_path", "?")
            lines.append(f"  - {old}")
            lines.append(f"  + {new}")
        elif self.action == "trash":
            lines.append(f"  Trashed: {self.track_path.name}")
        elif self.action == "restore":
            lines.append(f"  Restored: {self.track_path.name}")
        else:
            lines.append(f"  {self.summary}")

        return "\n".join(lines)


class ActivityLog:
    """Session activity log with persistence."""

    def __init__(self, log_path: Optional[Path] = None):
        self.entries: list[ActivityEntry] = []
        self.log_path = log_path

    def record(self, entry: ActivityEntry) -> None:
        self.entries.append(entry)
        if self.log_path:
            self._append_to_file(entry)

    def record_tag_edit(
        self,
        track_path: Path,
        changes: dict[str, tuple[str, str]],
    ) -> ActivityEntry:
        """Convenience: record a tag edit with old->new values."""
        n_changes = len(changes)
        entry = ActivityEntry(
            timestamp=datetime.now(),
            action="tag_edit",
            track_path=track_path,
            changes=changes,
            summary=f"{n_changes} field{'s' if n_changes != 1 else ''} updated",
        )
        self.record(entry)
        return entry

    def record_file_move(
        self,
        old_path: Path,
        new_path: Path,
        action: str = "organize",
    ) -> ActivityEntry:
        entry = ActivityEntry(
            timestamp=datetime.now(),
            action=action,
            track_path=new_path,
            changes={"old_path": str(old_path), "new_path": str(new_path)},
            summary=f"{old_path.name} -> {new_path.name}",
        )
        self.record(entry)
        return entry

    def record_trash(self, track_path: Path, trash_path: Path) -> ActivityEntry:
        entry = ActivityEntry(
            timestamp=datetime.now(),
            action="trash",
            track_path=track_path,
            changes={"trashed_to": str(trash_path)},
            summary=f"Trashed {track_path.name}",
        )
        self.record(entry)
        return entry

    def record_restore(self, track_path: Path) -> ActivityEntry:
        entry = ActivityEntry(
            timestamp=datetime.now(),
            action="restore",
            track_path=track_path,
            summary=f"Restored {track_path.name}",
        )
        self.record(entry)
        return entry

    def session_summary(self) -> dict[str, Any]:
        """Generate a session summary with counts and affected directories."""
        counts: dict[str, int] = defaultdict(int)
        dirs_affected: dict[str, int] = defaultdict(int)

        for entry in self.entries:
            counts[entry.action] += 1
            parent = str(entry.track_path.parent)
            dirs_affected[parent] += 1

        return {
            "total_actions": len(self.entries),
            "counts": dict(counts),
            "directories_affected": dict(
                sorted(dirs_affected.items(), key=lambda x: -x[1])
            ),
        }

    def format_session_summary(self) -> str:
        """Format a human-readable session summary."""
        summary = self.session_summary()
        if not summary["total_actions"]:
            return "No changes this session."

        lines = ["Session Summary", "-" * 40]
        action_labels = {
            "tag_edit": "Tags edited",
            "rename": "Files renamed",
            "organize": "Files organized",
            "trash": "Files trashed",
            "restore": "Files restored",
            "playlist_save": "Playlists saved",
        }
        for action, count in summary["counts"].items():
            label = action_labels.get(action, action)
            lines.append(f"  {label}: {count}")

        lines.append("")
        lines.append("Directories affected:")
        for dir_path, count in summary["directories_affected"].items():
            lines.append(f"  {dir_path}  ({count} changes)")

        return "\n".join(lines)

    def _append_to_file(self, entry: ActivityEntry) -> None:
        """Append a single entry as NDJSON."""
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry.to_dict()) + "\n")

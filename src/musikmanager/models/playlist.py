"""Playlist model with M3U serialization."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from musikmanager.models.track import Track


@dataclass
class Playlist:
    """An ordered collection of tracks, serializable to M3U."""

    name: str
    path: Optional[Path] = None
    tracks: list[Track] = field(default_factory=list)

    def add_track(self, track: Track) -> None:
        self.tracks.append(track)

    def add_tracks(self, tracks: list[Track]) -> None:
        self.tracks.extend(tracks)

    def remove_track(self, index: int) -> Track:
        return self.tracks.pop(index)

    def move_track(self, from_idx: int, to_idx: int) -> None:
        track = self.tracks.pop(from_idx)
        self.tracks.insert(to_idx, track)

    def clear(self) -> None:
        self.tracks.clear()

    @property
    def total_duration(self) -> float:
        return sum(t.duration_seconds for t in self.tracks)

    @property
    def total_duration_display(self) -> str:
        total = int(self.total_duration)
        hours, remainder = divmod(total, 3600)
        mins, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}h {mins}m"
        return f"{mins}m {secs}s"

    def save_m3u(self, filepath: Path | None = None) -> Path:
        """Write playlist to an M3U file.

        Returns the path written to.
        """
        dest = filepath or self.path
        if dest is None:
            raise ValueError("No filepath specified and playlist has no saved path")

        lines = ["#EXTM3U", f"#PLAYLIST:{self.name}"]
        for track in self.tracks:
            duration = int(track.duration_seconds)
            display = f"{track.display_artist} - {track.display_title}"
            lines.append(f"#EXTINF:{duration},{display}")
            lines.append(str(track.path))

        dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.path = dest
        return dest

    @classmethod
    def load_m3u(cls, filepath: Path) -> Playlist:
        """Parse an M3U file into a Playlist.

        Creates Track stubs with paths only — tags should be loaded separately.
        """
        name = filepath.stem
        tracks: list[Track] = []
        content = filepath.read_text(encoding="utf-8", errors="replace")

        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                if line.startswith("#PLAYLIST:"):
                    name = line[len("#PLAYLIST:"):]
                continue

            # It's a file path
            track_path = Path(line)
            if not track_path.is_absolute():
                track_path = filepath.parent / track_path

            tracks.append(Track(path=track_path))

        return cls(name=name, path=filepath, tracks=tracks)

    @staticmethod
    def update_path_in_all(playlist_dir: Path, old_path: Path, new_path: Path) -> int:
        """Rewrite every .m3u in *playlist_dir* that references *old_path*.

        Returns the number of playlist files that were updated.
        """
        if not playlist_dir or not playlist_dir.exists():
            return 0

        old_str = str(old_path)
        new_str = str(new_path)
        updated = 0

        for m3u in playlist_dir.glob("*.m3u"):
            try:
                content = m3u.read_text(encoding="utf-8", errors="replace")
                if old_str not in content:
                    continue
                content = content.replace(old_str, new_str)
                m3u.write_text(content, encoding="utf-8")
                updated += 1
            except Exception:
                continue

        return updated

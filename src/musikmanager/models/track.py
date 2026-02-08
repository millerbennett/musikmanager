"""Track model — represents a single audio file with its metadata."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Track:
    """Represents a single audio file with its metadata."""

    path: Path
    title: str = ""
    artist: str = ""
    album: str = ""
    album_artist: str = ""
    genre: str = ""
    track_number: Optional[int] = None
    track_total: Optional[int] = None
    disc_number: Optional[int] = None
    year: Optional[int] = None
    duration_seconds: float = 0.0
    bitrate: Optional[int] = None
    sample_rate: Optional[int] = None
    file_size: int = 0

    # Rating: 0 = unrated, 1/2/3 = thumbs up levels
    rating: int = 0

    # User tags (free-form labels like "chill", "workout", "90s")
    user_tags: list[str] = field(default_factory=list)

    # Playlists this track belongs to (populated at runtime)
    playlists: list[str] = field(default_factory=list)

    # Timestamps for ephemeral smart tags
    last_played: Optional[datetime] = field(default=None, repr=False)
    last_tagged: Optional[datetime] = field(default=None, repr=False)
    added_at: Optional[datetime] = field(default=None, repr=False)

    @property
    def display_title(self) -> str:
        """Human-readable title, falling back to filename stem."""
        return self.title or self.path.stem

    @property
    def display_artist(self) -> str:
        return self.artist or "Unknown Artist"

    @property
    def display_album(self) -> str:
        return self.album or "Unknown Album"

    @property
    def duration_display(self) -> str:
        """Format duration as M:SS or H:MM:SS."""
        total = int(self.duration_seconds)
        mins, secs = divmod(total, 60)
        hours, mins = divmod(mins, 60)
        if hours:
            return f"{hours}:{mins:02d}:{secs:02d}"
        return f"{mins}:{secs:02d}"

    @property
    def extension(self) -> str:
        return self.path.suffix.lower()

    def format_filename(self, pattern: str) -> str:
        """Apply a naming pattern using tag values.

        Example patterns:
            "{artist} - {title}"
            "{track_number:02d} - {title}"
            "{artist}/{album}/{track_number:02d} - {title}"
        """
        return pattern.format(
            title=self.title or "Unknown",
            artist=self.artist or "Unknown Artist",
            album=self.album or "Unknown Album",
            album_artist=self.album_artist or self.artist or "Unknown Artist",
            genre=self.genre or "Unknown Genre",
            track_number=self.track_number or 0,
            disc_number=self.disc_number or 1,
            year=self.year or "0000",
        )

    def add_tag(self, tag: str) -> bool:
        """Add a user tag. Returns True if tag was new."""
        tag = tag.strip().lower()
        if tag and tag not in self.user_tags:
            self.user_tags.append(tag)
            return True
        return False

    def remove_tag(self, tag: str) -> bool:
        """Remove a user tag. Returns True if tag existed."""
        tag = tag.strip().lower()
        if tag in self.user_tags:
            self.user_tags.remove(tag)
            return True
        return False

    @property
    def tags_display(self) -> str:
        """Comma-separated tag string."""
        return ", ".join(self.user_tags) if self.user_tags else ""

    @property
    def playlists_display(self) -> str:
        """Comma-separated playlist names."""
        return ", ".join(self.playlists) if self.playlists else ""

    def matches_search(self, query: str) -> bool:
        """Case-insensitive substring match across key fields."""
        q = query.lower()
        return (
            q in self.display_title.lower()
            or q in self.artist.lower()
            or q in self.album.lower()
            or q in self.genre.lower()
            or q in self.path.name.lower()
            or any(q in t for t in self.user_tags)
        )

    def to_dict(self) -> dict:
        """Serialize to a dict for JSON storage."""
        return {
            "path": str(self.path),
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "album_artist": self.album_artist,
            "genre": self.genre,
            "track_number": self.track_number,
            "track_total": self.track_total,
            "disc_number": self.disc_number,
            "year": self.year,
            "duration_seconds": self.duration_seconds,
            "bitrate": self.bitrate,
            "sample_rate": self.sample_rate,
            "file_size": self.file_size,
            "last_played": self.last_played.isoformat() if self.last_played else None,
            "last_tagged": self.last_tagged.isoformat() if self.last_tagged else None,
            "added_at": self.added_at.isoformat() if self.added_at else None,
            "rating": self.rating,
            "user_tags": self.user_tags,
        }

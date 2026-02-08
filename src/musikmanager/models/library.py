"""Library index and TagIndex for autocomplete."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from musikmanager.models.track import Track

AUDIO_EXTENSIONS = {".mp3", ".flac", ".ogg", ".m4a", ".aiff", ".wav", ".wma", ".opus"}


@dataclass
class TagIndex:
    """Maintains sets of known tag values for autocomplete."""

    artists: set[str] = field(default_factory=set)
    albums: set[str] = field(default_factory=set)
    genres: set[str] = field(default_factory=set)
    album_artists: set[str] = field(default_factory=set)

    def update_from_track(self, track: Track) -> None:
        if track.artist:
            self.artists.add(track.artist)
        if track.album:
            self.albums.add(track.album)
        if track.genre:
            self.genres.add(track.genre)
        if track.album_artist:
            self.album_artists.add(track.album_artist)

    def completions_for(self, field_name: str, prefix: str) -> list[str]:
        """Return sorted completions matching a prefix (case-insensitive)."""
        source = getattr(self, field_name + "s", set())
        if not prefix:
            return sorted(source)
        prefix_lower = prefix.lower()
        matches = [v for v in source if v.lower().startswith(prefix_lower)]
        return sorted(matches)


@dataclass
class Library:
    """Index of all known tracks in a root directory."""

    root: Path
    tracks: list[Track] = field(default_factory=list)
    tag_index: TagIndex = field(default_factory=TagIndex)
    _index_by_path: dict[Path, Track] = field(default_factory=dict, repr=False)

    def add_track(self, track: Track) -> None:
        self.tracks.append(track)
        self._index_by_path[track.path] = track
        self.tag_index.update_from_track(track)

    def get_by_path(self, path: Path) -> Optional[Track]:
        return self._index_by_path.get(path)

    def update_track(self, track: Track) -> None:
        """Update a track in the index after tag edits."""
        self._index_by_path[track.path] = track
        self.tag_index.update_from_track(track)

    def remove_track(self, track: Track) -> None:
        """Remove a track from the library."""
        self.tracks = [t for t in self.tracks if t.path != track.path]
        self._index_by_path.pop(track.path, None)

    def update_track_path(self, old_path: Path, track: Track) -> None:
        """Update a track's path in the library index after rename."""
        # Remove old path reference
        self._index_by_path.pop(old_path, None)
        # Update in tracks list
        for i, t in enumerate(self.tracks):
            if t.path == old_path or t.path == track.path:
                self.tracks[i] = track
                break
        # Add new path reference
        self._index_by_path[track.path] = track
        self.tag_index.update_from_track(track)

    async def scan(
        self,
        progress_callback: Optional[Callable] = None,
    ) -> None:
        """Walk root directory, read tags, populate tracks list.

        The actual tag reading is done via tags.scanner to avoid circular imports.
        This method is called by the app after importing the scanner.
        """
        from musikmanager.tags.scanner import scan_directory

        self.tracks.clear()
        self._index_by_path.clear()
        self.tag_index = TagIndex()

        scanned = await scan_directory(self.root, progress_callback)
        # Sort by file creation date (newest first)
        scanned.sort(key=lambda t: t.added_at or datetime.min)
        for track in scanned:
            self.add_track(track)

    def index_playlists(self, playlist_dir: Path) -> None:
        """Scan playlist files and populate track.playlists field.
        
        Creates a reverse index from track path to playlist names.
        """
        from musikmanager.models.playlist import Playlist
        
        if not playlist_dir or not playlist_dir.exists():
            return
        
        # Build path -> playlist names mapping
        path_to_playlists: dict[Path, list[str]] = {}
        
        for m3u_path in playlist_dir.glob("*.m3u"):
            try:
                pl = Playlist.load_m3u(m3u_path)
                for track in pl.tracks:
                    # Normalize path for comparison
                    track_path = track.path.resolve() if track.path.exists() else track.path
                    if track_path not in path_to_playlists:
                        path_to_playlists[track_path] = []
                    if pl.name not in path_to_playlists[track_path]:
                        path_to_playlists[track_path].append(pl.name)
            except Exception:
                continue
        
        # Apply to library tracks
        for track in self.tracks:
            track_path = track.path.resolve() if track.path.exists() else track.path
            track.playlists = path_to_playlists.get(track_path, [])

    def search(self, query: str) -> list[Track]:
        """Case-insensitive substring search across key fields."""
        if not query:
            return list(self.tracks)
        return [t for t in self.tracks if t.matches_search(query)]

    def filter_by(
        self,
        artist: str | None = None,
        album: str | None = None,
        genre: str | None = None,
    ) -> list[Track]:
        results = self.tracks
        if artist:
            results = [t for t in results if t.artist.lower() == artist.lower()]
        if album:
            results = [t for t in results if t.album.lower() == album.lower()]
        if genre:
            results = [t for t in results if t.genre.lower() == genre.lower()]
        return results

    # --- Ephemeral smart tags ---

    def get_smart_playlist(self, tag: str) -> list[Track]:
        """Return tracks matching an ephemeral smart tag.

        Supported tags:
            "today"       — anything played or tagged today
            "this_week"   — anything played or tagged in the last 7 days
            "recently_added" — added in the last 7 days
            "recently_played" — played in the last 24 hours
            "untagged"    — tracks missing artist or title tags
        """
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - timedelta(days=7)
        day_ago = now - timedelta(hours=24)

        if tag == "today":
            return [
                t for t in self.tracks
                if (t.last_played and t.last_played >= today_start)
                or (t.last_tagged and t.last_tagged >= today_start)
            ]
        elif tag == "this_week":
            return [
                t for t in self.tracks
                if (t.last_played and t.last_played >= week_ago)
                or (t.last_tagged and t.last_tagged >= week_ago)
            ]
        elif tag == "recently_added":
            return [
                t for t in self.tracks
                if t.added_at and t.added_at >= week_ago
            ]
        elif tag == "recently_played":
            return [
                t for t in self.tracks
                if t.last_played and t.last_played >= day_ago
            ]
        elif tag == "untagged":
            return [
                t for t in self.tracks
                if not t.title or not t.artist
            ]
        elif tag == "top_rated":
            return sorted(
                [t for t in self.tracks if t.rating == 3],
                key=lambda t: t.last_played or datetime.min,
                reverse=True,
            )
        elif tag == "liked":
            return sorted(
                [t for t in self.tracks if t.rating >= 2],
                key=lambda t: t.rating,
                reverse=True,
            )
        elif tag == "rated":
            return sorted(
                [t for t in self.tracks if t.rating > 0],
                key=lambda t: t.rating,
                reverse=True,
            )
        elif tag == "unrated":
            return [t for t in self.tracks if t.rating == 0]
        elif tag == "needs_attention":
            # Played but never rated or tagged — the running "todo" list
            return [
                t for t in self.tracks
                if t.last_played is not None
                and t.rating == 0
                and t.last_tagged is None
            ]
        return []

    @property
    def smart_tags(self) -> list[str]:
        """Available smart tag names."""
        return [
            "today", "this_week", "recently_added", "recently_played",
            "needs_attention", "untagged", "top_rated", "liked", "rated", "unrated",
        ]

    def tracks_in_directory(self, directory: Path) -> list[Track]:
        """Return all tracks within a specific directory (non-recursive)."""
        return [t for t in self.tracks if t.path.parent == directory]

    def tracks_under_directory(self, directory: Path) -> list[Track]:
        """Return all tracks under a directory (recursive)."""
        return [t for t in self.tracks if directory in t.path.parents or t.path.parent == directory]

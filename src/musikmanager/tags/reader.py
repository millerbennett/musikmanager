"""Read audio metadata from files using mutagen."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from mutagen import File as MutagenFile
from mutagen.easyid3 import EasyID3
from mutagen.mp3 import MP3


def _first(val: Any) -> str:
    """Extract first value from a mutagen tag list, or empty string."""
    if val is None:
        return ""
    if isinstance(val, list):
        return str(val[0]) if val else ""
    return str(val)


def _parse_int(val: str) -> Optional[int]:
    """Parse an integer from a tag string like '3' or '3/12'."""
    if not val:
        return None
    try:
        # Handle "3/12" format (track/total)
        return int(val.split("/")[0])
    except (ValueError, IndexError):
        return None


def _parse_total(val: str) -> Optional[int]:
    """Parse total from a tag string like '3/12'."""
    if not val or "/" not in val:
        return None
    try:
        return int(val.split("/")[1])
    except (ValueError, IndexError):
        return None


def _parse_year(val: str) -> Optional[int]:
    """Parse year from a date tag string."""
    if not val:
        return None
    try:
        # Handle full dates like "2024-01-15" or just "2024"
        return int(val[:4])
    except (ValueError, IndexError):
        return None


def read_tags(filepath: Path) -> dict[str, Any]:
    """Read metadata tags from an audio file.

    Returns a flat dict suitable for constructing a Track.
    Works with MP3, FLAC, OGG, M4A, and other mutagen-supported formats.
    """
    try:
        audio = MutagenFile(str(filepath), easy=True)
        if audio is None:
            return _fallback_tags(filepath)

        track_num_raw = _first(audio.get("tracknumber"))

        tags: dict[str, Any] = {
            "title": _first(audio.get("title")),
            "artist": _first(audio.get("artist")),
            "album": _first(audio.get("album")),
            "album_artist": _first(audio.get("albumartist")),
            "genre": _first(audio.get("genre")),
            "track_number": _parse_int(track_num_raw),
            "track_total": _parse_total(track_num_raw),
            "disc_number": _parse_int(_first(audio.get("discnumber"))),
            "year": _parse_year(_first(audio.get("date"))),
            "duration_seconds": audio.info.length if audio.info else 0.0,
            "bitrate": getattr(audio.info, "bitrate", None),
            "sample_rate": getattr(audio.info, "sample_rate", None),
        }
        return tags
    except Exception:
        return _fallback_tags(filepath)


def _fallback_tags(filepath: Path) -> dict[str, Any]:
    """Return minimal tags when mutagen can't read the file."""
    return {
        "title": "",
        "artist": "",
        "album": "",
        "album_artist": "",
        "genre": "",
        "track_number": None,
        "track_total": None,
        "disc_number": None,
        "year": None,
        "duration_seconds": 0.0,
        "bitrate": None,
        "sample_rate": None,
    }

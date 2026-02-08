"""Write/update audio metadata tags using mutagen."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mutagen import File as MutagenFile
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3NoHeaderError
from mutagen.mp3 import MP3


# Mapping from our field names to mutagen EasyID3/easy tag keys
_FIELD_TO_TAG = {
    "title": "title",
    "artist": "artist",
    "album": "album",
    "album_artist": "albumartist",
    "genre": "genre",
    "track_number": "tracknumber",
    "disc_number": "discnumber",
    "year": "date",
}


def write_tags(filepath: Path, tags: dict[str, Any]) -> dict[str, tuple[str, str]]:
    """Write/update tags on an audio file.

    Args:
        filepath: Path to the audio file.
        tags: Dict of field_name -> new_value to write.

    Returns:
        Dict of field_name -> (old_value, new_value) for fields that actually changed.
    """
    audio = MutagenFile(str(filepath), easy=True)
    if audio is None:
        # Try to create ID3 tags for MP3 files that have none
        if filepath.suffix.lower() == ".mp3":
            audio = MP3(str(filepath))
            audio.add_tags()
            audio.save()
            audio = MutagenFile(str(filepath), easy=True)
        if audio is None:
            raise ValueError(f"Cannot read or create tags for: {filepath}")

    changes: dict[str, tuple[str, str]] = {}

    for field_name, new_value in tags.items():
        tag_key = _FIELD_TO_TAG.get(field_name)
        if tag_key is None:
            continue

        # Get old value
        old_raw = audio.get(tag_key)
        old_value = str(old_raw[0]) if old_raw else ""

        # Format new value
        if new_value is None:
            new_str = ""
        elif field_name == "track_number" and isinstance(new_value, int):
            new_str = str(new_value)
        elif field_name == "disc_number" and isinstance(new_value, int):
            new_str = str(new_value)
        elif field_name == "year" and isinstance(new_value, int):
            new_str = str(new_value)
        else:
            new_str = str(new_value)

        if old_value != new_str:
            if new_str:
                audio[tag_key] = new_str
            elif tag_key in audio:
                del audio[tag_key]
            changes[field_name] = (old_value, new_str)

    if changes:
        audio.save()

    return changes

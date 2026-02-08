"""Async directory scanner — reads tags from all audio files in a tree."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from musikmanager.models.library import AUDIO_EXTENSIONS
from musikmanager.models.track import Track
from musikmanager.tags.reader import read_tags


def _scan_file(filepath: Path) -> Optional[Track]:
    """Read tags from a single file and return a Track (blocking)."""
    try:
        tags = read_tags(filepath)
        stat = filepath.stat()
        # st_ctime is file creation time on Windows, metadata change time on Unix
        created = datetime.fromtimestamp(stat.st_ctime)
        return Track(
            path=filepath,
            file_size=stat.st_size,
            added_at=created,
            **tags,
        )
    except Exception:
        # Skip unreadable files
        return None


def scan_single_file(filepath: Path) -> Optional[Track]:
    """Scan a single audio file and return a Track object."""
    return _scan_file(filepath)


async def scan_directory(
    root: Path,
    progress_callback: Optional[Callable] = None,
) -> list[Track]:
    """Recursively scan a directory for audio files and read their tags.

    Args:
        root: Root directory to scan.
        progress_callback: Optional async callable(current, total, track) for progress updates.

    Returns:
        List of Track objects with metadata populated.
    """
    # Collect all audio files first
    audio_files: list[Path] = []
    try:
        for filepath in sorted(root.rglob("*")):
            if filepath.is_file() and filepath.suffix.lower() in AUDIO_EXTENSIONS:
                audio_files.append(filepath)
    except PermissionError:
        pass

    total = len(audio_files)
    tracks: list[Track] = []

    for i, filepath in enumerate(audio_files):
        # Run blocking I/O in thread pool
        track = await asyncio.to_thread(_scan_file, filepath)
        if track is not None:
            tracks.append(track)
            if progress_callback:
                await progress_callback(i + 1, total, track)

    return tracks


def scan_directory_sync(root: Path) -> list[Track]:
    """Synchronous version for use outside async contexts."""
    audio_files: list[Path] = []
    try:
        for filepath in sorted(root.rglob("*")):
            if filepath.is_file() and filepath.suffix.lower() in AUDIO_EXTENSIONS:
                audio_files.append(filepath)
    except PermissionError:
        pass

    tracks: list[Track] = []
    for filepath in audio_files:
        track = _scan_file(filepath)
        if track is not None:
            tracks.append(track)

    return tracks

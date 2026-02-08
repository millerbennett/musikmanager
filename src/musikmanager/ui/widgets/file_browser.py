"""Filtered directory tree showing only directories and audio files."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from textual.widgets import DirectoryTree

from musikmanager.models.library import AUDIO_EXTENSIONS


class MusicDirectoryTree(DirectoryTree):
    """DirectoryTree filtered to show only directories and audio files."""

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return [
            p for p in paths
            if p.is_dir() or p.suffix.lower() in AUDIO_EXTENSIONS
        ]

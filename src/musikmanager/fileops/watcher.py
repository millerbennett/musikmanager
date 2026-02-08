"""File watcher — monitors music directory for new files."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

# Audio extensions to watch for
AUDIO_EXTENSIONS = {".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".wma"}


class MusicFileHandler(FileSystemEventHandler):
    """Handle file system events for music files."""

    def __init__(self, on_new_file: Callable[[Path], None]) -> None:
        super().__init__()
        self._on_new_file = on_new_file

    def on_created(self, event: FileCreatedEvent) -> None:
        if event.is_directory:
            return
        
        path = Path(event.src_path)
        if path.suffix.lower() in AUDIO_EXTENSIONS:
            self._on_new_file(path)


class FileWatcher:
    """Watch a directory for new music files."""

    def __init__(
        self,
        watch_path: Path,
        on_new_file: Callable[[Path], None],
    ) -> None:
        self._watch_path = watch_path
        self._on_new_file = on_new_file
        self._observer: Optional[Observer] = None
        self._running = False

    def start(self) -> None:
        """Start watching the directory in a background thread."""
        if self._running:
            return

        handler = MusicFileHandler(self._on_new_file)
        self._observer = Observer()
        self._observer.schedule(handler, str(self._watch_path), recursive=True)
        self._observer.start()
        self._running = True

    def stop(self) -> None:
        """Stop watching."""
        if self._observer and self._running:
            self._observer.stop()
            self._observer.join(timeout=2)
            self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

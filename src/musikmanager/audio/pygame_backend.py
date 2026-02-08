"""Audio backend using pygame.mixer for cross-platform MP3 playback."""

from __future__ import annotations

import time
from pathlib import Path

import pygame


class PygameBackend:
    """Audio backend wrapping pygame.mixer.music."""

    def __init__(self) -> None:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
        self._volume: float = 0.8
        self._loaded = False
        self._playing = False
        self._paused = False
        self._duration: float = 0.0
        self._start_time: float = 0.0
        self._start_pos: float = 0.0
        self._filepath: Path | None = None

    def load(self, filepath: Path) -> None:
        self.stop()
        pygame.mixer.music.load(str(filepath))
        self._filepath = filepath
        self._loaded = True
        self._duration = self._read_duration(filepath)
        pygame.mixer.music.set_volume(self._volume)

    def _read_duration(self, filepath: Path) -> float:
        """Read duration using mutagen (more accurate than pygame)."""
        try:
            from mutagen import File as MutagenFile
            audio = MutagenFile(str(filepath))
            if audio and audio.info:
                return audio.info.length
        except Exception:
            pass
        return 0.0

    def play(self) -> None:
        if self._loaded:
            pygame.mixer.music.play()
            self._playing = True
            self._paused = False
            self._start_time = time.monotonic()
            self._start_pos = 0.0

    def pause(self) -> None:
        if self._playing and not self._paused:
            pygame.mixer.music.pause()
            self._paused = True
            # Record position at pause
            self._start_pos = self.position

    def resume(self) -> None:
        if self._paused:
            pygame.mixer.music.unpause()
            self._paused = False
            self._start_time = time.monotonic()

    def stop(self) -> None:
        pygame.mixer.music.stop()
        self._playing = False
        self._paused = False
        self._start_pos = 0.0

    def unload(self) -> None:
        """Stop playback and release the file handle."""
        self.stop()
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
        self._loaded = False
        self._filepath = None

    def seek(self, position_seconds: float) -> None:
        if self._loaded:
            position_seconds = max(0.0, min(position_seconds, self._duration))
            pygame.mixer.music.stop()
            pygame.mixer.music.play(start=position_seconds)
            self._playing = True
            self._paused = False
            self._start_time = time.monotonic()
            self._start_pos = position_seconds

    def set_volume(self, level: float) -> None:
        self._volume = max(0.0, min(1.0, level))
        pygame.mixer.music.set_volume(self._volume)

    @property
    def position(self) -> float:
        if not self._playing:
            return self._start_pos
        if self._paused:
            return self._start_pos
        elapsed = time.monotonic() - self._start_time
        return min(self._start_pos + elapsed, self._duration)

    @property
    def duration(self) -> float:
        return self._duration

    @property
    def is_playing(self) -> bool:
        return self._playing and not self._paused and pygame.mixer.music.get_busy()

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def volume(self) -> float:
        return self._volume

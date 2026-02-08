"""AudioBackend protocol — abstract interface for audio playback engines."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class AudioBackend(Protocol):
    """Abstract interface for audio playback.

    Any class implementing these methods/properties satisfies the protocol.
    """

    def load(self, filepath: Path) -> None:
        """Load an audio file for playback."""
        ...

    def play(self) -> None:
        """Start playback of the loaded file."""
        ...

    def pause(self) -> None:
        """Pause playback."""
        ...

    def resume(self) -> None:
        """Resume paused playback."""
        ...

    def stop(self) -> None:
        """Stop playback completely."""
        ...

    def unload(self) -> None:
        """Stop playback and release the file handle."""
        ...

    def seek(self, position_seconds: float) -> None:
        """Seek to a position in seconds."""
        ...

    def set_volume(self, level: float) -> None:
        """Set volume level (0.0 to 1.0)."""
        ...

    @property
    def position(self) -> float:
        """Current playback position in seconds."""
        ...

    @property
    def duration(self) -> float:
        """Total duration of the loaded file in seconds."""
        ...

    @property
    def is_playing(self) -> bool:
        """Whether audio is currently playing (not paused, not stopped)."""
        ...

    @property
    def is_paused(self) -> bool:
        """Whether playback is paused."""
        ...

    @property
    def volume(self) -> float:
        """Current volume level (0.0 to 1.0)."""
        ...

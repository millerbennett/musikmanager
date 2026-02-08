"""Audio backend using just_playback (miniaudio-based)."""

from __future__ import annotations

from pathlib import Path

from just_playback import Playback


class JustPlaybackBackend:
    """Audio backend wrapping the just_playback library."""

    def __init__(self) -> None:
        self._pb = Playback()
        self._volume: float = 0.8
        self._loaded = False

    def load(self, filepath: Path) -> None:
        self._pb.load_file(str(filepath))
        self._pb.set_volume(self._volume)
        self._loaded = True

    def play(self) -> None:
        if self._loaded:
            self._pb.play()

    def pause(self) -> None:
        if self._pb.active:
            self._pb.pause()

    def resume(self) -> None:
        if self._pb.paused:
            self._pb.resume()

    def stop(self) -> None:
        self._pb.stop()

    def seek(self, position_seconds: float) -> None:
        if self._loaded:
            self._pb.seek(position_seconds)

    def set_volume(self, level: float) -> None:
        self._volume = max(0.0, min(1.0, level))
        self._pb.set_volume(self._volume)

    @property
    def position(self) -> float:
        return self._pb.curr_pos if self._loaded else 0.0

    @property
    def duration(self) -> float:
        return self._pb.duration if self._loaded else 0.0

    @property
    def is_playing(self) -> bool:
        return self._pb.active and not self._pb.paused

    @property
    def is_paused(self) -> bool:
        return self._pb.paused

    @property
    def volume(self) -> float:
        return self._volume

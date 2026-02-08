"""High-level Player — manages queue, shuffle, repeat, and track-change events."""

from __future__ import annotations

import random
from enum import Enum, auto
from pathlib import Path
from typing import Callable, Optional

from musikmanager.audio.backend import AudioBackend
from musikmanager.models.track import Track


class RepeatMode(Enum):
    OFF = auto()
    ONE = auto()
    ALL = auto()

    def next(self) -> RepeatMode:
        members = list(RepeatMode)
        idx = members.index(self)
        return members[(idx + 1) % len(members)]

    @property
    def label(self) -> str:
        return {
            RepeatMode.OFF: "Off",
            RepeatMode.ONE: "One",
            RepeatMode.ALL: "All",
        }[self]


class Player:
    """High-level music player with queue management."""

    def __init__(self, backend: AudioBackend) -> None:
        self.backend = backend
        self.queue: list[Track] = []
        self.current_index: int = -1
        self.repeat_mode: RepeatMode = RepeatMode.OFF
        self.shuffle: bool = False
        self._shuffle_order: list[int] = []
        self._shuffle_pos: int = -1
        self._muted: bool = False
        self._pre_mute_volume: float = 0.8

        # Event callbacks
        self._on_track_changed: list[Callable[[Optional[Track]], None]] = []

    @property
    def current_track(self) -> Optional[Track]:
        if 0 <= self.current_index < len(self.queue):
            return self.queue[self.current_index]
        return None

    @property
    def is_playing(self) -> bool:
        return self.backend.is_playing

    @property
    def is_paused(self) -> bool:
        return self.backend.is_paused

    @property
    def position(self) -> float:
        return self.backend.position

    @property
    def duration(self) -> float:
        return self.backend.duration

    @property
    def volume(self) -> float:
        return self.backend.volume

    @property
    def is_muted(self) -> bool:
        return self._muted

    def on_track_changed(self, callback: Callable[[Optional[Track]], None]) -> None:
        self._on_track_changed.append(callback)

    def _notify_track_changed(self) -> None:
        track = self.current_track
        for cb in self._on_track_changed:
            cb(track)

    def play_track(self, track: Track) -> None:
        """Play a single track (replaces queue)."""
        self.queue = [track]
        self.current_index = 0
        self._start_current()

    def play_queue(self, tracks: list[Track], start_index: int = 0) -> None:
        """Load a queue and start playing."""
        self.queue = list(tracks)
        self.current_index = start_index
        if self.shuffle:
            self._build_shuffle_order()
        self._start_current()

    def add_to_queue(self, track: Track) -> None:
        """Append a track to the queue."""
        self.queue.append(track)

    def clear_queue(self) -> None:
        self.backend.stop()
        self.queue.clear()
        self.current_index = -1
        self._notify_track_changed()

    def _start_current(self) -> None:
        track = self.current_track
        if track and track.path.exists():
            self.backend.load(track.path)
            self.backend.play()
            self._notify_track_changed()

    def toggle_pause(self) -> None:
        if self.backend.is_playing:
            self.backend.pause()
        elif self.backend.is_paused:
            self.backend.resume()
        elif self.current_track:
            self._start_current()

    def stop(self) -> None:
        self.backend.stop()

    def seek(self, position_seconds: float) -> None:
        self.backend.seek(position_seconds)

    def seek_relative(self, delta_seconds: float) -> None:
        new_pos = max(0.0, self.backend.position + delta_seconds)
        self.backend.seek(min(new_pos, self.backend.duration))

    def next_track(self) -> None:
        """Advance to the next track in the queue."""
        if not self.queue:
            return

        if self.repeat_mode == RepeatMode.ONE:
            self._start_current()
            return

        if self.shuffle:
            self._shuffle_pos += 1
            if self._shuffle_pos >= len(self._shuffle_order):
                if self.repeat_mode == RepeatMode.ALL:
                    self._build_shuffle_order()
                else:
                    self.backend.stop()
                    return
            self.current_index = self._shuffle_order[self._shuffle_pos]
        else:
            self.current_index += 1
            if self.current_index >= len(self.queue):
                if self.repeat_mode == RepeatMode.ALL:
                    self.current_index = 0
                else:
                    self.current_index = len(self.queue) - 1
                    self.backend.stop()
                    return

        self._start_current()

    def previous_track(self) -> None:
        """Go to the previous track, or restart current if past 3 seconds."""
        if not self.queue:
            return

        if self.backend.position > 3.0:
            self.backend.seek(0)
            return

        if self.shuffle:
            self._shuffle_pos = max(0, self._shuffle_pos - 1)
            self.current_index = self._shuffle_order[self._shuffle_pos]
        else:
            self.current_index = max(0, self.current_index - 1)

        self._start_current()

    def toggle_shuffle(self) -> None:
        self.shuffle = not self.shuffle
        if self.shuffle:
            self._build_shuffle_order()

    def cycle_repeat(self) -> None:
        self.repeat_mode = self.repeat_mode.next()

    def set_volume(self, level: float) -> None:
        level = max(0.0, min(1.0, level))
        self.backend.set_volume(level)
        self._muted = False

    def volume_up(self, step: float = 0.05) -> None:
        self.set_volume(self.volume + step)

    def volume_down(self, step: float = 0.05) -> None:
        self.set_volume(self.volume - step)

    def toggle_mute(self) -> None:
        if self._muted:
            self.backend.set_volume(self._pre_mute_volume)
            self._muted = False
        else:
            self._pre_mute_volume = self.volume
            self.backend.set_volume(0.0)
            self._muted = True

    def check_track_finished(self) -> bool:
        """Check if the current track has finished and auto-advance.

        Should be called periodically (e.g., every 500ms) by the app timer.
        Returns True if a track transition occurred.
        """
        if not self.queue or self.current_index < 0:
            return False

        # Track was playing but is no longer active (and not paused) -> finished
        if not self.backend.is_playing and not self.backend.is_paused and self.current_track:
            # Check if we're past 99% of the duration to confirm it finished
            if self.backend.duration > 0 and self.backend.position >= self.backend.duration * 0.99:
                self.next_track()
                return True

        return False

    def _build_shuffle_order(self) -> None:
        indices = list(range(len(self.queue)))
        # Keep current track first in shuffle
        if 0 <= self.current_index < len(self.queue):
            indices.remove(self.current_index)
            random.shuffle(indices)
            indices.insert(0, self.current_index)
        else:
            random.shuffle(indices)
        self._shuffle_order = indices
        self._shuffle_pos = 0

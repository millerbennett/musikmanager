"""Track table widget — DataTable displaying tracks with metadata columns.

Uses path-based cursor tracking so the cursor survives table rebuilds,
track deletions, and data updates without jumping to row 0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from rich.text import Text
from textual.message import Message
from textual.widgets import DataTable

from musikmanager.models.track import Track

RATING_DISPLAY = {0: "   ", 1: "\U0001f44d ", 2: "\U0001f44d\U0001f44d", 3: "\U0001f44d\U0001f44d\U0001f44d"}

# Color style for currently playing track
PLAYING_STYLE = "bold cyan"


class TrackTable(DataTable):
    """DataTable showing tracks with metadata columns.

    State management
    ----------------
    * ``_tracks`` — the authoritative list of Track objects shown in the table.
    * ``_cursor_track_path`` — path of the track under the cursor.  Preserved
      across every rebuild so the cursor stays on the *same track* (not just
      the same row index).
    * ``_playing_path`` — path string of the currently-playing track (or None).
    """

    class TrackSelected(Message):
        def __init__(self, track: Track) -> None:
            super().__init__()
            self.track = track

    class TrackHighlighted(Message):
        def __init__(self, track: Track) -> None:
            super().__init__()
            self.track = track

    def __init__(self, **kwargs) -> None:
        super().__init__(cursor_type="row", zebra_stripes=True, **kwargs)
        self._tracks: list[Track] = []
        self._playing_path: Optional[str] = None
        self._cursor_track_path: Optional[str] = None
        self._anim_frame: int = 0
        self._anim_chars = ["♪", "♫", "▶", "♪"]

    def on_mount(self) -> None:
        self.add_columns("#", "Title", "Tags", "Playlists", "Dur", "Rating")

    # ------------------------------------------------------------------
    # Row rendering helpers
    # ------------------------------------------------------------------

    def _row_values(self, index: int, track: Track) -> tuple:
        """Return the cell values for a single row.

        Applies playing-track styling when appropriate.
        """
        rating = RATING_DISPLAY.get(track.rating, "")
        is_playing = self._playing_path == str(track.path)
        num = index + 1

        if is_playing:
            char = self._anim_chars[self._anim_frame % len(self._anim_chars)]
            return (
                Text(f"{char}{num}", style=PLAYING_STYLE),
                Text(track.display_title, style=PLAYING_STYLE),
                Text(track.tags_display, style=PLAYING_STYLE),
                Text(track.playlists_display, style=PLAYING_STYLE),
                Text(track.duration_display, style=PLAYING_STYLE),
                Text(rating, style=PLAYING_STYLE),
            )
        return (
            str(num),
            track.display_title,
            track.tags_display,
            track.playlists_display,
            track.duration_display,
            rating,
        )

    def _find_row_index(self, track_path: str) -> Optional[int]:
        """Return the row index for *track_path*, or None."""
        for i, t in enumerate(self._tracks):
            if str(t.path) == track_path:
                return i
        return None

    def _restore_cursor(self, target_path: Optional[str], fallback_index: int = 0) -> None:
        """Move the cursor back to *target_path*.

        Falls back to *fallback_index* (clamped) if the track is gone.
        """
        if not self._tracks:
            return

        target_row = None
        if target_path:
            target_row = self._find_row_index(target_path)

        if target_row is None:
            target_row = min(fallback_index, len(self._tracks) - 1)

        self.move_cursor(row=target_row)
        # Update our tracked path to whatever we landed on
        if 0 <= target_row < len(self._tracks):
            self._cursor_track_path = str(self._tracks[target_row].path)

    # ------------------------------------------------------------------
    # Public API — full rebuild
    # ------------------------------------------------------------------

    def load_tracks(self, tracks: list[Track]) -> None:
        """Replace table contents with a new list of tracks.

        Preserves the cursor on the same track when possible.
        """
        saved_path = self._cursor_track_path
        saved_index = self.cursor_row if self.cursor_row is not None else 0

        self._tracks = list(tracks)
        self.clear()

        for i, track in enumerate(self._tracks):
            self.add_row(*self._row_values(i, track), key=str(track.path))

        self._restore_cursor(saved_path, saved_index)

    # ------------------------------------------------------------------
    # Public API — surgical mutations
    # ------------------------------------------------------------------

    def remove_track(self, track: Track) -> None:
        """Remove a single track from the table, keeping the cursor stable."""
        path_str = str(track.path)
        removed_index = self._find_row_index(path_str)
        if removed_index is None:
            return

        # Decide where cursor should land after removal
        cursor_was_on_removed = self._cursor_track_path == path_str
        saved_path = self._cursor_track_path

        # Remove from internal list
        self._tracks.pop(removed_index)

        # Full rebuild (row numbers change for every row after the removed one)
        self.clear()
        for i, t in enumerate(self._tracks):
            self.add_row(*self._row_values(i, t), key=str(t.path))

        if not self._tracks:
            self._cursor_track_path = None
            return

        if cursor_was_on_removed:
            # Move to the track that slid into the deleted position,
            # or the last track if we deleted the bottom row.
            new_index = min(removed_index, len(self._tracks) - 1)
            self.move_cursor(row=new_index)
            self._cursor_track_path = str(self._tracks[new_index].path)
        else:
            self._restore_cursor(saved_path, removed_index)

    def update_track(self, track: Track) -> None:
        """Update a single track's row in-place (tags, rating, title, etc.).

        Does NOT rebuild the table — only patches the affected cells.
        """
        path_str = str(track.path)
        row_index = self._find_row_index(path_str)
        if row_index is None:
            return

        self._tracks[row_index] = track
        values = self._row_values(row_index, track)

        for col, val in enumerate(values):
            try:
                self.update_cell_at((row_index, col), val)
            except Exception:
                pass

    def update_track_path(self, old_path: Path, track: Track) -> None:
        """Update a track after its file was renamed (path changed).

        Rebuilds the table because the row key must change.
        """
        old_str = str(old_path)
        row_index = self._find_row_index(old_str)
        if row_index is not None:
            self._tracks[row_index] = track

        # If cursor was on this track, follow it to its new path
        if self._cursor_track_path == old_str:
            self._cursor_track_path = str(track.path)

        # If playing track was renamed, update that too
        if self._playing_path == old_str:
            self._playing_path = str(track.path)

        # Rebuild (row key changes)
        saved_path = self._cursor_track_path
        saved_index = self.cursor_row if self.cursor_row is not None else 0
        self.clear()
        for i, t in enumerate(self._tracks):
            self.add_row(*self._row_values(i, t), key=str(t.path))
        self._restore_cursor(saved_path, saved_index)

    # ------------------------------------------------------------------
    # Playback indicator
    # ------------------------------------------------------------------

    def highlight_playing(self, track: Optional[Track]) -> None:
        """Mark a track as currently playing with colored text."""
        new_path = str(track.path) if track else None
        if new_path == self._playing_path:
            return

        old_playing = self._playing_path
        self._playing_path = new_path

        if not self._tracks:
            return

        # Repaint only the rows that changed (old playing + new playing)
        for path_str in (old_playing, new_path):
            if path_str is None:
                continue
            idx = self._find_row_index(path_str)
            if idx is None:
                continue
            values = self._row_values(idx, self._tracks[idx])
            for col, val in enumerate(values):
                try:
                    self.update_cell_at((idx, col), val)
                except Exception:
                    pass

    def animate_playing(self) -> None:
        """Advance animation frame for currently playing track indicator."""
        if not self._playing_path:
            return

        self._anim_frame = (self._anim_frame + 1) % len(self._anim_chars)
        char = self._anim_chars[self._anim_frame]

        idx = self._find_row_index(self._playing_path)
        if idx is not None:
            try:
                self.update_cell_at(
                    (idx, 0),
                    Text(f"{char}{idx + 1}", style=PLAYING_STYLE),
                )
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Track access
    # ------------------------------------------------------------------

    def get_track_at_cursor(self) -> Optional[Track]:
        """Return the Track at the current cursor position."""
        if self.cursor_row is not None and 0 <= self.cursor_row < len(self._tracks):
            return self._tracks[self.cursor_row]
        return None

    def get_selected_tracks(self) -> list[Track]:
        """Return all tracks in the current view (for batch operations)."""
        return list(self._tracks)

    # ------------------------------------------------------------------
    # Textual event handlers
    # ------------------------------------------------------------------

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        track = self.get_track_at_cursor()
        if track:
            self.post_message(self.TrackSelected(track))

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        track = self.get_track_at_cursor()
        if track:
            self._cursor_track_path = str(track.path)
            self.post_message(self.TrackHighlighted(track))

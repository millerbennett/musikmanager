"""Playlist screen — add or remove tracks from playlists.

Type to filter existing playlists. Up/Down to navigate matches.
Tab to accept the highlighted match. Enter to add. d to remove.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Footer, Input, Label, Static

from musikmanager.models.playlist import Playlist
from musikmanager.models.track import Track


class PlaylistScreen(ModalScreen):
    """Modal screen for managing a track's playlist membership.

    Shows existing playlists with a membership indicator. Supports adding
    (Enter) and removing (d) tracks from playlists.
    """

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
    ]

    def __init__(
        self,
        playlist: Optional[Playlist] = None,
        tracks: Optional[list[Track]] = None,
        save_dir: Optional[Path] = None,
    ) -> None:
        super().__init__()
        self._playlist = playlist or Playlist(name="")
        self._new_tracks = tracks or []
        if tracks and not playlist:
            self._playlist.add_tracks(tracks)
        self._save_dir = save_dir
        self._existing_playlists: list[str] = []
        self._filtered: list[str] = []
        self._modified = False
        self._load_existing_playlists()

        # Build set of playlist names this track already belongs to
        self._member_of: set[str] = set()
        if self._new_tracks:
            for name in self._new_tracks[0].playlists:
                self._member_of.add(name)

    def _load_existing_playlists(self) -> None:
        if self._save_dir and self._save_dir.exists():
            self._existing_playlists = sorted(
                p.stem for p in self._save_dir.glob("*.m3u")
            )

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-dialog"):
            yield Static("Manage Playlists", classes="modal-title")
            yield Label(
                "Type to filter | Tab: complete | Enter: add | d: remove | Esc: close"
            )
            yield Input(
                value=self._playlist.name,
                placeholder="Start typing...",
                id="playlist-name",
            )
            if self._existing_playlists:
                yield DataTable(id="existing-playlists", cursor_type="row")
            yield Static(
                self._info_text(),
                id="playlist-info",
            )
            with Horizontal(classes="modal-buttons"):
                yield Button("Add", variant="success", id="btn-save")
                yield Button("Close", variant="error", id="btn-cancel")
            yield Footer()

    def _info_text(self) -> str:
        track_name = self._new_tracks[0].display_title if self._new_tracks else "?"
        n = len(self._member_of)
        return f"Track: {track_name}  |  In {n} playlist(s)"

    def on_mount(self) -> None:
        if self._existing_playlists:
            table = self.query_one("#existing-playlists", DataTable)
            table.add_columns("Name", "Added")
            self._refresh_list("")
        self.query_one("#playlist-name", Input).focus()

    # ------------------------------------------------------------------
    # Filtered list management
    # ------------------------------------------------------------------

    def _refresh_list(self, filter_text: str) -> None:
        """Rebuild the filtered DataTable rows with membership indicators."""
        try:
            table = self.query_one("#existing-playlists", DataTable)
        except Exception:
            return

        # Remember highlighted row to restore position
        old_row = table.cursor_row or 0

        table.clear()
        ft = filter_text.lower()
        self._filtered = [
            name for name in self._existing_playlists
            if not ft or ft in name.lower()
        ]
        for name in self._filtered:
            marker = " ✓" if name in self._member_of else ""
            table.add_row(name, marker, key=name)

        if self._filtered:
            table.move_cursor(row=min(old_row, len(self._filtered) - 1))

    def _get_highlighted_name(self) -> Optional[str]:
        """Return the playlist name currently highlighted in the DataTable."""
        try:
            table = self.query_one("#existing-playlists", DataTable)
            row = table.cursor_row
            if row is not None and 0 <= row < len(self._filtered):
                return self._filtered[row]
        except Exception:
            pass
        return None

    def _update_info(self) -> None:
        try:
            self.query_one("#playlist-info", Static).update(self._info_text())
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Input events
    # ------------------------------------------------------------------

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "playlist-name":
            self._refresh_list(event.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "playlist-name":
            self._add()

    def on_key(self, event) -> None:
        """Intercept Up/Down/Tab/d while the input is focused."""
        inp = self.query_one("#playlist-name", Input)
        if not inp.has_focus:
            return

        try:
            table = self.query_one("#existing-playlists", DataTable)
        except Exception:
            return

        if event.key in ("up", "down"):
            if not self._filtered:
                return
            row = table.cursor_row or 0
            if event.key == "up":
                row = max(0, row - 1)
            else:
                row = min(len(self._filtered) - 1, row + 1)
            table.move_cursor(row=row)
            event.prevent_default()
            event.stop()

        elif event.key == "tab":
            name = self._get_highlighted_name()
            if name:
                inp.value = name
                inp.cursor_position = len(name)
                event.prevent_default()
                event.stop()

        elif event.key == "d":
            name = self._get_highlighted_name()
            if name and name in self._member_of:
                self._remove_from(name)
                event.prevent_default()
                event.stop()

    # ------------------------------------------------------------------
    # DataTable / Button events
    # ------------------------------------------------------------------

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "existing-playlists":
            name = str(event.row_key.value)
            self.query_one("#playlist-name", Input).value = name
            self._add()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save":
            self._add()
        elif event.button.id == "btn-cancel":
            self._close()

    # ------------------------------------------------------------------
    # Add / Remove / Close
    # ------------------------------------------------------------------

    def _add(self) -> None:
        """Add the track(s) to the named playlist."""
        name = self.query_one("#playlist-name", Input).value.strip()
        if not name:
            return

        if not self._save_dir:
            self._playlist.name = name
            self.dismiss(self._playlist)
            return

        self._save_dir.mkdir(parents=True, exist_ok=True)
        filepath = self._save_dir / f"{name}.m3u"

        if filepath.exists():
            existing = Playlist.load_m3u(filepath)
            existing.add_tracks(self._new_tracks)
            existing.save_m3u(filepath)
            result_pl = existing
        else:
            self._playlist.name = name
            self._playlist.save_m3u(filepath)
            result_pl = self._playlist
            # New playlist — add to our lists so it shows immediately
            if name not in self._existing_playlists:
                self._existing_playlists.append(name)
                self._existing_playlists.sort()

        self._member_of.add(name)
        self._modified = True

        # Refresh the table to show the updated indicator
        filter_text = self.query_one("#playlist-name", Input).value
        self._refresh_list(filter_text)
        self._update_info()

        self.notify(f"Added to '{name}'", timeout=2)

    def _remove_from(self, name: str) -> None:
        """Remove the track(s) from an existing playlist."""
        if not self._save_dir:
            return

        filepath = self._save_dir / f"{name}.m3u"
        if not filepath.exists():
            return

        pl = Playlist.load_m3u(filepath)
        track_paths = {t.path for t in self._new_tracks}

        original_len = len(pl.tracks)
        pl.tracks = [t for t in pl.tracks if t.path not in track_paths]

        if len(pl.tracks) == original_len:
            self.notify(f"Track not in '{name}'", timeout=2)
            return

        pl.save_m3u(filepath)
        self._member_of.discard(name)
        self._modified = True

        # Refresh the table to show updated indicator
        filter_text = self.query_one("#playlist-name", Input).value
        self._refresh_list(filter_text)
        self._update_info()

        self.notify(f"Removed from '{name}'", timeout=2)

    def _close(self) -> None:
        """Dismiss, signaling whether any changes were made."""
        if self._modified:
            self.dismiss("modified")
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self._close()
